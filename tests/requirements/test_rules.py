# SPDX-License-Identifier: AGPL-3.0-or-later
"""The requirement engine (#74, D-0039, D-0167): rule types and their settings, cycles, the new-member window,
exemptions, the stored status and when it is worked out again. Names and courses are invented."""

import datetime
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse

from open_ams import attention, permissions, reporting
from open_ams.memberships import lifecycle
from open_ams.memberships.models import Membership, MembershipType
from open_ams.memberships.models import Status as S
from open_ams.people.merge import merge_people
from open_ams.people.models import Organization, Person
from open_ams.permissions import SYNC_SUBJECT, member, staff
from open_ams.reporting.checks import check_field, problems
from open_ams.requirements import engine, evidence, rules, tasks
from open_ams.requirements.models import (
    Credential,
    CredentialType,
    CycleKind,
    Evidence,
    EvidenceKind,
    RequirementExemption,
    RequirementRule,
    RequirementState,
    RequirementStatus,
)
from tests.memberships.test_memberships import login, make_user

pytestmark = pytest.mark.django_db

D = datetime.date
MET, DUE, OVERDUE, EXEMPT = (
    RequirementState.MET,
    RequirementState.DUE,
    RequirementState.OVERDUE,
    RequirementState.EXEMPT,
)


class Clock:
    day = D(2026, 6, 1)


@pytest.fixture(autouse=True)
def clock(monkeypatch) -> Clock:
    """The engine's 'today' (signals recalculate on it)."""
    found = Clock()
    monkeypatch.setattr(engine, "association_today", lambda: found.day)
    return found


@pytest.fixture
def here():
    association = Organization.objects.create(name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION)
    with override_settings(ASSOCIATION_UUID=association.uuid):
        yield association


@pytest.fixture
def regular() -> MembershipType:
    return MembershipType.objects.create(code="regular", label="Regular")


@pytest.fixture
def emeritus() -> MembershipType:
    return MembershipType.objects.create(code="emeritus", label="Emeritus")


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")


@pytest.fixture
def ce() -> EvidenceKind:
    return EvidenceKind.objects.get(code="continuing_education")


@pytest.fixture
def ethics() -> EvidenceKind:
    return EvidenceKind.objects.create(code="ethics", label="Ethics training")


def make_rule(types, **fields) -> RequirementRule:
    kinds = fields.pop("kinds", ())
    exempt = fields.pop("exempt", ())
    values = {
        "code": "ce_hours", "label": "Continuing education", "rule_type": "credit_hours", "hours": Decimal(12),
        "cycle_kind": CycleKind.FIXED, "cycle_months": 12, "cycle_starts_on": D(2026, 1, 1),
    } | fields  # fmt: skip
    rule = RequirementRule(**values)
    rule.full_clean()
    rule.save()
    rule.membership_types.set(types)
    rule.evidence_kinds.set(kinds)
    rule.exempt_types.set(exempt)
    return rule


JOINED = D(2025, 3, 5)


def join(mtype, person, joined=JOINED, **fields) -> Membership:
    return Membership.objects.create(type=mtype, person=person, joined_on=joined, **fields)


def course(person, kind, day, hours="3", **fields) -> Evidence:
    return evidence.record(
        person, kind=kind, title="Contract Law Update", hours=Decimal(hours), completed_on=day, **fields
    )


def statuses(person, rule=None) -> list[tuple]:
    rows = RequirementStatus.objects.filter(person=person)
    if rule is not None:
        rows = rows.filter(rule=rule)
    return list(rows.order_by("cycle_start").values_list("cycle_start", "deadline", "state"))


def current(person, rule) -> RequirementStatus:
    return RequirementStatus.objects.filter(person=person, rule=rule).order_by("-cycle_start").first()


# --- rule types and settings ---


def test_the_core_rule_types():
    assert set(rules.rule_types()) >= {"credit_hours", "course", "credential", "document"}


def test_a_rule_type_is_registered_once_and_names_known_settings():
    with pytest.raises(ValueError, match="twice"):
        rules.register_rule_type(rules.RuleType("course", "Again", rules.course))
    with pytest.raises(ValueError, match="unknown settings"):
        rules.RuleType("x", "X", rules.course, needs={"colour"})


@pytest.mark.parametrize(
    ("fields", "field"),
    [
        ({"rule_type": "credit_hours", "hours": None}, "hours"),
        ({"rule_type": "credential"}, "credential_type"),
        ({"rule_type": "document"}, "valid_months"),
        ({"cycle_starts_on": None}, "cycle_starts_on"),
        ({"rule_type": "unknown"}, "rule_type"),
    ],
)
def test_a_rule_needs_the_settings_of_its_type(fields, field):
    values = {
        "code": "r", "label": "R", "rule_type": "credit_hours", "hours": Decimal(1), "cycle_starts_on": D(2026, 1, 1),
    }  # fmt: skip
    with pytest.raises(ValidationError) as caught:
        RequirementRule(**(values | fields)).full_clean()
    assert field in caught.value.message_dict


# --- cycles ---


@pytest.mark.parametrize(
    ("anchor", "months", "on", "cycle"),
    [
        (D(2025, 1, 1), 36, D(2026, 6, 1), (D(2025, 1, 1), D(2027, 12, 31))),
        (D(2025, 1, 1), 36, D(2028, 1, 1), (D(2028, 1, 1), D(2030, 12, 31))),
        (D(2025, 1, 1), 36, D(2024, 12, 31), (D(2022, 1, 1), D(2024, 12, 31))),
        (D(2026, 7, 1), 12, D(2026, 6, 30), (D(2025, 7, 1), D(2026, 6, 30))),
        (D(2026, 1, 31), 1, D(2026, 2, 27), (D(2026, 1, 31), D(2026, 2, 27))),
        (D(2026, 1, 31), 1, D(2026, 2, 28), (D(2026, 2, 28), D(2026, 3, 30))),
        (D(2026, 1, 31), 1, D(2026, 3, 1), (D(2026, 2, 28), D(2026, 3, 30))),
    ],
)
def test_fixed_cycles_follow_on_from_the_first(anchor, months, on, cycle):
    rule = RequirementRule(cycle_kind=CycleKind.FIXED, cycle_months=months, cycle_starts_on=anchor)
    start, end = engine.cycle_for(rule, D(2020, 1, 1), on)
    assert start <= on <= end
    assert (start, end) == cycle


def test_rolling_cycles_start_on_the_join_date():
    rule = RequirementRule(cycle_kind=CycleKind.FROM_JOIN, cycle_months=24)
    assert engine.cycle_for(rule, D(2023, 5, 10), D(2026, 6, 1)) == (D(2025, 5, 10), D(2027, 5, 9))


def test_cycles_from_the_last_completion():
    rule = RequirementRule(cycle_kind=CycleKind.FROM_COMPLETION, cycle_months=12)
    joined = D(2025, 3, 5)
    assert engine.cycle_for(rule, joined, D(2025, 6, 1)) == (D(2025, 3, 5), D(2026, 3, 4))
    met = RequirementStatus(cycle_start=joined, cycle_end=D(2026, 3, 4), state=MET, met_on=D(2025, 9, 1))
    assert engine.cycle_for(rule, joined, D(2026, 1, 1), met) == (D(2025, 3, 5), D(2026, 3, 4))
    assert engine.cycle_for(rule, joined, D(2026, 3, 5), met) == (D(2025, 9, 1), D(2026, 8, 31))
    late = RequirementStatus(cycle_start=joined, cycle_end=D(2026, 3, 4), state=OVERDUE)
    assert engine.cycle_for(rule, joined, D(2026, 9, 1), late) == (D(2025, 3, 5), D(2026, 3, 4))


# --- status ---


def test_credit_hours_are_due_then_met(here, regular, ada, ce):
    rule = make_rule([regular], kinds=[ce])
    join(regular, ada)
    assert statuses(ada) == [(D(2026, 1, 1), D(2026, 12, 31), DUE)]
    course(ada, ce, D(2026, 2, 1), hours="8")
    assert current(ada, rule).progress == Decimal(8)
    course(ada, ce, D(2025, 12, 1), hours="8")  # last cycle: does not count
    assert current(ada, rule).state == DUE
    course(ada, ce, D(2026, 4, 1), hours="5")
    row = current(ada, rule)
    assert (row.state, row.met_on, row.progress) == (MET, D(2026, 4, 1), Decimal(13))


def test_only_approved_evidence_of_the_rule_kinds_counts(here, regular, ada, ce, ethics):
    rule = make_rule([regular], kinds=[ethics], hours=Decimal(2))
    join(regular, ada)
    course(ada, ce, D(2026, 2, 1))
    assert current(ada, rule).state == DUE
    pending = Evidence.objects.create(
        person=ada, kind=ethics, title="Ethics", hours=Decimal(3), completed_on=D(2026, 2, 1), status="pending"
    )
    assert current(ada, rule).state == DUE
    evidence.approve(pending, by=make_user("clerk", "membership"))
    assert current(ada, rule).state == MET
    pending.delete()
    assert current(ada, rule).state == DUE


def test_due_becomes_overdue_after_the_deadline_and_late_evidence_clears_it(here, regular, ada, ethics, clock):
    rule = make_rule([regular], code="coe", rule_type="course", hours=None, kinds=[ethics], cycle_months=36,
                     cycle_starts_on=D(2025, 1, 1))  # fmt: skip
    join(regular, ada, joined=D(2020, 3, 5))
    clock.day = D(2028, 1, 2)
    engine.recalculate_all()
    assert statuses(ada) == [(D(2025, 1, 1), D(2027, 12, 31), OVERDUE), (D(2028, 1, 1), D(2030, 12, 31), DUE)]
    clock.day = D(2028, 1, 10)
    course(ada, ethics, D(2028, 1, 10))
    assert statuses(ada, rule)[0][2] == MET
    assert current(ada, rule).state == MET  # the same course is in the new cycle too


def test_a_valid_credential(here, regular, ada):
    licence = CredentialType.objects.create(code="re_license", label="Real estate license", kind="license")
    rule = make_rule([regular], code="licence", rule_type="credential", hours=None, credential_type=licence,
                     region="ex")  # fmt: skip
    join(regular, ada)
    held = Credential.objects.create(person=ada, type=licence, region="OT", expires_on=D(2027, 1, 1))
    assert current(ada, rule).state == DUE
    held.region = "EX"
    held.save()
    row = current(ada, rule)
    assert (row.state, row.met_on) == (MET, D(2026, 6, 1))
    engine.recalculate_person(ada.pk, on=D(2026, 7, 1))
    assert current(ada, rule).met_on == D(2026, 6, 1)  # the first day it was met is kept
    held.status = "suspended"
    held.save()
    assert current(ada, rule).state == DUE


def test_a_document_on_file_stays_valid_for_its_months(here, regular, ada, ce, media):
    rule = make_rule([regular], code="insurance", rule_type="document", hours=None, valid_months=6, kinds=[ce],
                     cycle_months=120, cycle_starts_on=D(2020, 1, 1))  # fmt: skip
    join(regular, ada)
    course(ada, ce, D(2026, 3, 1))  # no file: does not count
    assert current(ada, rule).state == DUE
    from tests.requirements.test_evidence import pdf

    course(ada, ce, D(2026, 3, 1), file=pdf())
    assert current(ada, rule).state == MET
    engine.recalculate_person(ada.pk, on=D(2026, 9, 2))
    assert current(ada, rule).state == DUE


@pytest.fixture
def media(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    return tmp_path


def test_new_members_get_their_own_deadline(here, regular, ada, ethics):
    rule = make_rule([regular], code="coe", rule_type="course", hours=None, kinds=[ethics], cycle_months=36,
                     cycle_starts_on=D(2025, 1, 1), new_member_days=365)  # fmt: skip
    join(regular, ada, joined=D(2027, 10, 1))
    engine.recalculate_person(ada.pk, on=D(2027, 10, 1))
    assert statuses(ada, rule) == [(D(2025, 1, 1), D(2028, 9, 30), DUE)]
    course(ada, ethics, D(2027, 11, 1))
    engine.recalculate_person(ada.pk, on=D(2028, 2, 1))
    assert [s for _start, _deadline, s in statuses(ada, rule)] == [MET, MET]  # counts for 2028-2030 too


def test_the_window_may_not_count_for_the_next_cycle(here, regular, ada, ethics):
    rule = make_rule(
        [regular], code="coe", rule_type="course", hours=None, kinds=[ethics], cycle_months=36,
        cycle_starts_on=D(2025, 1, 1), new_member_days=365, window_counts_for_next_cycle=False,
    )  # fmt: skip
    join(regular, ada, joined=D(2027, 10, 1))
    course(ada, ethics, D(2028, 3, 1))
    engine.recalculate_person(ada.pk, on=D(2028, 3, 2))
    assert [s for _start, _deadline, s in statuses(ada, rule)] == [MET, DUE]


def test_exemptions_by_person_and_by_type(here, regular, emeritus, ada, ce):
    rule = make_rule([regular], kinds=[ce], exempt=[emeritus])
    join(regular, ada)
    clerk = make_user("clerk", "membership")
    leave = RequirementExemption.objects.create(
        person=ada, rule=rule, reason="Medical leave", starts_on=D(2026, 5, 1), ends_on=D(2026, 8, 31),
        granted_by=clerk,
    )  # fmt: skip
    assert current(ada, rule).state == EXEMPT
    engine.recalculate_person(ada.pk, on=D(2026, 9, 1))
    assert current(ada, rule).state == DUE
    leave.delete()
    join(emeritus, ada)
    engine.recalculate_person(ada.pk, on=D(2026, 9, 1))
    assert current(ada, rule).state == EXEMPT
    course(ada, ce, D(2026, 2, 1), hours="12")
    assert current(ada, rule).state == MET  # met wins over exempt


def test_rules_apply_only_to_holders_of_their_types_with_this_association(here, regular, ada, ce):
    rule = make_rule([regular], kinds=[ce])
    elsewhere = Organization.objects.create(name="Lakeside Association", kind=Organization.Kind.ASSOCIATION)
    join(regular, ada, association=elsewhere)
    assert statuses(ada) == []
    mine = join(regular, ada, status=S.APPLIED)
    assert statuses(ada) == []
    lifecycle.move(mine, S.ACTIVE, reason="approved", source="staff", by=make_user("clerk", "membership"))
    assert statuses(ada, rule) == [(D(2026, 1, 1), D(2026, 12, 31), DUE)]


def test_rows_go_when_the_rule_stops_applying_but_met_rows_stay(here, regular, ada, ce, clock):
    rule = make_rule([regular], kinds=[ce], hours=Decimal(3))
    membership = join(regular, ada)
    course(ada, ce, D(2025, 2, 1))
    clock.day = D(2025, 6, 1)
    engine.recalculate_all()
    clock.day = D(2026, 6, 1)
    engine.recalculate_all()
    assert [s for *_rest, s in statuses(ada, rule)] == [MET, DUE]
    Membership.objects.filter(pk=membership.pk).update(status=S.LAPSED)
    engine.recalculate_all()
    assert [s for *_rest, s in statuses(ada, rule)] == [MET]
    rule.active = False
    rule.save()
    assert [s for *_rest, s in statuses(ada, rule)] == [MET]


def test_a_rule_change_queues_a_recalculation(here, regular, ada, ce, django_capture_on_commit_callbacks, monkeypatch):
    queued = []
    monkeypatch.setattr(tasks.recalculate_rule, "defer", lambda **kw: queued.append(kw))
    join(regular, ada)
    with django_capture_on_commit_callbacks(execute=True):
        rule = make_rule([regular], kinds=[ce])
    assert {"rule_id": rule.pk} in queued
    assert statuses(ada) == []  # the job has not run
    tasks.recalculate_rule(rule_id=rule.pk)
    assert statuses(ada) == [(D(2026, 1, 1), D(2026, 12, 31), DUE)]


def test_a_merge_keeps_the_survivors_statuses(here, regular, ada, ce):
    rule = make_rule([regular], kinds=[ce], hours=Decimal(3))
    twin = Person.objects.create(given_name="Ada", family_name="Quill")
    join(regular, ada)
    join(regular, twin)
    course(twin, ce, D(2026, 2, 1))
    merge_people(ada, twin, by=staff(make_user("boss", "executive")))
    assert statuses(ada, rule) == [(D(2026, 1, 1), D(2026, 12, 31), MET)]


# --- the work queue, permissions, the catalogue and the gauge ---


def test_overdue_requirements_are_in_the_work_queue_without_names(here, regular, ada, ce, clock):
    rule = make_rule([regular], kinds=[ce])
    join(regular, ada)
    assert [r for r in attention.queue(SYNC_SUBJECT)[0] if r.kind == "overdue_requirements"] == []
    clock.day = D(2027, 1, 2)
    engine.recalculate_all()
    rows = [r for r in attention.queue(SYNC_SUBJECT)[0] if r.kind == "overdue_requirements"]
    assert len(rows) == 1 and "Quill" not in rows[0].item.title and str(ada.pk) in rows[0].item.title
    assert rule.label in rows[0].item.title
    assert "overdue_requirements" in {r.kind for r in attention.queue(staff(make_user("clerk", "membership")))[0]}
    assert "overdue_requirements" not in {r.kind for r in attention.queue(staff(make_user("reader", "read_only")))[0]}


def test_the_catalogue_and_permissions_pass_their_checks():
    from open_ams.permissions.checks import problems as permission_problems

    assert problems(reporting.catalogue) == []
    assert permission_problems(permissions.service) == []


SOURCES = ("requirement_rules", "requirement_statuses", "requirement_exemptions")


def every_path():
    return [(key, path) for key in SOURCES for path in reporting.catalogue.paths(key, depth=1)]


@pytest.mark.parametrize(("source", "path"), every_path())
def test_every_requirements_field_filters_groups_sums_and_exports(source, path, here, regular, ada, ce):
    rule = make_rule([regular], kinds=[ce])
    join(regular, ada)
    RequirementExemption.objects.create(person=ada, rule=rule, reason="Medical leave", starts_on=D(2026, 1, 1))
    check_field(reporting.catalogue, source, path)


def test_the_relations_from_people(here, regular, ada, ce):
    rule = make_rule([regular], kinds=[ce])
    join(regular, ada)
    RequirementExemption.objects.create(person=ada, rule=rule, reason="Medical leave", starts_on=D(2026, 1, 1))
    check_field(reporting.catalogue, "people", "requirement_statuses.state")
    check_field(reporting.catalogue, "people", "requirement_exemptions.reason")


@pytest.mark.parametrize(
    ("role", "change", "exempt"),
    [("executive", True, True), ("membership", True, True), ("education", True, True), ("read_only", False, False)],
)
def test_starter_roles(role, change, exempt):
    subject = staff(make_user(role, role))
    assert permissions.can(subject, "requirements.view_requirementstatus")
    assert permissions.can(subject, "requirements.change_requirementrule") is change
    assert permissions.can(subject, "requirements.add_requirementexemption") is exempt
    assert not permissions.can(subject, "requirements.change_requirementstatus")


def test_a_member_sees_their_own_statuses_but_not_exemption_reasons(here, regular, ada, ce):
    rule = make_rule([regular], kinds=[ce])
    join(regular, ada)
    other = Person.objects.create(family_name="Oakes")
    join(regular, other)
    ada.account = make_user("ada")
    ada.save()
    subject = member(ada.account)
    rows = permissions.scoped(subject, "requirement_statuses", RequirementStatus.objects.all())
    assert [row.person_id for row in rows] == [ada.pk]
    assert permissions.can_see(subject, "requirement_statuses", "deadline")
    assert not permissions.can_edit(subject, "requirement_statuses", "state")
    assert not permissions.can_see(subject, "requirement_exemptions", "reason")
    assert rule.pk


def test_the_gauge_counts_statuses_by_rule_and_state(client, here, regular, ada, ce):
    make_rule([regular], kinds=[ce])
    join(regular, ada)
    # Not the ``settings`` fixture: its teardown would restore a copy taken while ``here`` was in force.
    with override_settings(METRICS_TOKEN="t"):
        text = client.get("/metrics", HTTP_AUTHORIZATION="Bearer t").content.decode()
    assert 'open_ams_requirement_statuses{rule="ce_hours",state="due"} 1.0' in text


# --- staff screens and the portal ---


def test_the_member_page_shows_requirements_and_exemptions(client, here, regular, ada, ce):
    rule = make_rule([regular], kinds=[ce])
    join(regular, ada)
    course(ada, ce, D(2026, 3, 1), hours="5")
    RequirementExemption.objects.create(person=ada, rule=rule, reason="Medical leave", starts_on=D(2026, 1, 1))
    login(client, "membership")
    page = client.get(reverse("open_ams_people:member", args=[ada.pk]))
    assert page.status_code == 200
    assert "Continuing education" in page.text and "5 of 12 hours" in page.text
    assert "Medical leave" in page.text and "Add an exemption" in page.text


def test_staff_grant_change_and_remove_an_exemption(client, here, regular, ada, ce):
    rule = make_rule([regular], kinds=[ce])
    join(regular, ada)
    user = login(client, "membership")
    url = reverse("open_ams_requirements:exemption_add", args=[ada.pk])
    assert client.get(url).status_code == 200
    data = {"rule": rule.pk, "reason": "Medical leave", "starts_on": "2026-01-01", "ends_on": "2026-12-31"}
    refused = client.post(url, data | {"ends_on": "2025-12-31"})
    assert refused.status_code == 200 and not RequirementExemption.objects.exists()
    assert client.post(url, data).status_code == 302
    made = RequirementExemption.objects.get()
    assert made.granted_by == user and current(ada, rule).state == EXEMPT
    edit = reverse("open_ams_requirements:exemption", args=[made.pk])
    assert client.get(edit).status_code == 200
    assert client.post(edit, data | {"reason": "Parental leave"}).status_code == 302
    made.refresh_from_db()
    assert made.reason == "Parental leave"
    assert client.post(edit, {"delete": "1"}).status_code == 302
    assert not RequirementExemption.objects.exists() and current(ada, rule).state == DUE


def test_read_only_staff_cannot_grant_an_exemption(client, here, regular, ada, ce):
    rule = make_rule([regular], kinds=[ce])
    join(regular, ada)
    login(client, "read_only")
    url = reverse("open_ams_requirements:exemption_add", args=[ada.pk])
    client.post(url, {"rule": rule.pk, "reason": "Medical leave", "starts_on": "2026-01-01"})
    assert not RequirementExemption.objects.exists()


def test_staff_add_a_rule_and_its_type_settings_are_checked(client, regular, ce):
    login(client, "membership")
    url = reverse("requirement_rules:add")
    assert client.get(url).status_code == 200
    data = {
        "label": "Ethics course", "code": "ethics", "description": "", "order": "0", "active": "on",
        "rule_type": "course", "hours": "", "region": "", "valid_months": "", "credential_type": "",
        "cycle_kind": "fixed", "cycle_months": "36", "cycle_starts_on": "2026-01-01", "new_member_days": "",
        "window_counts_for_next_cycle": "on", "membership_types": [regular.pk],
    }  # fmt: skip
    assert client.post(url, data).status_code == 200 and not RequirementRule.objects.exists()
    assert client.post(url, data | {"evidence_kinds": [ce.pk]}).status_code == 302
    made = RequirementRule.objects.get()
    assert list(made.evidence_kinds.all()) == [ce] and list(made.membership_types.all()) == [regular]


def test_a_member_sees_their_requirements_in_the_portal(client, here, regular, ada, ce):
    make_rule([regular], kinds=[ce], description="Twelve hours a year.")
    join(regular, ada)
    course(ada, ce, D(2026, 3, 1), hours="5")
    ada.account = make_user("ada")
    ada.save()
    client.force_login(ada.account)
    page = client.get(reverse("requirements_portal:requirement_list"))
    assert page.status_code == 200
    assert "Continuing education" in page.text and "5 of 12 hours" in page.text and "Twelve hours a year." in page.text
    home = client.get(reverse("portal:home"))
    assert reverse("requirements_portal:requirement_list") in home.text


def test_the_portal_page_without_a_member_record(client):
    client.force_login(make_user("nobody"))
    page = client.get(reverse("requirements_portal:requirement_list"))
    assert page.status_code == 200 and "Continuing education" not in page.text
