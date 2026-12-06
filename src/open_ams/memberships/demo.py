# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo memberships (D-0137): six types (calendar and anniversary terms, a firm type, a type with an age check and
one that needs another type, a retired one), a membership with this association for every member with up to three
years of terms, some lapsed, ended, provisional or in their grace period, memberships with the state association
recorded for reference, and firm memberships. Every membership that ended or lapsed has the status change that ended it;
a few have a resignation scheduled ahead, and one batch of suspensions waits for review (D-0036, D-0041). Associate
and student types take online applications (D-0038), the associate type with two questions and two checklist steps;
a few applications wait for a decision, a few are provisional with steps open and one was rejected.

Reads ``association``, ``members`` and ``workplaces`` from the people step; leaves ``memberships`` in ``demo.made``.
"""

import datetime
import hashlib

from django.db.models import DateTimeField
from django.db.models.functions import Cast
from django.urls import reverse
from django.utils import timezone

from open_ams.accounts.models import Invitation
from open_ams.demo import Demo, register
from open_ams.memberships import batches, lifecycle
from open_ams.memberships.models import (
    Application,
    ApplicationDraft,
    ApplicationQuestion,
    ApplicationStep,
    ChecklistStep,
    EligibilityRule,
    HolderKind,
    Membership,
    MembershipTerm,
    MembershipType,
    MoveSource,
    Status,
    StatusChange,
    StatusReason,
    TermRule,
    TypeChecklistStep,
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
        # A term is recorded when it starts, not when the demo ran: the renewals tile counts by this date (#160).
        for at in range(0, len(rows), _BATCH):
            ids = [r.pk for r in rows[at : at + _BATCH]]
            MembershipTerm.objects.filter(pk__in=ids).update(created_at=Cast("start_date", DateTimeField()))
        self.demo.count("membership terms", len(rows))
        self.demo.count("status changes", self.changes(saved))
        return saved

    def changes(self, saved: list[Membership]) -> int:
        """The applied move that ended each lapsed or ended membership."""
        reasons = {r.code: r for r in StatusReason.objects.all()}
        why = {
            Status.LAPSED: "grace_ended",
            Status.RESIGNED: "member_request",
            Status.TERMINATED: "non_payment",
            Status.DECEASED: "deceased",
        }
        now = timezone.now()
        rows = [
            StatusChange(
                membership=m,
                from_status=Status.ACTIVE,
                to_status=m.status,
                reason=reasons[why[m.status]],
                effective_on=m.ended_on,
                state=StatusChange.State.APPLIED,
                source=MoveSource.JOB if m.status == Status.LAPSED else MoveSource.STAFF,
                applied_at=now,
            )
            for m in saved
            if m.status in why
        ]
        StatusChange.objects.bulk_create(rows, batch_size=_BATCH)
        return len(rows)


def _lifecycle(demo: Demo, memberships: list[Membership]) -> None:
    """A few resignations scheduled for next month and a batch of suspensions waiting for review."""
    active = [m for m in memberships if m.status == Status.ACTIVE and m.person_id and m.type.code != "state"]
    next_month = (demo.today.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)
    picked = demo.rng.sample(active, min(len(active), 3 + 15))
    for membership in picked[:3]:
        lifecycle.move(membership, Status.RESIGNED, reason="member_request", effective_on=next_month, today=demo.today)
    batch = batches.prepare_batch(
        title="Suspend: continuing education not complete",
        to_status=Status.SUSPENDED,
        reason="requirement_not_met",
        effective_on=next_month,
        memberships=picked[3:],
        note="Prepared by the requirement job for staff review.",
        source=MoveSource.JOB,
    )
    demo.count("membership batches", 1)
    demo.count("scheduled moves", 3)
    demo.count("batch items", batch.items.count())


def _application_setup(types: dict[str, MembershipType]) -> list[ChecklistStep]:
    associate, student = types["associate"], types["student"]
    for mtype in (associate, student):
        mtype.applications_open = True
        mtype.save(update_fields=["applications_open"])
    ApplicationQuestion.objects.create(
        membership_type=associate, key="brokerage", label="Which firm do you work with?", sort_order=0
    )
    ApplicationQuestion.objects.create(
        membership_type=associate,
        key="heard_from",
        label="How did you hear about us?",
        kind=ApplicationQuestion.Kind.CHOICE,
        choices=["A member", "An event", "Online"],
        required=False,
        sort_order=1,
    )
    ApplicationQuestion.objects.create(membership_type=student, key="school", label="Where do you study?", sort_order=0)
    steps = []
    for order, (code, label) in enumerate(
        (("orientation", "Orientation attended"), ("documents", "Documents received"))
    ):
        step, _made = ChecklistStep.objects.get_or_create(code=code, defaults={"label": label, "order": order})
        TypeChecklistStep.objects.create(membership_type=associate, step=step, sort_order=order)
        steps.append(step)
    return steps


def _applications(demo: Demo, types: dict[str, MembershipType], members: list, association: Organization) -> None:
    """Applications for the associate type from members who hold no associate membership: four waiting, three
    provisional (one step done), one rejected. Made directly, without messages; the portal's member is left out."""
    steps = _application_setup(types)
    associate = types["associate"]
    holders = set(Membership.objects.filter(type=associate).values_list("person_id", flat=True))
    applicants = [p for p in members[1:] if p.pk not in holders][:8]
    reasons = {r.code: r for r in StatusReason.objects.filter(code__in=["approved", "not_approved"])}
    now = timezone.now()
    for n, person in enumerate(applicants):
        status = Status.APPLIED if n < 4 else Status.PROVISIONAL if n < 7 else Status.REJECTED
        submitted = demo.date_between(demo.today - datetime.timedelta(days=40), demo.today)
        membership = Membership.objects.create(
            type=associate, person=person, association=association, status=status, joined_on=submitted
        )
        decided = status != Status.APPLIED
        application = Application.objects.create(
            membership=membership,
            person=person,
            type=associate,
            submitted_at=now - datetime.timedelta(days=(demo.today - submitted).days),
            answers={"brokerage": "Example Realty", "heard_from": "A member"},
            checks=[
                {
                    "key": "example",
                    "label": "Example check",
                    "passed": n % 3 != 0,
                    "reason": "" if n % 3 else "Not found",
                }
            ],
            checked_at=now,
            decided_at=now if decided else None,
            decision_note="Not eligible yet." if status == Status.REJECTED else "",
        )
        ApplicationStep.objects.bulk_create(
            ApplicationStep(
                application=application,
                step=step,
                order=i,
                done_at=now if status == Status.PROVISIONAL and i == 0 else None,
            )
            for i, step in enumerate(steps)
        )
        if decided:
            StatusChange.objects.create(
                membership=membership,
                from_status=Status.APPLIED,
                to_status=status,
                reason=reasons["approved" if status == Status.PROVISIONAL else "not_approved"],
                effective_on=demo.today,
                state=StatusChange.State.APPLIED,
                source=MoveSource.STAFF,
                applied_at=now,
            )
        if status == Status.PROVISIONAL:
            MembershipTerm.objects.create(
                membership=membership, start_date=submitted, end_date=term_end(associate, submitted),
                granted=MembershipTerm.Granted.JOIN,
            )  # fmt: skip
    demo.count("membership applications", len(applicants))


def _started_by_staff(demo: Demo, types: dict[str, MembershipType], members: list) -> None:
    """One application staff started for a person (#183): the draft staff filled in and the invitation that goes with
    it. The link itself is not kept (only its hash), so this one opens nothing."""
    started = Application.objects.values_list("person_id", flat=True)
    holders = Membership.objects.filter(type=types["associate"]).values_list("person_id", flat=True)
    person = next((p for p in members[1:] if p.pk not in set(started) | set(holders) and p.account_id is None), None)
    if person is None:
        return
    ApplicationDraft.objects.create(person=person, type=types["associate"], answers={"brokerage": "Example Realty"})
    Invitation.objects.create(
        person=person,
        token_hash=hashlib.sha256(f"demo-{person.pk}".encode()).hexdigest(),
        next_path=reverse("memberships_portal:apply", args=["associate"]),
        expires_at=timezone.now() + datetime.timedelta(days=14),
    )


@register(
    "memberships",
    fills=["memberships.MembershipType", "memberships.EligibilityRule", "memberships.Membership",
           "memberships.MembershipTerm", "memberships.StatusChange", "memberships.MembershipBatch",
           "memberships.MembershipBatchItem", "memberships.TypeChecklistStep",
           "memberships.ApplicationQuestion", "memberships.Application", "memberships.ApplicationStep",
           "memberships.ApplicationDraft", "accounts.Invitation"],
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
    _lifecycle(demo, memberships)
    _applications(demo, types, members, association)
    _started_by_staff(demo, types, members)
    demo.made["memberships"] = memberships
