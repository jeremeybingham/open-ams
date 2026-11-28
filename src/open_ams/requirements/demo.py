# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo credentials (D-0137, D-0165): a real estate license for about two members in three (issued by an invented
licensing board, most active, some expired, a few suspended or inactive, about half checked against the board's
register), and invented designations and certifications for about one member in six. Membership types are left
as the memberships step made them (no ``holds_credential`` check), so renewals in the demo are not refused.
Evidence of courses comes from a second step (``build_evidence``), and requirement rules, a few exemptions and the
statuses they give from a third (``build_rules``, D-0167); a fourth adds a rule with sanctions and runs the
reminders and sanction batches once (``build_consequences``, D-0168).

Reads ``members`` from the people step.
"""

import datetime
from decimal import Decimal

from django.utils import timezone

from open_ams.demo import Demo, register
from open_ams.memberships.models import MembershipType
from open_ams.people.models import Organization
from open_ams.requirements import consequences, engine
from open_ams.requirements.models import (
    Credential,
    CredentialKind,
    CredentialSource,
    CredentialStatus,
    CredentialType,
    Evidence,
    EvidenceKind,
    EvidenceSource,
    EvidenceStatus,
    Reminder,
    RequirementExemption,
    RequirementRule,
)

_TYPES = (
    ("re_license", "Real estate license", CredentialKind.LICENSE),
    ("apa", "Accredited Property Advisor (APA)", CredentialKind.DESIGNATION),
    ("chs", "Certified Home Specialist (CHS)", CredentialKind.DESIGNATION),
    ("green_cert", "Green Building Certification", CredentialKind.CERTIFICATION),
)
_DESIGNATIONS = ("apa", "chs", "green_cert")


@register("requirements", fills=["requirements.Credential"])
def build(demo: Demo) -> None:
    members = demo.made["members"]
    types = {}
    for order, (code, label, kind) in enumerate(_TYPES, start=10):
        types[code], _created = CredentialType.objects.get_or_create(
            code=code, defaults={"label": label, "kind": kind, "order": order}
        )
    board = Organization.objects.create(name="Example State Real Estate Commission", kind=Organization.Kind.OTHER)
    now = timezone.now()
    rows: list[Credential] = []
    for n, person in enumerate(members):
        if demo.chance(0.67):
            issued = demo.date_between(demo.years_ago(25), demo.years_ago(0.2))
            expires = _license_end(issued, demo.today)
            status = CredentialStatus.ACTIVE
            if demo.chance(0.03):
                status = demo.rng.choice((CredentialStatus.SUSPENDED, CredentialStatus.INACTIVE))
            elif demo.chance(0.05):
                expires = demo.date_between(demo.years_ago(1), demo.today - datetime.timedelta(days=1))
            checked = demo.chance(0.5)
            rows.append(
                Credential(
                    person=person, type=types["re_license"], issuer=board, number=f"SL{3000000 + n}",
                    region="EX", issued_on=issued, expires_on=max(expires, issued), status=status,
                    source=CredentialSource.IMPORT if demo.chance(0.6) else CredentialSource.STAFF,
                    checked_at=now - datetime.timedelta(days=demo.rng.randint(1, 400)) if checked else None,
                    checked_against="Commission licensee register" if checked else "",
                )
            )  # fmt: skip
        if demo.chance(0.17):
            code = demo.rng.choice(_DESIGNATIONS)
            rows.append(
                Credential(
                    person=person, type=types[code], issuer_name="Example Institute of Property Advisors",
                    issued_on=demo.date_between(demo.years_ago(15), demo.today),
                    status=CredentialStatus.ACTIVE, source=CredentialSource.STAFF,
                )
            )  # fmt: skip
    Credential.objects.bulk_create(rows, batch_size=2000)
    demo.count("credentials", len(rows))


def _license_end(issued: datetime.date, today: datetime.date) -> datetime.date:
    """Two-year licenses renewed on the issue anniversary: the last day of the current period."""
    years = 2 * ((today.year - issued.year) // 2 + 1)
    try:
        start = issued.replace(year=issued.year + years - 2)
    except ValueError:  # 29 February
        start = issued.replace(year=issued.year + years - 2, day=28)
    if start > today:
        years -= 2
    try:
        end = issued.replace(year=issued.year + years)
    except ValueError:
        end = issued.replace(year=issued.year + years, day=28)
    return end - datetime.timedelta(days=1)


_COURSES = (
    ("Contract Law Update", "Example Real Estate School", "continuing_education", "3"),
    ("Fair Housing Essentials", "Example Real Estate School", "continuing_education", "4"),
    ("Pricing Strategies", "Example Institute of Property Advisors", "course", "6"),
    ("Property Photography", "Example Community College", "other", "2"),
    ("Agency Relationships", "Example Real Estate School", "continuing_education", "3"),
    ("Risk Management", "Example Institute of Property Advisors", "course", "7.5"),
)


@register("evidence", fills=["requirements.Evidence"])
def build_evidence(demo: Demo) -> None:
    """About half the members have one to four approved courses from the last three years (most imported from a
    school's file, some entered by staff), and about one in fifty has a submission waiting for approval (with no file:
    the demo writes no files)."""
    kinds = {kind.code: kind for kind in EvidenceKind.objects.all()}
    rows: list[Evidence] = []
    for person in demo.made["members"]:
        if demo.chance(0.5):
            for _n in range(demo.rng.randint(1, 4)):
                title, provider, kind, hours = demo.rng.choice(_COURSES)
                rows.append(
                    Evidence(
                        person=person, kind=kinds[kind], title=title, provider=provider, hours=Decimal(hours),
                        completed_on=demo.date_between(demo.years_ago(3), demo.today),
                        source=EvidenceSource.IMPORT if demo.chance(0.7) else EvidenceSource.STAFF,
                        status=EvidenceStatus.APPROVED,
                    )
                )  # fmt: skip
        if demo.chance(0.02):
            title, provider, kind, hours = demo.rng.choice(_COURSES)
            rows.append(
                Evidence(
                    person=person, kind=kinds[kind], title=title, provider=provider, hours=Decimal(hours),
                    completed_on=demo.date_between(demo.years_ago(0.2), demo.today),
                    source=EvidenceSource.MEMBER, status=EvidenceStatus.PENDING,
                )
            )  # fmt: skip
    Evidence.objects.bulk_create(rows, batch_size=2000)
    demo.count("evidence", len(rows))


@register(
    "requirement_rules",
    fills=["requirements.RequirementRule", "requirements.RequirementExemption", "requirements.RequirementStatus"],
)
def build_rules(demo: Demo) -> None:
    """Three rules for members: 12 hours of continuing education a year (calendar years, new members get 90 days),
    a fair housing course every three years, and a valid real estate license; life members are exempt from the
    hours. One member in a hundred (at least one) has an exemption from the hours (for illness), then every
    status is worked out for the demo association."""
    kinds = {kind.code: kind for kind in EvidenceKind.objects.all()}
    types = {t.code: t for t in MembershipType.objects.filter(code__in=("member", "life"))}
    start = datetime.date(demo.today.year, 1, 1)
    hours = RequirementRule.objects.create(
        code="ce_hours", label="Continuing education", rule_type="credit_hours", hours=Decimal(12), order=10,
        description="Twelve hours of continuing education each calendar year.",
        cycle_starts_on=start, cycle_months=12, new_member_days=90,
    )  # fmt: skip
    hours.evidence_kinds.set([kinds["continuing_education"], kinds["course"]])
    fair = RequirementRule.objects.create(
        code="fair_housing", label="Fair housing course", rule_type="course", order=20,
        description="A fair housing course every three years.",
        cycle_starts_on=datetime.date(start.year - 1, 1, 1), cycle_months=36,
    )  # fmt: skip
    fair.evidence_kinds.set([kinds["continuing_education"]])
    license_rule = RequirementRule.objects.create(
        code="license", label="Real estate license", rule_type="credential", order=30,
        credential_type=CredentialType.objects.get(code="re_license"), cycle_starts_on=start, cycle_months=12,
    )  # fmt: skip
    for rule in (hours, fair, license_rule):
        rule.membership_types.set([types["member"]])
    hours.exempt_types.set([types["life"]])
    members = demo.made["members"]
    exemptions = [
        RequirementExemption(
            person=person,
            rule=hours,
            reason="Medical leave",
            starts_on=start,
            ends_on=start + datetime.timedelta(days=364),
            granted_by=demo.staff.user,
        )
        for person in demo.rng.sample(members, max(1, len(members) // 100))
    ]
    RequirementExemption.objects.bulk_create(exemptions)
    engine.recalculate_all(demo.today, association=demo.made["association"])
    demo.count("requirement rules", 3)
    demo.count("requirement exemptions", len(exemptions))


@register("requirement_consequences", fills=["requirements.Reminder", "requirements.Sanction"])
def build_consequences(demo: Demo) -> None:
    """A fourth rule with sanctions (D-0168): a new member orientation within 90 days of joining, suspension 30
    days after that. Every member who joined in the last five years took it, except two (or as many as there are)
    who joined long enough ago to be past their suspension day. Then the nightly consequences run once for the
    demo day without sending anything: reminders are recorded and suspension batches wait for staff."""
    kind = EvidenceKind.objects.create(code="orientation", label="New member orientation", order=5)
    start = demo.years_ago(5)
    rule = RequirementRule.objects.create(
        code="orientation", label="New member orientation", rule_type="course", order=40,
        description="An orientation course within 90 days of joining.",
        cycle_starts_on=start, cycle_months=120, new_member_days=90, suspend_after_days=30,
    )  # fmt: skip
    rule.evidence_kinds.set([kind])
    rule.membership_types.set(MembershipType.objects.filter(code="member"))
    late = demo.today - datetime.timedelta(days=121)
    joined = sorted(
        {
            (m.person_id, m.joined_on)
            for m in demo.made["memberships"]
            if m.type.code == "member" and m.person_id and start <= m.joined_on <= demo.today
        }
    )
    overdue = [person_id for person_id, day in joined if day <= late]
    laggards = set(demo.rng.sample(overdue, min(2, len(overdue))))
    rows = [
        Evidence(
            person_id=person_id, kind=kind, title="New Member Orientation", provider="Riverbend Area Association",
            hours=Decimal(2),
            completed_on=demo.date_between(day, min(day + datetime.timedelta(days=60), demo.today)),
            source=EvidenceSource.STAFF, status=EvidenceStatus.APPROVED,
        )
        for person_id, day in joined
        if person_id not in laggards
    ]  # fmt: skip
    Evidence.objects.bulk_create(rows)
    association = demo.made["association"]
    engine.recalculate_rule(rule, demo.today, association)
    counts = consequences.run(demo.today, association, notify=False)
    demo.count("orientation courses", len(rows))
    demo.count("requirement reminders", Reminder.objects.count())
    demo.count("suspension batches", counts["batches"])
