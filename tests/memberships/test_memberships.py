# SPDX-License-Identifier: AGPL-3.0-or-later
"""open_ams.memberships: types, memberships, terms, eligibility, the registry, catalogue, field policy, scopes,
history, the member page panel and the type screens (D-0034, D-0035, D-0037). Names are invented."""

import datetime

import pytest
from django.contrib.auth.models import Group as Role
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import override_settings
from django.urls import reverse

from open_ams import history, permissions, reporting
from open_ams.accounts.models import User
from open_ams.memberships import registry
from open_ams.memberships.install import install_types
from open_ams.memberships.models import (
    EligibilityRule,
    HolderKind,
    Membership,
    MembershipTerm,
    MembershipType,
    Status,
    TermRule,
)
from open_ams.memberships.terms import NotEligible, add_months, eligibility, grant_term, next_term_dates, term_end
from open_ams.people.merge import merge_people
from open_ams.people.models import Organization, Person
from open_ams.permissions import SYNC_SUBJECT, Access, member, staff
from open_ams.reporting.checks import check_field, problems
from tests.helpers import with_mfa

pytestmark = pytest.mark.django_db

D = datetime.date
G = MembershipTerm.Granted


def violates(callable_) -> bool:
    try:
        with transaction.atomic():
            callable_()
    except IntegrityError:
        return True
    return False


@pytest.fixture
def here() -> Organization:
    association = Organization.objects.create(name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION)
    with override_settings(ASSOCIATION_UUID=association.uuid):
        yield association


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill", birth_date=D(1990, 5, 20))


@pytest.fixture
def regular() -> MembershipType:
    return MembershipType.objects.create(code="regular", label="Regular", benefits=["portal", "voting"])


@pytest.fixture
def associate() -> MembershipType:
    return MembershipType.objects.create(
        code="associate", label="Associate", term_rule=TermRule.ANNIVERSARY, grace_days=30
    )


MARCH_5 = D(2026, 3, 5)


def join(mtype, holder, joined=MARCH_5, **fields) -> Membership:
    key = "person" if isinstance(holder, Person) else "organization"
    return Membership.objects.create(type=mtype, joined_on=joined, **{key: holder}, **fields)


# --- term dates ---


def test_months_are_added_with_the_day_kept_in_the_month():
    assert add_months(D(2026, 1, 31), 1) == D(2026, 2, 28)
    assert add_months(D(2024, 1, 31), 1) == D(2024, 2, 29)
    assert add_months(D(2026, 11, 15), 3) == D(2027, 2, 15)


@pytest.mark.parametrize(
    ("rule", "months", "renews", "start", "end"),
    [
        (TermRule.CALENDAR, 12, (1, 1), D(2026, 3, 5), D(2026, 12, 31)),  # a short first term
        (TermRule.CALENDAR, 12, (1, 1), D(2027, 1, 1), D(2027, 12, 31)),
        (TermRule.CALENDAR, 12, (7, 1), D(2026, 3, 5), D(2026, 6, 30)),
        (TermRule.CALENDAR, 12, (7, 1), D(2026, 7, 1), D(2027, 6, 30)),
        (TermRule.CALENDAR, 6, (1, 1), D(2026, 3, 5), D(2026, 6, 30)),
        (TermRule.CALENDAR, 6, (1, 1), D(2026, 7, 1), D(2026, 12, 31)),
        (TermRule.CALENDAR, 24, (1, 1), D(2026, 3, 5), D(2027, 12, 31)),
        (TermRule.ANNIVERSARY, 12, (1, 1), D(2026, 3, 5), D(2027, 3, 4)),
        (TermRule.ANNIVERSARY, 1, (1, 1), D(2026, 1, 31), D(2026, 2, 27)),
    ],
)
def test_term_end(rule, months, renews, start, end):
    mtype = MembershipType(term_rule=rule, term_months=months, renewal_month=renews[0], renewal_day=renews[1])
    assert term_end(mtype, start) == end


def test_terms_chain_from_the_join_date(here, ada, regular):
    membership = join(regular, ada)
    assert next_term_dates(membership) == (D(2026, 3, 5), D(2026, 12, 31))
    first = grant_term(membership, G.JOIN, on=D(2026, 3, 5))
    second = grant_term(membership, G.RENEWAL, on=D(2026, 12, 1))
    assert (first.start_date, first.end_date, second.start_date, second.end_date) == (
        D(2026, 3, 5), D(2026, 12, 31), D(2027, 1, 1), D(2027, 12, 31),
    )  # fmt: skip
    assert membership.current_term(D(2027, 6, 1)) == second
    assert membership.latest_term() == second


def test_terms_of_one_membership_never_overlap(here, ada, regular):
    membership = join(regular, ada)
    grant_term(membership, G.JOIN)
    with pytest.raises(ValidationError, match="already has a term"):
        grant_term(membership, G.STAFF, start=D(2026, 6, 1))
    overlap = MembershipTerm(membership=membership, start_date=D(2026, 6, 1), end_date=D(2026, 7, 1), granted=G.STAFF)
    assert violates(overlap.save)
    backwards = MembershipTerm(membership=membership, start_date=D(2025, 6, 1), end_date=D(2025, 5, 1), granted="staff")
    assert violates(backwards.save)


def test_the_grace_period_marks_renewal_due(here, ada, associate):
    membership = join(associate, ada, joined=D(2025, 3, 5))
    grant_term(membership, G.JOIN)  # to 2026-03-04
    assert not membership.renewal_due(D(2026, 3, 4))
    assert membership.renewal_due(D(2026, 3, 5)) and membership.renewal_due(D(2026, 4, 3))
    assert not membership.renewal_due(D(2026, 4, 4))  # grace over: the lapse job's (#69)
    assert list(Membership.objects.renewal_due(D(2026, 3, 20))) == [membership]
    assert not Membership.objects.renewal_due(D(2026, 4, 4)).exists()
    Membership.objects.filter(pk=membership.pk).update(status=Status.SUSPENDED)
    membership.refresh_from_db()
    assert not membership.renewal_due(D(2026, 3, 20))
    assert not Membership.objects.renewal_due(D(2026, 3, 20)).exists()


# --- memberships ---


def test_a_membership_has_one_holder_of_the_kind_its_type_allows(here, ada, regular):
    firm = Organization.objects.create(name="Quill Partners", kind=Organization.Kind.COMPANY)
    assert violates(lambda: Membership.objects.create(type=regular, joined_on=D(2026, 1, 1)))
    assert violates(
        lambda: Membership.objects.create(type=regular, person=ada, organization=firm, joined_on=D(2026, 1, 1))
    )
    with pytest.raises(ValidationError, match="kind of holder"):
        Membership(type=regular, organization=firm, joined_on=D(2026, 1, 1)).full_clean()
    regular.holder_kind = HolderKind.EITHER
    regular.save()
    Membership(type=regular, organization=firm, joined_on=D(2026, 1, 1)).full_clean()


def test_a_membership_is_with_this_association_unless_another_is_chosen(here, ada, regular):
    assert join(regular, ada).association == here
    state = Organization.objects.create(name="Example State Association", kind=Organization.Kind.ASSOCIATION)
    elsewhere = join(regular, ada, association=state)  # any number, here or elsewhere (D-0035)
    assert elsewhere.association == state and ada.memberships.count() == 2
    office = Organization.objects.create(name="Quill Partners", kind=Organization.Kind.COMPANY)
    with pytest.raises(ValidationError, match="Choose an association"):
        Membership(type=regular, person=ada, association=office, joined_on=D(2026, 1, 1)).full_clean()


def test_without_the_setting_the_association_must_be_chosen(ada, regular):
    with override_settings(ASSOCIATION_UUID=None), pytest.raises(ValidationError, match="OPEN_AMS_ASSOCIATION"):
        Membership(type=regular, person=ada, joined_on=D(2026, 1, 1)).full_clean()


def test_types_and_holders_in_use_cannot_be_deleted(here, ada, regular):
    join(regular, ada)
    with pytest.raises(ProtectedError):
        regular.delete()
    with pytest.raises(ProtectedError):
        ada.delete()


def test_a_merge_moves_memberships_to_the_survivor(here, ada, regular):
    twin = Person.objects.create(given_name="Ada", family_name="Quill")
    membership = join(regular, twin)
    clerk = User.objects.create_user("boss@example.org", password="a long passphrase here")
    clerk.groups.add(Role.objects.get(role__starter="executive"))
    merge_people(ada, twin, by=staff(User.objects.get(pk=clerk.pk)))
    membership.refresh_from_db()
    assert membership.person == ada


def test_a_layer_validator_runs_on_clean(here, ada, regular):
    def one_only(membership):
        if Membership.objects.filter(person=membership.person_id).exclude(pk=membership.pk).exists():
            raise ValidationError("one only")

    registry.register_validator(one_only)
    try:
        join(regular, ada).full_clean()
        with pytest.raises(ValidationError, match="one only"):
            Membership(type=regular, person=ada, joined_on=D(2026, 1, 1)).full_clean()
    finally:
        registry._VALIDATORS.remove(one_only)


def test_changes_are_recorded_in_the_history(here, ada, regular):
    membership = join(regular, ada)
    grant_term(membership, G.JOIN)
    membership.ended_on = D(2026, 6, 1)
    membership.save()
    assert [e.pgh_label for e in history.events_for(membership)] == ["update", "insert"]
    rule = EligibilityRule.objects.create(membership_type=regular, check_key="minimum_age", number=18)
    assert [e.pgh_label for e in history.events_for(rule)] == ["insert"]
    assert history.events_for(membership.terms.get()).count() == 1


# --- eligibility ---


def test_age_checks(here, ada, regular):
    EligibilityRule.objects.create(membership_type=regular, check_key="minimum_age", number=36)
    assert eligibility(regular, ada, D(2026, 5, 19)) == ["Younger than the minimum age of 36."]
    assert eligibility(regular, ada, D(2026, 5, 20)) == []
    ada.birth_date = None
    assert eligibility(regular, ada, D(2026, 5, 20)) == ["No birth date is on record for the age check."]
    regular.eligibility_checks.update(check_key="maximum_age", number=30)
    ada.birth_date = D(1990, 5, 20)
    assert eligibility(regular, ada, D(2026, 5, 20)) == ["Older than the maximum age of 30."]


def test_the_holds_another_type_check(here, ada, regular, associate):
    EligibilityRule.objects.create(membership_type=associate, check_key="holds_type", other_type=regular)
    assert eligibility(associate, ada, D(2026, 6, 1)) == ["Does not hold a Regular membership."]
    held = join(regular, ada, joined=D(2026, 3, 5))
    assert eligibility(associate, ada, D(2026, 6, 1)) == []
    assert eligibility(associate, ada, D(2026, 3, 4)) != []  # not yet joined
    Membership.objects.filter(pk=held.pk).update(status=Status.LAPSED)
    assert eligibility(associate, ada, D(2026, 6, 1)) != []


def test_a_join_or_renewal_needs_the_checks_and_an_import_may_skip_them(here, ada, regular):
    EligibilityRule.objects.create(membership_type=regular, check_key="minimum_age", number=60)
    membership = join(regular, ada)
    with pytest.raises(NotEligible) as refused:
        grant_term(membership, G.JOIN, on=D(2026, 3, 5))
    assert refused.value.reasons == ["Younger than the minimum age of 60."]
    assert not membership.terms.exists()
    grant_term(membership, G.IMPORT, on=D(2026, 3, 5))
    grant_term(membership, G.RENEWAL, check=False)
    assert membership.terms.count() == 2


def test_an_organization_fails_an_age_check_and_its_type_must_allow_it(here, regular):
    firm = Organization.objects.create(name="Quill Partners", kind=Organization.Kind.COMPANY)
    EligibilityRule.objects.create(membership_type=regular, check_key="minimum_age", number=18)
    assert eligibility(regular, firm) == [
        "This membership type cannot be held by this kind of holder.",
        "Only a person can pass an age check.",
    ]


def test_a_check_row_needs_a_known_check_and_its_setting(regular):
    with pytest.raises(ValidationError, match="needs a number"):
        EligibilityRule(membership_type=regular, check_key="minimum_age").full_clean()
    with pytest.raises(ValidationError, match="other membership type"):
        EligibilityRule(membership_type=regular, check_key="holds_type").full_clean()
    with pytest.raises(ValidationError):
        EligibilityRule(membership_type=regular, check_key="no_such_check").full_clean()
    EligibilityRule(membership_type=regular, check_key="minimum_age", number=18).full_clean()


def test_a_check_no_longer_registered_fails_the_holder(ada, regular):
    EligibilityRule.objects.create(membership_type=regular, check_key="retired_check")
    assert eligibility(regular, ada) == ["The check retired_check is no longer available."]


def test_benefits_come_from_the_registry(regular):
    regular.full_clean()
    regular.benefits = ["portal", "free_parking"]
    with pytest.raises(ValidationError):
        regular.full_clean()


# --- registry ---


def test_the_registry_refuses_a_second_key_and_unknown_settings():
    with pytest.raises(ValueError, match="twice"):
        registry.register_check(registry.EligibilityCheck("minimum_age", "Age", lambda h, r, on: None))
    with pytest.raises(ValueError, match="twice"):
        registry.register_benefit(registry.BenefitFlag("portal", "Portal"))
    with pytest.raises(ValueError, match="unknown settings"):
        registry.EligibilityCheck("x", "X", lambda h, r, on: None, uses={"colour"})


def test_a_layer_check_and_type_are_installed_once(here, ada):
    registry.register_check(
        registry.EligibilityCheck("test_licence", "Holds a licence", lambda h, r, on: f"needs {r.code}", uses={"code"})
    )
    registry.register_benefit(registry.BenefitFlag("test_mls", "MLS access"))
    licence = (("test_licence", {"code": "re"}),)
    registry.register_type(registry.TypeSpec("test_pro", "Pro", benefits=("portal", "test_mls"), checks=licence))
    try:
        assert install_types() == 1
        pro = MembershipType.objects.get(code="test_pro")
        assert pro.benefits == ["portal", "test_mls"]
        assert eligibility(pro, ada) == ["needs re"]
        pro.label = "Professional member"
        pro.save()
        assert install_types() == 0
        pro.refresh_from_db()
        assert pro.label == "Professional member"  # staff edits stay
    finally:
        registry.unregister(checks=["test_licence"], benefits=["test_mls"], types=["test_pro"])


# --- catalogue, field policy and scopes ---


def make_user(name: str, *roles: str) -> User:
    user = User.objects.create_user(f"{name}@example.org", password="a long passphrase here")
    for role in roles:
        user.groups.add(Role.objects.get(role__starter=role))
    return User.objects.get(pk=user.pk)


def test_the_memberships_catalogue_passes_its_checks():
    assert problems(reporting.catalogue) == []
    from open_ams.permissions.checks import problems as permission_problems

    assert permission_problems(permissions.service) == []


SOURCES = ("membership_types", "memberships", "membership_terms")


def every_path():
    return [(key, path) for key in SOURCES for path in reporting.catalogue.paths(key, depth=1)]


@pytest.mark.parametrize(("source", "path"), every_path())
def test_every_memberships_field_filters_groups_sums_and_exports(source, path, here, ada, regular):
    grant_term(join(regular, ada), G.JOIN)
    check_field(reporting.catalogue, source, path)


def test_dated_fields_are_marked_and_people_reach_their_memberships(here, ada, regular):
    grant_term(join(regular, ada), G.JOIN)
    dated = {
        (key, f.key) for key in SOURCES for f in reporting.catalogue.source(key).fields if f.dated
    }  # fmt: skip
    assert dated == {
        ("memberships", "joined_on"), ("memberships", "ended_on"),
        ("membership_terms", "start_date"), ("membership_terms", "end_date"),
    }  # fmt: skip
    check_field(reporting.catalogue, "people", "memberships.type")
    resolved = reporting.resolve("people", "memberships.term_end")
    assert list(Person.objects.annotate(t=resolved.expression()).values_list("t", flat=True)) == [D(2026, 12, 31)]
    check_field(reporting.catalogue, "organizations", "association_memberships.status")


def test_starter_roles_hold_the_memberships_permissions():
    def codenames(starter):
        return set(Role.objects.get(role__starter=starter).permissions.values_list("codename", flat=True))

    assert {"add_membership", "change_membershiptype", "add_eligibilityrule"} <= codenames("membership")
    assert "delete_membershiptype" not in codenames("membership")
    assert "delete_membershiptype" in codenames("executive")
    assert "view_membershipterm" in codenames("read_only") and "change_membership" not in codenames("read_only")


def test_members_see_their_own_memberships_and_terms_only(here, ada, regular):
    you = make_user("you")
    ada.account = you
    ada.save()
    other = Person.objects.create(given_name="Bram", family_name="Okafor")
    grant_term(join(regular, ada), G.JOIN)
    grant_term(join(regular, other), G.JOIN)
    subject = member(you)
    assert [m.person for m in permissions.scoped(subject, "memberships")] == [ada]
    assert permissions.scoped(subject, "membership_terms").count() == 1
    assert permissions.scoped(member(None), "memberships").count() == 0
    assert permissions.scoped(SYNC_SUBJECT, "membership_terms").count() == 2
    assert permissions.field_access(subject, "memberships", "status") is Access.VIEW
    assert permissions.field_access(subject, "membership_terms", "granted") is Access.NONE
    clerk = staff(make_user("clerk", "membership"))
    assert permissions.field_access(clerk, "memberships", "status") is Access.EDIT


# --- staff screens ---


def login(client, *roles: str):
    user = make_user("clerk", *roles)
    client.force_login(with_mfa(user))
    return user


def test_the_member_page_shows_memberships_terms_and_renewal_due(client, here, ada, associate):
    membership = join(associate, ada, joined=D(2024, 3, 5))
    grant_term(membership, G.JOIN)
    grant_term(membership, G.RENEWAL)  # to 2026-03-04
    login(client, "membership")
    with override_settings(ASSOCIATION_TIME_ZONE="UTC"):
        page = client.get(reverse("open_ams_people:member", args=[ada.pk]))
    assert page.status_code == 200
    assert b"Associate" in page.content and b"Riverbend Area Association" in page.content
    assert b"1 earlier term" in page.content


def test_a_person_without_memberships_shows_none(client, ada):
    login(client, "read_only")
    page = client.get(reverse("open_ams_people:member", args=[ada.pk]))
    assert page.status_code == 200 and b"Memberships" in page.content


def test_the_type_screens_follow_the_roles(client, regular):
    login(client, "membership")
    index = client.get(reverse("membership_types:index"))
    assert index.status_code == 200 and b"Regular" in index.content
    assert client.get(reverse("membership_types:add")).status_code == 200
    assert client.get(reverse("membership_types:edit", args=[regular.pk])).status_code == 200
    assert client.get(reverse("membership_types:delete", args=[regular.pk])).status_code != 200
    client.logout()
    login_as = make_user("reader", "read_only")
    client.force_login(with_mfa(login_as))
    assert client.get(reverse("membership_types:index")).status_code == 200
    assert client.get(reverse("membership_types:add")).status_code != 200


def test_staff_add_a_type_with_an_eligibility_check(client, regular):
    login(client, "membership")
    data = {
        "label": "Student", "code": "student", "description": "", "active": "on", "order": "3",
        "holder_kind": "person", "term_rule": "anniversary", "term_months": "12", "renewal_month": "1",
        "renewal_day": "1", "grace_days": "30", "benefits": ["portal", "member_prices"],
        "eligibility_checks-TOTAL_FORMS": "1", "eligibility_checks-INITIAL_FORMS": "0",
        "application_questions-TOTAL_FORMS": "0", "application_questions-INITIAL_FORMS": "0",
        "checklist_steps-TOTAL_FORMS": "0", "checklist_steps-INITIAL_FORMS": "0",
        "eligibility_checks-MIN_NUM_FORMS": "0", "eligibility_checks-MAX_NUM_FORMS": "1000",
        "eligibility_checks-0-check_key": "maximum_age", "eligibility_checks-0-number": "30",
        "eligibility_checks-0-other_type": "", "eligibility_checks-0-code": "",
        "eligibility_checks-0-ORDER": "1", "eligibility_checks-0-id": "", "eligibility_checks-0-DELETE": "",
    }  # fmt: skip
    response = client.post(reverse("membership_types:add"), data)
    assert response.status_code == 302, response.content.decode()[:3000]
    student = MembershipType.objects.get(code="student")
    assert student.benefits == ["portal", "member_prices"]
    assert [(r.check_key, r.number) for r in student.eligibility_checks.all()] == [("maximum_age", 30)]
    data["code"], data["eligibility_checks-0-number"] = "student2", ""
    refused = client.post(reverse("membership_types:add"), data)
    assert refused.status_code == 200 and not MembershipType.objects.filter(code="student2").exists()
