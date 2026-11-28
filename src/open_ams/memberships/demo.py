# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo memberships (D-0137): six types (calendar and anniversary terms, a firm type, a type with an age check and
one that needs another type, a retired one), a membership with this association for every member with up to three
years of terms, some lapsed, ended, provisional or in their grace period, memberships with the state association
recorded for reference, and firm memberships.

Reads ``association``, ``members`` and ``workplaces`` from the people step; leaves ``memberships`` in ``demo.made``.
"""

import datetime

from open_ams.demo import Demo, register
from open_ams.memberships.models import (
    EligibilityRule,
    HolderKind,
    Membership,
    MembershipTerm,
    MembershipType,
    Status,
    TermRule,
)
from open_ams.memberships.terms import ONE_DAY, term_end
from open_ams.people.models import Organization

_BATCH = 2000
ALL_BENEFITS = ["portal", "directory", "member_prices", "voting"]
ENDED = (Status.RESIGNED, Status.TERMINATED, Status.DECEASED)


def _types() -> dict[str, MembershipType]:
    def make(code: str, label: str, **fields) -> MembershipType:
        return MembershipType.objects.create(code=code, label=label, order=len(made), **fields)

    made: dict[str, MembershipType] = {}
    made["member"] = make(
        "member",
        "Member",
        grace_days=60,
        benefits=ALL_BENEFITS,
        description="Practising professionals. Renews every January.",
    )
    made["associate"] = make(
        "associate", "Associate", term_rule=TermRule.ANNIVERSARY, grace_days=30, benefits=["portal", "member_prices"]
    )
    made["student"] = make(
        "student", "Student", term_rule=TermRule.ANNIVERSARY, grace_days=30, benefits=["portal", "member_prices"]
    )
    made["life"] = make("life", "Life member", grace_days=0, term_months=120, benefits=ALL_BENEFITS)
    made["firm"] = make(
        "firm",
        "Affiliate firm",
        holder_kind=HolderKind.ORGANIZATION,
        term_rule=TermRule.ANNIVERSARY,
        benefits=["directory", "member_prices"],
    )
    made["state"] = make(
        "state",
        "State association member",
        grace_days=0,
        description="Membership with the state association, recorded for reference.",
    )
    made["honorary"] = make("honorary", "Honorary (retired type)", active=False, benefits=["portal"])
    EligibilityRule.objects.create(membership_type=made["student"], check_key="maximum_age", number=30)
    EligibilityRule.objects.create(membership_type=made["life"], check_key="holds_type", other_type=made["member"])
    return made  # fmt: skip


class _Builder:
    def __init__(self, demo: Demo) -> None:
        self.demo = demo
        self.memberships: list[Membership] = []
        self.terms: list[tuple[int, list[tuple[datetime.date, datetime.date, str]]]] = []

    def add(
        self, mtype: MembershipType, association: Organization, joined: datetime.date, *, plain: bool = False, **holder
    ) -> Membership:
        """A membership with terms from its join date (only the last three years' are kept) to today, then a few
        made to lapse, end, be provisional or sit in their grace period."""
        demo, today = self.demo, self.demo.today
        status, ended = Status.ACTIVE, None
        dates, start = [], joined
        while start <= today:
            end = term_end(mtype, start)
            dates.append(
                (start, end, MembershipTerm.Granted.JOIN if start == joined else MembershipTerm.Granted.RENEWAL)
            )
            start = end + ONE_DAY
        roll = 1.0 if plain else demo.rng.random()
        if roll < 0.08 and len(dates) > 1:  # lapsed: stopped renewing a term or two ago, grace long over
            dates.pop()
            status, ended = Status.LAPSED, dates[-1][1] + datetime.timedelta(days=mtype.grace_days + 1)
            if ended > today:
                status, ended = Status.ACTIVE, None  # still in grace: renewal due
        elif roll < 0.11 and len(dates) > 1:
            status = demo.rng.choice(ENDED)
            ended = demo.date_between(dates[-2][0], min(dates[-2][1], today))
            dates = [d for d in dates if d[0] <= ended]
        elif roll < 0.13 and (today - joined).days < 365:
            status = Status.PROVISIONAL
        elif roll < 0.18 and len(dates) > 1 and mtype.grace_days:  # renewal due: the last term not yet renewed
            last_start, last_end, _how = dates[-1]
            dates[-1] = (
                last_start,
                min(last_end, today - datetime.timedelta(days=demo.rng.randint(1, mtype.grace_days))),
                _how,
            )
            if dates[-1][1] < last_start:
                dates.pop()
        cutoff = today.replace(year=today.year - 3)
        kept = [d for d in dates if d[1] >= cutoff] or dates[-1:]
        membership = Membership(type=mtype, association=association, status=status, joined_on=joined,
                                ended_on=ended, **holder)  # fmt: skip
        self.memberships.append(membership)
        self.terms.append((len(self.memberships) - 1, kept))
        return membership

    def save(self) -> list[Membership]:
        saved = Membership.objects.bulk_create(self.memberships, batch_size=_BATCH)
        rows = [
            MembershipTerm(membership=saved[i], start_date=start, end_date=end, granted=how)
            for i, dates in self.terms
            for start, end, how in dates
        ]
        MembershipTerm.objects.bulk_create(rows, batch_size=_BATCH)
        self.demo.count("membership terms", len(rows))
        return saved


@register(
    "memberships",
    fills=["memberships.MembershipType", "memberships.EligibilityRule", "memberships.Membership",
           "memberships.MembershipTerm"],
)  # fmt: skip
def build(demo: Demo) -> None:
    types = _types()
    demo.count("membership types", len(types))
    association, members = demo.made["association"], demo.made["members"]
    state = association.parent or association
    builder = _Builder(demo)
    for n, person in enumerate(members):
        joined = demo.date_between(demo.years_ago(20), demo.today)
        roll = demo.rng.random()
        code = "member" if n == 0 or roll < 0.8 else "associate" if roll < 0.95 else "student"
        if code == "member" and roll < 0.02 and joined < demo.years_ago(10):
            builder.add(types["life"], association, demo.date_between(demo.years_ago(5), demo.today), person=person)
        builder.add(types[code], association, joined, plain=n == 0, person=person)  # n == 0: the portal's member
        if demo.chance(0.3):
            builder.add(types["state"], state, joined, person=person)
        elif demo.chance(0.01):
            builder.add(types["honorary"], association, joined, person=person)
    for firm in [w for w in demo.made["workplaces"] if w.parent_id is None and w.kind == Organization.Kind.COMPANY]:
        if demo.chance(0.25):
            builder.add(types["firm"], association, demo.date_between(demo.years_ago(8), demo.today), organization=firm)
    memberships = builder.save()
    demo.count("memberships", len(memberships))
    demo.made["memberships"] = memberships
