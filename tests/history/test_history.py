# SPDX-License-Identifier: AGPL-3.0-or-later
"""open_ams.history: change history, admin action records, login and access records (D-0021, D-0100, D-0108)."""

import datetime

import pgtrigger
import pytest
from django.contrib.auth.models import Group
from django.db import ProgrammingError, connection, transaction
from django.http import HttpResponse
from django.test import RequestFactory, override_settings
from django.utils import timezone
from pghistory.middleware import HistoryMiddleware
from wagtail.models import ModelLogEntry

from open_ams import history
from open_ams.accounts.models import User
from open_ams.history.models import AccessRecord, LoginRecord
from open_ams.history.retention import prune_access_records, prune_login_records
from tests.test_scaffold import load_settings

pytestmark = pytest.mark.django_db


def labels(obj) -> list[str]:
    return [event.pgh_label for event in history.events_for(obj)]


def test_inserts_updates_and_deletes_of_accounts_are_recorded():
    user = User.objects.create_user("staff1@example.org", password="a long passphrase here")
    user.first_name = "Pat"
    user.save()
    User.objects.filter(pk=user.pk).update(is_staff=True)  # bulk updates too: the trigger sees them
    assert labels(user) == ["update", "update", "insert"]
    latest = history.events_for(user).first()
    assert latest.pgh_diff == {"is_staff": [False, True]}
    user_id = user.pk
    user.delete()
    assert labels(User(pk=user_id)) == ["delete", "update", "update", "insert"]


def test_password_hashes_and_logins_stay_out_of_the_history():
    user = User.objects.create_user("staff2@example.org", password="a long passphrase here")
    user.set_password("another long passphrase")
    user.last_login = timezone.now()
    user.save()
    assert labels(user) == ["insert"]
    assert "password" not in history.events_for(user).first().pgh_data


def test_group_membership_changes_are_recorded():
    user = User.objects.create_user("staff3@example.org")
    group = Group.objects.create(name="Front office")
    user.groups.add(group)
    user.groups.remove(group)
    with connection.cursor() as cursor:
        cursor.execute("SELECT pgh_label FROM accounts_trackedusergroupevent ORDER BY pgh_id")
        assert [row[0] for row in cursor.fetchall()] == ["insert", "delete"]


def test_a_change_during_a_request_records_who_made_it_and_where():
    actor = User.objects.create_user("actor@example.org")
    target = User.objects.create_user("target@example.org")

    def view(request):
        target.first_name = "Sam"
        target.save()
        return HttpResponse()

    request = RequestFactory().post("/people/7/edit/")
    request.user = actor
    HistoryMiddleware(view)(request)
    assert history.events_for(target).first().pgh_context == {"user": actor.pk, "url": "/people/7/edit/"}


def test_context_adds_values_to_the_events_inside_it():
    with history.context(source="import"):
        user = User.objects.create_user("imported@example.org")
    assert history.events_for(user).first().pgh_context == {"source": "import"}


def test_logins_logouts_and_failures_are_recorded_without_the_name_typed(client):
    user = User.objects.create_user("member1@example.org", password="a long passphrase here")
    assert client.login(email="member1@example.org", password="a long passphrase here")
    client.logout()
    assert not client.login(email="member1@example.org", password="wrong")
    assert not client.login(email="nobody@example.org", password="wrong")
    records = list(LoginRecord.objects.order_by("id").values_list("event", "user"))
    assert records == [("login", user.pk), ("logout", user.pk), ("failed", user.pk), ("failed", None)]


def test_a_login_records_the_address_and_browser():
    from django.contrib.auth.signals import user_logged_in

    user = User.objects.create_user("member2@example.org")
    request = RequestFactory().get("/", REMOTE_ADDR="192.0.2.10", HTTP_USER_AGENT="x" * 400)
    user_logged_in.send(sender=User, request=request, user=user)
    record = LoginRecord.objects.get()
    assert (record.ip_address, len(record.user_agent)) == ("192.0.2.10", 300)


def test_access_is_recorded_for_a_record_or_a_named_target():
    staff = User.objects.create_user("staff4@example.org")
    member = User.objects.create_user("member3@example.org")
    history.record_access(staff, "view", obj=member)
    history.record_access(staff, "export", target="report:active-members")
    rows = list(AccessRecord.objects.order_by("id").values_list("user", "action", "object_id", "target"))
    assert rows == [(staff.pk, "view", str(member.pk), ""), (staff.pk, "export", "", "report:active-members")]


def test_login_and_access_records_cannot_be_edited():
    record = AccessRecord.objects.create(action="view")
    with pytest.raises(ProgrammingError, match="Cannot update"), transaction.atomic():
        AccessRecord.objects.filter(pk=record.pk).update(action="export")
    login = LoginRecord.objects.create(event="login")
    with pytest.raises(ProgrammingError, match="Cannot update"), transaction.atomic():
        LoginRecord.objects.filter(pk=login.pk).update(event="logout")


def test_login_and_access_records_are_pruned_after_a_year():
    old = timezone.now() - datetime.timedelta(days=366)
    keep = [LoginRecord.objects.create(event="login").pk, AccessRecord.objects.create(action="view").pk]
    LoginRecord.objects.create(event="login")
    AccessRecord.objects.create(action="view")
    with pgtrigger.ignore("history.LoginRecord:no_updates", "history.AccessRecord:no_updates"):  # age the rows
        LoginRecord.objects.exclude(pk=keep[0]).update(at=old)
        AccessRecord.objects.exclude(pk=keep[1]).update(at=old)
    assert (prune_login_records(), prune_access_records()) == (1, 1)
    assert list(LoginRecord.objects.values_list("pk", flat=True)) == [keep[0]]
    assert list(AccessRecord.objects.values_list("pk", flat=True)) == [keep[1]]


def test_admin_actions_go_to_wagtails_audit_log():
    staff = User.objects.create_user("staff5@example.org")
    member = User.objects.create_user("member4@example.org")
    history.log_action(member, "wagtail.edit", user=staff)
    entry = ModelLogEntry.objects.get()
    assert (entry.action, entry.user_id, entry.object_id) == ("wagtail.edit", staff.pk, str(member.pk))


def test_access_record_retention_is_a_setting():
    base = {"SECRET_KEY": "x" * 50, "DATABASE_URL": "postgres://u:p@localhost/db"}
    assert load_settings({**base, "OPEN_AMS_RETENTION_ACCESS_RECORDS_DAYS": "90"}).returncode == 0
    result = load_settings({**base, "OPEN_AMS_RETENTION_ACCESS_RECORDS_DAYS": "0"})
    assert "must be at least 1" in result.stderr


@override_settings(ALLAUTH_TRUSTED_PROXY_COUNT=1)
def test_behind_a_proxy_a_login_records_the_forwarded_address():
    # Regression (#31): behind Caddy every login was recorded with the proxy's address.
    from django.contrib.auth.signals import user_logged_in

    user = User.objects.create_user("member5@example.org")
    request = RequestFactory().get("/", REMOTE_ADDR="172.18.0.5", HTTP_X_FORWARDED_FOR="198.51.100.1, 192.0.2.20")
    user_logged_in.send(sender=User, request=request, user=user)
    assert LoginRecord.objects.get().ip_address == "192.0.2.20"  # the one Caddy appended; the first is the client's say
