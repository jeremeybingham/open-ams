# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo credentials (D-0137, D-0165): a real estate license for about two members in three (issued by an invented
licensing board, most active, some expired, a few suspended or inactive, about half checked against the board's
register), and invented designations and certifications for about one member in six. Membership types are left
as the memberships step made them (no ``holds_credential`` check), so renewals in the demo are not refused.
Evidence of courses comes from a second step (``build_evidence``).

Reads ``members`` from the people step.
"""

import datetime
from decimal import Decimal

from django.utils import timezone

from open_ams.demo import Demo, register
from open_ams.people.models import Organization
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
