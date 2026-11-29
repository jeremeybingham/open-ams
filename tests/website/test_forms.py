# SPDX-License-Identifier: AGPL-3.0-or-later
"""Website forms (#131): storing, telling staff, the work queue, spam checks, who reads submissions, retention.
Names and addresses are invented."""

import datetime
import re

import pytest
from django.contrib.auth.models import Group as Role
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone
from wagtail.contrib.forms.models import FormSubmission
from wagtail.contrib.forms.utils import get_forms_for_user

from open_ams.accounts.models import User
from open_ams.attention import queue
from open_ams.attention.models import ItemState
from open_ams.notifications.models import Message
from open_ams.permissions import staff
from open_ams.website import spam
from open_ams.website.models import FormField, FormPage, HomePage
from open_ams.website.retention import prune_form_submissions
from tests.helpers import with_mfa

pytestmark = pytest.mark.django_db

GOOD = {"your_name": "Robin Quill", "message": "Is the reading room open on Saturdays?"}


@pytest.fixture
def contact() -> FormPage:
    page = HomePage.objects.get().add_child(
        instance=FormPage(
            title="Ask the library",
            slug="ask",
            thank_you_text="We will write back soon.",
            notify="desk@example.org, chief@example.org",
        )
    )
    FormField.objects.create(page=page, sort_order=0, label="Your name", field_type="singleline", required=True)
    FormField.objects.create(page=page, sort_order=1, label="Message", field_type="multiline", required=True)
    return page


def shown(seconds_ago: float = 60) -> str:
    """A shown-at token as the form would have carried it ``seconds_ago``."""
    from unittest import mock

    with mock.patch("open_ams.website.spam.time.time", return_value=timezone.now().timestamp() - seconds_ago):
        return spam.shown_at_token()


def post(client: Client, data: dict, path: str = "/ask/"):
    with override_settings(WEBSITE=True):
        return client.post(path, data)


def caught(reason: str) -> float:
    return spam.CAUGHT.labels(reason)._value.get()


def test_the_form_shows_its_fields_the_honeypot_and_a_signed_time(contact):
    with override_settings(WEBSITE=True):
        response = Client().get("/ask/")
    assert response.status_code == 200
    html = response.content.decode()
    assert 'name="your_name"' in html and 'name="message"' in html
    assert f'name="{spam.HONEYPOT}"' in html and f'name="{spam.SHOWN_AT}"' in html


def test_a_good_submission_is_stored_and_staff_are_told_without_its_content(contact):
    response = post(Client(), {**GOOD, spam.SHOWN_AT: shown()})
    assert response.status_code == 200
    assert "We will write back soon." in response.content.decode()
    submission = FormSubmission.objects.get(page=contact)
    assert submission.form_data["your_name"] == "Robin Quill"
    messages = Message.objects.filter(kind="website.form_submitted")
    assert sorted(m.to_address for m in messages) == ["chief@example.org", "desk@example.org"]
    for message in messages:
        assert message.merge_data["form"] == "Ask the library"
        assert message.merge_data["url"].endswith(reverse("wagtailforms:list_submissions", args=[contact.pk]))
        assert "Robin" not in message.text_body and "Saturdays" not in message.text_body
        assert "Robin" not in message.subject


def test_the_form_posts_with_its_csrf_token(contact):
    client = Client(enforce_csrf_checks=True)
    with override_settings(WEBSITE=True):
        html = client.get("/ask/").content.decode()
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html).group(1)
    stamp = re.search(rf'name="{spam.SHOWN_AT}" value="([^"]+)"', html).group(1)
    with override_settings(WEBSITE=True, WEBSITE_FORM_MIN_SECONDS=0):
        response = client.post("/ask/", {**GOOD, "csrfmiddlewaretoken": token, spam.SHOWN_AT: stamp})
    assert response.status_code == 200
    assert FormSubmission.objects.filter(page=contact).count() == 1


def test_an_incomplete_form_comes_back_with_its_errors_and_nothing_is_stored(contact):
    response = post(Client(), {"your_name": "Robin Quill", spam.SHOWN_AT: shown()})
    assert response.status_code == 200
    assert "Please correct the fields marked below." in response.content.decode()
    assert not FormSubmission.objects.exists()
    assert not Message.objects.filter(kind="website.form_submitted").exists()


@pytest.mark.parametrize(
    ("extra", "reason"),
    [
        ({spam.HONEYPOT: "http://spam.example", spam.SHOWN_AT: "fresh"}, "honeypot"),
        ({spam.SHOWN_AT: "fresh-0"}, "too_fast"),
        ({}, "no_time"),
        ({spam.SHOWN_AT: "forged"}, "no_time"),
    ],
)
def test_spam_gets_the_thank_you_page_but_is_counted_not_stored(contact, extra, reason):
    stamps = {"fresh": shown(), "fresh-0": shown(seconds_ago=0), "forged": "1.0:forged"}
    data = {**GOOD, **{k: stamps.get(v, v) for k, v in extra.items()}}
    before = caught(reason)
    response = post(Client(), data)
    assert response.status_code == 200
    assert "We will write back soon." in response.content.decode()
    assert not FormSubmission.objects.exists()
    assert not Message.objects.filter(kind="website.form_submitted").exists()
    assert caught(reason) == before + 1


def test_an_address_over_the_rate_limit_gets_429(contact):
    client = Client()
    before = caught("rate_limit")
    with override_settings(WEBSITE_FORM_RATE_LIMIT=2):
        assert post(client, {**GOOD, spam.SHOWN_AT: shown()}).status_code == 200
        assert post(client, {**GOOD, spam.SHOWN_AT: shown()}).status_code == 200
        response = post(client, {**GOOD, spam.SHOWN_AT: shown()})
    assert response.status_code == 429
    assert "Too many forms" in response.content.decode()
    assert FormSubmission.objects.count() == 2
    assert caught("rate_limit") == before + 1


def test_the_form_answers_404_while_the_website_is_off(contact):
    assert Client().get("/ask/").status_code == 404


# --- who reads submissions, the work queue, retention ---


def staffer(*starters: str) -> User:
    user = User.objects.create_user("vale@example.org", password="a long passphrase here", is_staff=True)
    for starter in starters:
        user.groups.add(Role.objects.get(role__starter=starter))
    return User.objects.get(pk=user.pk)


def test_the_executive_reads_and_exports_submissions(contact):
    FormSubmission.objects.create(page=contact, form_data=GOOD)
    client = Client()
    client.force_login(with_mfa(staffer("executive")))
    url = reverse("wagtailforms:list_submissions", args=[contact.pk])
    response = client.get(url)
    assert response.status_code == 200
    assert "Robin Quill" in response.content.decode()
    export = client.get(url + "?export=csv")
    assert export.status_code == 200
    assert "Robin Quill" in b"".join(export.streaming_content).decode()


def test_the_website_editor_builds_forms_but_does_not_read_submissions(contact):
    editor = staffer("website_editor")
    assert not get_forms_for_user(editor).exists()
    FormSubmission.objects.create(page=contact, form_data=GOOD)
    client = Client()
    client.force_login(with_mfa(editor))
    response = client.get(reverse("wagtailforms:list_submissions", args=[contact.pk]))
    assert "Robin Quill" not in response.content.decode()
    assert "website_form_submissions" not in {r.kind for r in queue(staff(editor))[0]}


def test_a_submission_waits_in_needs_attention_until_done(contact):
    executive = staff(staffer("executive"))
    first = FormSubmission.objects.create(page=contact, form_data=GOOD)
    FormSubmission.objects.create(page=contact, form_data=GOOD)
    rows = [r for r in queue(executive)[0] if r.kind == "website_form_submissions"]
    assert rows[0].item.key == str(first.pk)
    assert all(str(r.item.title) == "Form submission: Ask the library" for r in rows)
    ItemState.objects.create(kind="website_form_submissions", key=str(first.pk), done_at=timezone.now())
    rows = [r for r in queue(executive)[0] if r.kind == "website_form_submissions"]
    assert len(rows) == 1 and rows[0].item.key != str(first.pk)


def test_submissions_are_deleted_after_their_forms_retention(contact):
    contact.retention_days = 30
    contact.save()
    old = FormSubmission.objects.create(page=contact, form_data=GOOD)
    FormSubmission.objects.filter(pk=old.pk).update(submit_time=timezone.now() - datetime.timedelta(days=31))
    recent = FormSubmission.objects.create(page=contact, form_data=GOOD)
    assert prune_form_submissions() == 1
    assert list(FormSubmission.objects.values_list("pk", flat=True)) == [recent.pk]


def test_a_new_form_takes_its_retention_from_the_setting():
    with override_settings(RETENTION_FORM_SUBMISSIONS_DAYS=90):
        assert FormPage(title="Survey").retention_days == 90


def test_a_field_named_like_the_honeypot_is_not_taken_for_spam(contact):
    FormField.objects.create(page=contact, sort_order=2, label="Website URL", field_type="singleline", required=False)
    response = post(Client(), {**GOOD, "website_url": "https://quill.example", spam.SHOWN_AT: shown()})
    assert response.status_code == 200
    assert FormSubmission.objects.get(page=contact).form_data["website_url"] == "https://quill.example"
