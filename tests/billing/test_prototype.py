# SPDX-License-Identifier: AGPL-3.0-or-later
"""The mocked bill run of the staff-shell prototype (#22): superusers only, the draft totals, the confirm step and
the htmx progress fragment. Nothing is billed. Names are invented."""

import datetime

import pytest
from django.contrib.auth.models import Group as Role
from django.urls import reverse

from open_ams.accounts.models import User
from open_ams.billing.prototype import SESSION_KEY
from open_ams.people.models import Person
from tests.helpers import with_mfa

pytestmark = pytest.mark.django_db

DATES = {"year": "2027", "issue_date": "2026-12-01", "due_date": "2026-12-31"}


@pytest.fixture
def admin(client):
    client.force_login(with_mfa(User.objects.create_superuser("proto@example.org", password="a long passphrase here")))
    return client


@pytest.fixture
def members():
    Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")
    Person.objects.create(given_name="Cleo", family_name="Varga", member_number="1002")
    Person.objects.create(given_name="Bram", family_name="Okafor")  # no member number: not billed


def test_staff_roles_do_not_see_the_prototype(client):
    user = User.objects.create_user("clerk@example.org", password="a long passphrase here")
    user.groups.add(Role.objects.get(role__starter="executive"))
    client.force_login(user)
    assert client.get(reverse("open_ams_billing:start")).status_code != 200


def test_start_checks_the_dates_and_moves_to_the_draft(admin):
    assert admin.get(reverse("open_ams_billing:start")).status_code == 200
    bad = admin.get(reverse("open_ams_billing:start"), {**DATES, "due_date": "2026-11-01"})
    assert bad.status_code == 200 and b"before the issue date" in bad.content
    good = admin.get(reverse("open_ams_billing:start"), DATES)
    assert good.status_code == 302 and good["Location"].startswith(reverse("open_ams_billing:draft"))


def test_the_draft_bills_people_with_a_member_number(admin, members):
    page = admin.get(reverse("open_ams_billing:draft"), DATES)
    assert page.status_code == 200
    assert page.context["counts"]["invoices"] == 2
    assert page.context["total"] == 2 * page.context["per_invoice"]
    assert b"Quill" in page.content and b"Okafor" not in page.content


def test_issuing_needs_the_confirm_box(admin, members):
    url = reverse("open_ams_billing:draft") + "?year=2027&issue_date=2026-12-01&due_date=2026-12-31"
    refused = admin.post(url, {})
    assert refused.status_code == 200 and b"Tick the box" in refused.content
    assert SESSION_KEY not in admin.session
    issued = admin.post(url, {"confirmed": "yes"})
    assert issued.status_code == 302 and issued["Location"] == reverse("open_ams_billing:progress")
    assert admin.session[SESSION_KEY]["total"] == 2


def test_progress_serves_the_fragment_to_htmx(admin, members):
    session = admin.session
    session[SESSION_KEY] = {"total": 2, "started": datetime.datetime.now().timestamp() - 60}
    session.save()
    full = admin.get(reverse("open_ams_billing:progress"))
    assert full.status_code == 200 and b"htmx" in full.content
    fragment = admin.get(reverse("open_ams_billing:progress"), headers={"HX-Request": "true"})
    assert fragment.status_code == 200 and b"<html" not in fragment.content
    assert fragment.context["progress"]["finished"]
