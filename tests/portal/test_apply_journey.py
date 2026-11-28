# SPDX-License-Identifier: AGPL-3.0-or-later
"""The join journey in a real browser (#71, D-0038, the definition of done D-0113): a member with a login opens the
portal, picks a type, misses a required answer, corrects it, sends the application and sees it waiting with its steps;
staff approve it and the membership is provisional. Names are invented."""

import pytest
from django.test import override_settings
from django.urls import reverse

from open_ams.accounts.models import User
from open_ams.memberships import applications
from open_ams.memberships.models import (
    Application,
    ApplicationQuestion,
    ChecklistStep,
    MembershipType,
    Status,
    TypeChecklistStep,
)
from open_ams.people.models import Organization, Person
from tests.helpers import starter_code_lists

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]


def test_a_member_applies_and_staff_approve(browser, live_server, client):
    if not ChecklistStep.objects.exists():
        starter_code_lists()
    association = Organization.objects.create(name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION)
    user = User.objects.create_user("ada@example.org")
    person = Person.objects.create(given_name="Ada", family_name="Quill", account=user)
    mtype = MembershipType.objects.create(code="associate", label="Associate", applications_open=True)
    ApplicationQuestion.objects.create(membership_type=mtype, key="firm", label="Your firm")
    TypeChecklistStep.objects.create(membership_type=mtype, step=ChecklistStep.objects.get(code="orientation"))

    with override_settings(ASSOCIATION_UUID=association.uuid, ASSOCIATION_TIME_ZONE="UTC"):
        client.force_login(user)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        context.add_cookies([{"name": "sessionid", "value": client.cookies["sessionid"].value, "url": live_server.url}])
        page = context.new_page()
        page.goto(live_server.url + reverse("portal:home"))
        page.get_by_role("link", name="Apply", exact=True).first.click()
        page.get_by_role("link", name="Apply Associate").click()
        page.get_by_role("button", name="Send application").click()
        assert page.get_by_role("alert").count() == 1  # the firm is required
        page.get_by_label("Your firm").fill("Example Realty")
        page.get_by_role("button", name="Send application").click()
        page.wait_for_url(live_server.url + reverse("memberships_portal:apply_list"))
        assert page.get_by_text("Thank you: your application was sent.").is_visible()
        assert page.get_by_text("Orientation attended: to do").is_visible()
        context.close()

        application = Application.objects.get(person=person)
        assert application.answers == {"firm": "Example Realty"}
        staff = User.objects.create_superuser("staff@example.org", password="a long passphrase here")
        applications.approve(application, by=staff)
        application.membership.refresh_from_db()
        assert application.membership.status == Status.PROVISIONAL
