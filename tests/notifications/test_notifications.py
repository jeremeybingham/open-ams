# SPDX-License-Identifier: AGPL-3.0-or-later
"""open_ams.notifications (D-0062): message records, rendering, the direct backend, sending once, failures, secret
kinds, pruning, the worker, the test-message command and the email settings. Names and addresses are invented."""

import datetime
import importlib
import logging
import os
import subprocess
import sys

import pytest
from django.contrib.auth.models import Group as Role
from django.core import mail
from django.core.mail.backends.base import BaseEmailBackend
from django.core.management import CommandError, call_command
from django.test import override_settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from open_ams import notifications
from open_ams.accounts.models import User
from open_ams.notifications import MessageKind, NoAddress, kinds, send
from open_ams.notifications.checks import check_templates
from open_ams.notifications.models import Message
from open_ams.notifications.retention import prune_message_bodies
from open_ams.notifications.service import deliver
from open_ams.people.merge import merge_people
from open_ams.people.models import ContactType, EmailAddress, Person
from open_ams.permissions import can, staff

pytestmark = pytest.mark.django_db

TEST = "notifications.test"
DATA = {"site_name": "Riverbend <Area> Association"}


class BrokenBackend(BaseEmailBackend):
    """An email backend whose server refuses every message."""

    def send_messages(self, messages):
        raise ConnectionRefusedError("smtp.example.org refused ada@example.com")


@pytest.fixture
def ada() -> Person:
    person = Person.objects.create(given_name="Ada", family_name="Quill")
    home = ContactType.objects.get(kind="email", code="home")
    EmailAddress.objects.create(person=person, type=home, email="ada.other@example.com")
    EmailAddress.objects.create(person=person, type=home, email="ada@example.com", is_preferred=True)
    return person


@pytest.fixture
def secret_kind():
    """A secret kind that reuses the test message's templates."""
    registry = importlib.import_module("open_ams.notifications.kinds")

    kind = MessageKind("tests.secret", _("Secret"), topic="system", merge_fields=("site_name",), secret=True)
    registry.register_kind(kind)
    kind_templates = MessageKind.template
    MessageKind.template = lambda self, part: f"notifications/{TEST}/{part}"
    yield kind
    MessageKind.template = kind_templates
    del registry._KINDS[kind.key]


def test_sending_stores_a_rendered_record_and_queues_delivery_after_commit(ada, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks() as callbacks:
        message = send(TEST, to=ada, data=DATA)
    assert len(callbacks) == 1
    message.refresh_from_db()
    assert (message.status, message.backend, message.topic) == ("queued", "direct", "system")
    assert (message.person, message.to_address) == (ada, "ada@example.com")  # the preferred address
    assert message.email_address.email == "ada@example.com"
    assert message.merge_data == DATA
    assert message.subject == "Test message from Riverbend <Area> Association"
    assert "Riverbend <Area> Association" in message.text_body  # plain text is not escaped
    assert "Riverbend &lt;Area&gt; Association" in message.html_body  # HTML is


def test_delivery_hands_the_message_off_once(ada):
    message = send(TEST, to=ada, data=DATA)
    deliver(message.pk)
    deliver(message.pk)  # a retried or duplicated job
    message.refresh_from_db()
    assert message.status == Message.Status.HANDED_OFF and message.sent_at is not None
    assert len(mail.outbox) == 1
    email = mail.outbox[0]
    assert (email.to, email.subject) == (["ada@example.com"], message.subject)
    assert email.extra_headers["X-Open-AMS-Message"] == str(message.uuid)
    assert email.alternatives[0].mimetype == "text/html"


def test_a_message_being_sent_is_not_sent_again(ada):
    message = send(TEST, to=ada, data=DATA)
    Message.objects.filter(pk=message.pk).update(status=Message.Status.SENDING)  # a worker lost mid-send
    deliver(message.pk)
    assert mail.outbox == []
    assert Message.objects.get(pk=message.pk).status == Message.Status.SENDING


@override_settings(MAILERS={"default": {"BACKEND": "tests.notifications.test_notifications.BrokenBackend"}})
def test_a_failure_records_the_error_kind_without_personal_data(ada, caplog):
    message = send(TEST, to=ada, data=DATA)
    with caplog.at_level(logging.INFO, logger="open_ams.notifications"):
        deliver(message.pk)
    message.refresh_from_db()
    assert (message.status, message.error, message.sent_at) == ("failed", "ConnectionRefusedError", None)
    assert "example" not in caplog.text and "Ada" not in caplog.text
    assert str(message.uuid) in caplog.text


def test_a_secret_kind_keeps_no_merge_data_or_body_after_sending(ada, secret_kind):
    message = send("tests.secret", to=ada, data=DATA)
    deliver(message.pk)
    message.refresh_from_db()
    assert message.status == Message.Status.HANDED_OFF
    assert (message.merge_data, message.text_body, message.html_body) == ({}, "", "")
    assert message.subject  # the record still says what was sent
    assert "Riverbend" in mail.outbox[0].body


def test_recipients_can_be_an_email_address_row_or_a_plain_address(ada):
    other = ada.email_addresses.get(email="ada.other@example.com")
    by_row = send(TEST, to=other, data=DATA)
    assert (by_row.person, by_row.email_address, by_row.to_address) == (ada, other, "ada.other@example.com")
    plain = send(TEST, to="new.member@example.org", data=DATA)
    assert (plain.person, plain.email_address, plain.to_address) == (None, None, "new.member@example.org")


def test_sending_refuses_bad_input(ada):
    with pytest.raises(LookupError):
        send("tests.unknown", to=ada, data=DATA)
    with pytest.raises(ValueError, match="missing"):
        send(TEST, to=ada, data={})
    with pytest.raises(ValueError, match="unknown"):
        send(TEST, to=ada, data={**DATA, "extra": 1})
    with pytest.raises(NoAddress):
        send(TEST, to=Person.objects.create(family_name="Noaddress"), data=DATA)
    with pytest.raises(ValueError, match="Not an email address"):
        send(TEST, to="not an address", data=DATA)
    assert not Message.objects.exists()


def test_kinds_need_a_module_key_and_a_topic_and_are_registered_once():
    with pytest.raises(ValueError, match=r"module\.name"):
        MessageKind("test", "Test", topic="system")
    with pytest.raises(ValueError, match="topic"):
        MessageKind("tests.no_topic", "Test", topic="")
    with pytest.raises(ValueError, match="twice"):
        notifications.register_kind(MessageKind(TEST, "Test", topic="system"))
    assert TEST in {kind.key for kind in kinds()}


def test_every_kind_has_its_templates_and_a_missing_one_is_an_error(secret_kind):
    assert check_templates(None) == []
    MessageKind.template = lambda self, part: f"notifications/missing/{part}"
    assert {problem.id for problem in check_templates(None)} == {"notifications.E001"}


def test_old_bodies_are_pruned_and_the_record_stays(ada):
    old, new = send(TEST, to=ada, data=DATA), send(TEST, to=ada, data=DATA)
    Message.objects.filter(pk=old.pk).update(created_at=timezone.now() - datetime.timedelta(days=731))
    assert prune_message_bodies() == 1
    old.refresh_from_db()
    assert (old.merge_data, old.text_body, old.html_body) == ({}, "", "")
    assert old.subject and old.body_pruned_at is not None
    assert Message.objects.get(pk=new.pk).text_body
    assert prune_message_bodies() == 0


def test_merging_people_moves_their_messages(ada):
    other = Person.objects.create(given_name="Ada", family_name="Quill")
    message = send(TEST, to="ada.quill@example.net", data=DATA)
    Message.objects.filter(pk=message.pk).update(person=other)
    admin = User.objects.create_superuser("admin@example.org", password="a long passphrase here")
    merge_people(ada, other, by=staff(admin))
    assert Message.objects.get(pk=message.pk).person == ada


def test_message_bodies_need_the_communications_permission():
    def holder(role: str) -> User:
        user = User.objects.create_user(f"{role}@example.org", password="a long passphrase here")
        user.groups.add(Role.objects.get(role__starter=role))
        return User.objects.get(pk=user.pk)

    executive, read_only = staff(holder("executive")), staff(holder("read_only"))
    assert can(executive, "notifications.view_message") and can(executive, "notifications.view_message_body")
    assert can(read_only, "notifications.view_message") and not can(read_only, "notifications.view_message_body")


@pytest.mark.django_db(transaction=True)
def test_the_worker_sends_a_queued_message():
    # A plain address: transactional tests flush the starter contact types other tests' people need.
    message = send(TEST, to="ada@example.com", data=DATA)
    call_command("worker", "--one-shot")
    message.refresh_from_db()
    assert message.status == Message.Status.HANDED_OFF
    assert len(mail.outbox) == 1


def test_the_test_message_command_sends_now_or_queues(capsys):
    call_command("send_test_message", "admin@example.org", "--now")
    assert mail.outbox[0].to == ["admin@example.org"]
    call_command("send_test_message", "admin@example.org")
    assert "queued" in capsys.readouterr().out
    assert list(Message.objects.values_list("status", flat=True).order_by("pk")) == ["handed_off", "queued"]
    with pytest.raises(CommandError, match="Not an email address"):
        call_command("send_test_message", "nobody")


@override_settings(MAILERS={"default": {"BACKEND": "tests.notifications.test_notifications.BrokenBackend"}})
def test_the_test_message_command_reports_a_failure():
    with pytest.raises(CommandError, match="ConnectionRefusedError"):
        call_command("send_test_message", "admin@example.org", "--now")


def email_backend(env: dict[str, str]) -> subprocess.CompletedProcess:
    clean = {k: v for k, v in os.environ.items() if k not in {"DEBUG", "EMAIL_BACKEND", "EMAIL_USE_TLS"}}
    code = "import open_ams.settings as s; print(s.MAILERS['default']['BACKEND'], s.ANYMAIL, s.DEFAULT_FROM_EMAIL)"
    return subprocess.run(
        [sys.executable, "-c", code],
        env={**clean, "DATABASE_URL": "postgres://u:p@localhost/db", "SECRET_KEY": "x", **env},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({}, "django.core.mail.backends.smtp.EmailBackend"),
        ({"DEBUG": "1"}, "django.core.mail.backends.console.EmailBackend"),
        ({"EMAIL_BACKEND": "postmark"}, "anymail.backends.postmark.EmailBackend"),
        ({"EMAIL_BACKEND": "my.custom.Backend"}, "my.custom.Backend"),
    ],
)
def test_the_email_backend_setting(env, expected):
    result = email_backend(env)
    assert result.returncode == 0, result.stderr
    assert result.stdout.split()[0] == expected


def test_anymail_settings_and_the_from_address_come_from_the_environment():
    result = email_backend({"ANYMAIL_POSTMARK_SERVER_TOKEN": "t0ken", "OPEN_AMS_FROM_EMAIL": "office@example.org"})
    assert "{'POSTMARK_SERVER_TOKEN': 't0ken'}" in result.stdout
    assert result.stdout.split()[-1] == "office@example.org"


def test_bad_email_settings_are_refused():
    assert "EMAIL_BACKEND must be" in email_backend({"EMAIL_BACKEND": "Not A Backend"}).stderr
    assert "cannot both be on" in email_backend({"EMAIL_USE_TLS": "1", "EMAIL_USE_SSL": "1"}).stderr
