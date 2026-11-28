# SPDX-License-Identifier: AGPL-3.0-or-later
"""Membership applications without payment (#71, D-0038, D-0164): submit, checks that inform and never reject,
approval to provisional or active, checklist steps, rejection, the messages, the work queue, the staff screens and the
portal pages. Names are invented."""

import datetime

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from open_ams import attention
from open_ams.accounts.models import User
from open_ams.memberships import applications, registry
from open_ams.memberships.models import (
    Application,
    ApplicationQuestion,
    ChecklistStep,
    EligibilityRule,
    MembershipTerm,
    MembershipType,
    Status,
    TypeChecklistStep,
)
from open_ams.notifications.models import Message
from open_ams.people.models import ContactType, EmailAddress, Person
from open_ams.permissions import SYNC_SUBJECT, can_see, member, staff
from tests.memberships.test_lifecycle import here  # noqa: F401 (fixture)
from tests.memberships.test_memberships import join, login, make_user

pytestmark = pytest.mark.django_db

D = datetime.date
TODAY = D(2026, 6, 10)


@pytest.fixture
def ada() -> Person:
    user = User.objects.create_user("ada@example.org", password="a long passphrase here")
    person = Person.objects.create(given_name="Ada", family_name="Quill", birth_date=D(1990, 1, 1), account=user)
    email_type = ContactType.objects.get(kind="email", code="home")
    EmailAddress.objects.create(person=person, email="ada@example.org", type=email_type, is_preferred=True)
    return person


@pytest.fixture
def associate() -> MembershipType:
    mtype = MembershipType.objects.create(code="associate", label="Associate", applications_open=True)
    ApplicationQuestion.objects.create(membership_type=mtype, key="firm", label="Your firm", sort_order=0)
    ApplicationQuestion.objects.create(
        membership_type=mtype,
        key="heard",
        label="How did you hear of us?",
        kind=ApplicationQuestion.Kind.CHOICE,
        choices=["A member", "Online"],
        required=False,
        sort_order=1,
    )
    ApplicationQuestion.objects.create(
        membership_type=mtype, key="licensed", label="Licensed?", kind=ApplicationQuestion.Kind.YES_NO, sort_order=2
    )
    return mtype


@pytest.fixture
def with_steps(associate) -> MembershipType:
    for order, code in enumerate(("orientation", "documents")):
        step, _made = ChecklistStep.objects.get_or_create(code=code, defaults={"label": code.title()})
        TypeChecklistStep.objects.create(membership_type=associate, step=step, sort_order=order)
    return associate


@pytest.fixture
def clerk():
    return make_user("clerk", "membership")


ANSWERS = {"firm": "Example Realty", "licensed": True}


def _kinds(person: Person) -> list[str]:
    return list(Message.objects.filter(person=person).order_by("pk").values_list("kind", flat=True))


# --- the service ---


def test_submit_makes_an_applied_membership_with_open_steps_and_sends_received(here, ada, with_steps):  # noqa: F811
    application = applications.submit(ada, with_steps, answers=ANSWERS, today=TODAY)
    assert application.membership.status == Status.APPLIED
    assert application.answers == ANSWERS
    assert [s.step.code for s in application.steps.order_by("order")] == ["orientation", "documents"]
    assert application.checked_at is not None
    assert _kinds(ada) == ["memberships.application_received"]
    assert not MembershipTerm.objects.exists()


def test_a_person_applies_once_and_only_for_an_open_type(here, ada, associate):  # noqa: F811
    applications.submit(ada, associate, answers=ANSWERS, today=TODAY)
    with pytest.raises(ValidationError):
        applications.submit(ada, associate, answers=ANSWERS, today=TODAY)
    closed = MembershipType.objects.create(code="closed", label="Closed")
    assert applications.blocked(ada, closed)
    held = MembershipType.objects.create(code="held", label="Held", applications_open=True)
    join(held, ada)
    assert applications.blocked(ada, held)
    firm = MembershipType.objects.create(code="firm", label="Firm", applications_open=True, holder_kind="organization")
    assert firm not in applications.open_types()


@pytest.mark.parametrize(
    "answers",
    [
        {"licensed": True},  # the firm question is required
        {"firm": "X", "licensed": "yes"},  # yes/no is a boolean
        {"firm": "X", "licensed": True, "heard": "A friend"},  # not one of the choices
        {"firm": "X", "licensed": True, "colour": "blue"},  # no such question
    ],
)
def test_answers_are_checked(here, ada, associate, answers):  # noqa: F811
    with pytest.raises(ValidationError) as caught:
        applications.submit(ada, associate, answers=answers, today=TODAY)
    assert "answers" in caught.value.message_dict
    assert not Application.objects.exists()


def test_a_failed_check_is_recorded_and_does_not_reject(here, ada, associate, clerk):  # noqa: F811
    EligibilityRule.objects.create(membership_type=associate, check_key="maximum_age", number=30)
    registry.register_application_check(
        registry.ApplicationCheck("test_firm_known", "Firm known", lambda a: None if a.answers["firm"] else "No firm")
    )
    try:
        application = applications.submit(ada, associate, answers=ANSWERS, today=TODAY)
    finally:
        registry.unregister(application_checks=["test_firm_known"])
    results = {c["key"]: c["passed"] for c in application.checks}
    assert results == {"maximum_age": False, "test_firm_known": True}
    assert [c["key"] for c in application.failed_checks] == ["maximum_age"]
    applications.approve(application, by=clerk, today=TODAY)
    assert application.membership.__class__.objects.get(pk=application.membership_id).status == Status.ACTIVE


def test_approval_without_steps_makes_the_membership_active_with_a_first_term(here, ada, associate, clerk):  # noqa: F811
    application = applications.submit(ada, associate, answers=ANSWERS, today=D(2026, 6, 1))
    applications.approve(application, by=clerk, note="Welcome", today=TODAY)
    membership = application.membership.__class__.objects.get(pk=application.membership_id)
    assert (membership.status, membership.joined_on) == (Status.ACTIVE, TODAY)
    assert membership.terms.get().granted == MembershipTerm.Granted.JOIN
    change = membership.status_changes.get()
    assert (change.reason.code, change.created_by) == ("approved", clerk)
    application.refresh_from_db()
    assert (application.decided_by, application.decision_note) == (clerk, "Welcome")
    assert _kinds(ada)[-1] == "memberships.application_approved"


def test_approval_with_steps_open_is_provisional_until_the_last_step(here, ada, with_steps, clerk):  # noqa: F811
    application = applications.submit(ada, with_steps, answers=ANSWERS, today=TODAY)
    applications.approve(application, by=clerk, today=TODAY)
    membership = application.membership
    membership.refresh_from_db()
    assert membership.status == Status.PROVISIONAL
    first, second = application.steps.order_by("order")
    applications.tick(first, by=clerk, today=TODAY)
    applications.tick(first, by=clerk, done=False, today=TODAY)
    applications.tick(first, by=clerk, today=TODAY)
    membership.refresh_from_db()
    assert membership.status == Status.PROVISIONAL
    applications.tick(second, by=clerk, today=TODAY)
    membership.refresh_from_db()
    assert membership.status == Status.ACTIVE
    assert membership.status_changes.order_by("pk").last().reason.code == "conditions_met"
    with pytest.raises(ValidationError):
        applications.tick(first, by=clerk, done=False, today=TODAY)


def test_steps_done_before_approval_make_it_active_at_once(here, ada, with_steps, clerk):  # noqa: F811
    application = applications.submit(ada, with_steps, answers=ANSWERS, today=TODAY)
    for step in application.steps.all():
        applications.tick(step, by=clerk, today=TODAY)
    applications.approve(application, by=clerk, today=TODAY)
    application.membership.refresh_from_db()
    assert application.membership.status == Status.ACTIVE


def test_rejection_and_decisions_are_made_once_by_a_person(here, ada, associate, clerk):  # noqa: F811
    application = applications.submit(ada, associate, answers=ANSWERS, today=TODAY)
    with pytest.raises(ValidationError):
        applications.approve(application, by=None, today=TODAY)
    applications.reject(application, by=clerk, note="Not yet", today=TODAY)
    application.membership.refresh_from_db()
    assert application.membership.status == Status.REJECTED
    assert _kinds(ada)[-1] == "memberships.application_rejected"
    with pytest.raises(ValidationError):
        applications.approve(application, by=clerk, today=TODAY)
    assert applications.blocked(ada, associate) is None  # may apply again after a rejection


def test_a_person_without_an_email_address_still_applies(here, associate):  # noqa: F811
    person = Person.objects.create(given_name="Ben", family_name="Orchard")
    application = applications.submit(person, associate, answers=ANSWERS, today=TODAY)
    assert application.pk and not Message.objects.exists()


# --- the work queue and permissions ---


def test_applications_waiting_need_attention_without_the_name(here, ada, associate, clerk):  # noqa: F811
    application = applications.submit(ada, associate, answers=ANSWERS, today=TODAY)
    rows = [r for r in attention.queue(SYNC_SUBJECT)[0] if r.kind == "membership_applications"]
    assert [r.item.key for r in rows] == [str(application.pk)]
    assert "Quill" not in f"{rows[0].item.title} {rows[0].item.detail}"
    assert rows[0].item.url == reverse("open_ams_memberships:application", args=[application.pk])
    assert "membership_applications" in {r.kind for r in attention.queue(staff(clerk))[0]}
    teacher = staff(make_user("teacher", "education"))
    assert "membership_applications" not in {r.kind for r in attention.queue(teacher)[0]}
    applications.approve(application, by=clerk, today=TODAY)
    assert "membership_applications" not in {r.kind for r in attention.queue(SYNC_SUBJECT)[0]}


def test_members_see_their_application_but_not_the_checks_or_note(here, ada, associate):  # noqa: F811
    subject = member(ada.account)
    assert can_see(subject, "membership_applications", "submitted_at")
    assert can_see(subject, "membership_application_steps", "done_at")
    assert not can_see(subject, "membership_applications", "checked_at")
    assert not can_see(subject, "membership_applications", "decision_note")


# --- staff screens ---


def test_staff_list_and_approve_an_application(client, here, ada, with_steps):  # noqa: F811
    application = applications.submit(ada, with_steps, answers=ANSWERS, today=TODAY)
    user = login(client, "membership")
    listing = client.get(reverse("open_ams_memberships:applications"))
    assert listing.status_code == 200 and "Associate" in listing.text
    url = reverse("open_ams_memberships:application", args=[application.pk])
    page = client.get(url)
    assert page.status_code == 200 and "Example Realty" in page.text
    assert client.post(url, {"action": "approve", "note": "Welcome"}).status_code == 302
    application.membership.refresh_from_db()
    assert application.membership.status == Status.PROVISIONAL
    for step in application.steps.all():
        client.post(url, {"action": "done", "step": step.pk})
    application.membership.refresh_from_db()
    assert application.membership.status == Status.ACTIVE
    assert set(application.steps.values_list("done_by", flat=True)) == {user.pk}


def test_staff_without_the_decide_permission_cannot_decide(client, here, ada, associate):  # noqa: F811
    application = applications.submit(ada, associate, answers=ANSWERS, today=TODAY)
    login(client, "education")
    url = reverse("open_ams_memberships:application", args=[application.pk])
    client.post(url, {"action": "approve"})
    application.membership.refresh_from_db()
    assert application.membership.status == Status.APPLIED


# --- portal ---


def test_a_member_applies_in_the_portal(client, here, ada, with_steps):  # noqa: F811
    client.force_login(ada.account)
    listing = client.get(reverse("memberships_portal:apply_list"))
    assert listing.status_code == 200 and "Associate" in listing.text
    url = reverse("memberships_portal:apply", args=["associate"])
    form = client.get(url)
    assert form.status_code == 200 and "Your firm" in form.text
    data = {
        "given_name": "Ada",
        "family_name": "Quill",
        "application-answer__firm": "",
        "application-answer__licensed": "yes",
    }
    refused = client.post(url, data)
    assert refused.status_code == 200 and not Application.objects.exists()
    data["application-answer__firm"] = "Example Realty"
    assert client.post(url, data).status_code == 302
    application = Application.objects.get()
    assert application.answers == {"firm": "Example Realty", "licensed": True}
    listing = client.get(reverse("memberships_portal:apply_list"))
    assert "Your applications" in listing.text and "Orientation" in listing.text
    assert client.get(url).status_code == 302  # already applied


def test_the_portal_shows_only_own_applications_and_open_types(client, here, ada, associate):  # noqa: F811
    other = Person.objects.create(given_name="Bram", family_name="Okafor")
    applications.submit(other, associate, answers={**ANSWERS, "firm": "Other Firm"}, today=TODAY)
    MembershipType.objects.create(code="closed", label="Closed type")
    client.force_login(ada.account)
    listing = client.get(reverse("memberships_portal:apply_list"))
    assert "Other Firm" not in listing.text and "Your applications" not in listing.text
    assert "Closed type" not in listing.text
    assert client.get(reverse("memberships_portal:apply", args=["closed"])).status_code == 404
