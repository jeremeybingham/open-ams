# SPDX-License-Identifier: AGPL-3.0-or-later
"""What follows from a requirement status (D-0041, D-0168): reminders, sanction batches and the reinstatement
suggestion. ``run`` is called by the nightly job straight after every status has been worked out again.

- **Reminders:** a rule's ``reminders_before`` are days before the deadline of a due cycle, its ``reminders_after``
  days after the deadline of an overdue one. Each night a person gets at most one reminder per cycle: the latest
  reminder day that has come and still fits the state (a "before" day only up to the deadline, an "after" day only
  while overdue). It is sent once (a ``Reminder`` row per person, rule, deadline and offset), so a missed night is
  caught up with the reminder that matters then, not with every one missed, and a new member who joins 20 days
  before a deadline gets the 30-day reminder at once. Credentials work the same way from their type's schedule and
  expiry date (D-0042): only active credentials of people with a current membership with this association, and none
  while the person holds another valid credential of the same type that runs longer (a renewal entered as a new
  record).
- **Sanctions:** a rule's ``suspend_after_days`` and ``terminate_after_days`` count from the deadline of an overdue
  cycle. On or after that day a membership batch is prepared (``memberships.batches.prepare_batch``, source "job")
  with the person's memberships of the rule's types with this association that may make the move, effective on the
  sanction day, one batch per rule, action and day. Only the latest action whose day has come is prepared (a cycle
  found overdue past its termination day is not suspended first). Each person, rule, cycle and action is prepared
  once (``Sanction``). Nothing moves until staff confirm the batch (D-0158).
- **Release:** a person in a batch that is still waiting for review whose cycle is no longer overdue (met or exempt
  since) is taken out of it (``included`` off), at once when the change that cleared it is saved and again nightly.
- **Reinstatement:** a membership suspended by a confirmed sanction batch, still suspended, whose person has no
  overdue requirement left, is listed in "Needs attention" (``attention.py``) for staff to move back to active.

Log lines carry ids and counts only (D-0099).
"""

import datetime
import logging
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass

from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils.translation import gettext as _

from open_ams.memberships import batches, lifecycle
from open_ams.memberships.models import Membership, MembershipBatch, MembershipBatchItem, MoveSource, Status
from open_ams.people.federation import this_association
from open_ams.people.models import Organization
from open_ams.requirements.engine import SUBJECT
from open_ams.requirements.models import (
    Credential,
    CredentialStatus,
    Reminder,
    RequirementRule,
    RequirementState,
    RequirementStatus,
    Sanction,
    SanctionAction,
)

log = logging.getLogger(__name__)
REASON = "requirement_not_met"
RULE_KIND = "requirements.reminder"
CREDENTIAL_KIND = "requirements.credential_reminder"
_TO_STATUS = {SanctionAction.SUSPEND: Status.SUSPENDED, SanctionAction.TERMINATE: Status.TERMINATED}


def reminder_offset(due_on: datetime.date, on: datetime.date, before: list[int], after: list[int]) -> int | None:
    """The reminder that is due on ``on`` for a deadline or expiry of ``due_on``: the offset in days (negative before
    it) of the latest reminder day that has come, or ``None``. Before days count up to the deadline, after days from
    the day after it."""
    if on <= due_on:
        passed = [-d for d in before if due_on - datetime.timedelta(days=d) <= on]
    else:
        passed = [d for d in after if due_on + datetime.timedelta(days=d) <= on]
    return max(passed, default=None)


def _send(kind: str, person, data: dict, **record) -> Reminder:
    from open_ams.notifications import NoAddress, send

    with transaction.atomic():
        try:
            message = send(kind, to=person, data=data)
        except NoAddress:
            message = None
        return Reminder.objects.create(person=person, message=message, **record)


def _remind(kind: str, person, data: dict, notify: bool, counts: dict[str, int], **record) -> None:
    # The demo passes notify=False: the reminder is recorded, nothing is sent.
    reminder = _send(kind, person, data, **record) if notify else Reminder.objects.create(person=person, **record)
    counts["sent" if reminder.message_id else "not_sent"] += 1


def _rule_reminders(rule: RequirementRule, on: datetime.date, notify: bool) -> dict[str, int]:
    counts = {"sent": 0, "not_sent": 0}
    rows = RequirementStatus.objects.filter(
        rule=rule, state__in=(RequirementState.DUE, RequirementState.OVERDUE)
    ).select_related("person")
    sent = set(Reminder.objects.filter(rule=rule).values_list("person_id", "due_on", "offset"))
    for row in rows.order_by("pk").iterator(chunk_size=500):
        offset = reminder_offset(row.deadline, on, rule.reminders_before, rule.reminders_after)
        if offset is None or (row.person_id, row.deadline, offset) in sent:
            continue
        data = {
            "requirement": rule.label,
            "deadline": row.deadline,
            "days": abs(offset),
            "overdue": row.state == RequirementState.OVERDUE,
        }
        _remind(RULE_KIND, row.person, data, notify, counts, rule=rule, due_on=row.deadline, offset=offset)
    return counts


def _credential_reminders(on: datetime.date, association: Organization | None, notify: bool) -> dict[str, int]:
    counts = {"sent": 0, "not_sent": 0}
    if association is None:
        return counts
    current = Membership.objects.filter(person=OuterRef("person"), association=association, status__in=SUBJECT)
    candidates = (
        Credential.objects.filter(status=CredentialStatus.ACTIVE, expires_on__isnull=False)
        .filter(Exists(current))
        .select_related("type", "person")
    )
    sent = set(Reminder.objects.filter(credential__isnull=False).values_list("credential_id", "due_on", "offset"))
    for credential in candidates.order_by("pk").iterator(chunk_size=500):
        kind = credential.type
        offset = reminder_offset(credential.expires_on, on, kind.reminders_before, kind.reminders_after)
        if offset is None or (credential.pk, credential.expires_on, offset) in sent:
            continue
        others = Credential.objects.filter(person=credential.person_id, type=kind).exclude(pk=credential.pk)
        if any(other.is_valid(on) and _runs_longer(other, credential) for other in others):
            continue  # renewed as a new record
        data = {
            "credential": kind.label,
            "expires_on": credential.expires_on,
            "days": abs(offset),
            "expired": offset > 0,
        }
        record = {"credential": credential, "due_on": credential.expires_on, "offset": offset}
        _remind(CREDENTIAL_KIND, credential.person, data, notify, counts, **record)
    return counts


def _runs_longer(other: Credential, credential: Credential) -> bool:
    return other.expires_on is None or other.expires_on > credential.expires_on


def _due_action(rule: RequirementRule, deadline: datetime.date, on: datetime.date):
    """The latest sanction whose day has come for a cycle with this deadline: ``(action, day)`` or ``None``."""
    steps = ((SanctionAction.TERMINATE, rule.terminate_after_days), (SanctionAction.SUSPEND, rule.suspend_after_days))
    for action, days in steps:
        if days:
            day = deadline + datetime.timedelta(days=days)
            if day <= on:
                return action, day
    return None


def _batch_title(rule: RequirementRule, action: str, day: datetime.date) -> str:
    if action == SanctionAction.SUSPEND:
        return _("Suspend: %(rule)s not met (from %(day)s)") % {"rule": rule.label, "day": day.isoformat()}
    return _("Terminate: %(rule)s not met (from %(day)s)") % {"rule": rule.label, "day": day.isoformat()}


def _sanctions(rule: RequirementRule, on: datetime.date, association: Organization | None) -> dict[str, int]:
    counts = {"prepared": 0, "batches": 0}
    if association is None or not (rule.suspend_after_days or rule.terminate_after_days):
        return counts
    done = set(Sanction.objects.filter(rule=rule).values_list("person_id", "cycle_start", "action"))
    groups: dict[tuple[str, datetime.date], list[RequirementStatus]] = defaultdict(list)
    for row in RequirementStatus.objects.filter(rule=rule, state=RequirementState.OVERDUE).order_by("pk"):
        due = _due_action(rule, row.deadline, on)
        if due is None or (row.person_id, row.cycle_start, due[0]) in done:
            continue
        groups[due].append(row)
    types = list(rule.membership_types.values_list("pk", flat=True))
    for (action, day), rows in sorted(groups.items(), key=lambda item: (item[0][1], item[0][0])):
        to_status = _TO_STATUS[action]
        people = [row.person_id for row in rows]
        memberships = [
            m
            for m in Membership.objects.filter(
                person__in=people, association=association, type__in=types, status__in=SUBJECT
            ).order_by("pk")
            if to_status in lifecycle.ALLOWED[m.status] and m.joined_on <= day
        ]
        with transaction.atomic():
            batch = None
            if memberships:
                batch = batches.prepare_batch(
                    title=_batch_title(rule, action, day)[:200],
                    to_status=to_status,
                    reason=REASON,
                    effective_on=day,
                    memberships=memberships,
                    note=_("Prepared by the requirement %(code)s.") % {"code": rule.code},
                    source=MoveSource.JOB,
                )
                counts["batches"] += 1
            Sanction.objects.bulk_create(
                Sanction(
                    person_id=row.person_id, rule=rule, cycle_start=row.cycle_start, deadline=row.deadline,
                    action=action, sanction_on=day, batch=batch,
                )
                for row in rows
            )  # fmt: skip
        counts["prepared"] += len(rows)
    return counts


def release(person_id: int | None = None) -> int:
    """Take out of batches still waiting for review the people whose sanctioned cycle is no longer overdue (for one
    person, or everyone). Returns how many batch items were taken out."""
    sanctions = Sanction.objects.filter(batch__state=MembershipBatch.State.PREPARED)
    if person_id is not None:
        sanctions = sanctions.filter(person=person_id)
    still_overdue = RequirementStatus.objects.filter(
        person=OuterRef("person"),
        rule=OuterRef("rule"),
        cycle_start=OuterRef("cycle_start"),
        state=RequirementState.OVERDUE,
    )
    cleared = sanctions.exclude(Exists(still_overdue)).values_list("batch_id", "person_id")
    taken = 0
    for batch_id, person in cleared:
        taken += MembershipBatchItem.objects.filter(batch=batch_id, membership__person=person, included=True).update(
            included=False
        )
    if taken:
        log.info("sanction batch items released", extra={"fields": {"items": taken}})
    return taken


@dataclass(frozen=True)
class Suggestion:
    """A membership a confirmed sanction suspended whose person now meets every requirement."""

    membership: Membership
    sanction: Sanction


def reinstatement_suggestions(memberships=None) -> Iterator[Suggestion]:
    """Memberships still suspended by a confirmed sanction batch whose person has no overdue requirement left, oldest
    sanction first. ``memberships`` limits them (the work queue passes the ones the staff member may see)."""
    memberships = Membership.objects.all() if memberships is None else memberships
    suspended = memberships.filter(status=Status.SUSPENDED)
    overdue = RequirementStatus.objects.filter(
        person=OuterRef("person"), state=RequirementState.OVERDUE, rule__active=True
    )
    sanctions = (
        Sanction.objects.filter(action=SanctionAction.SUSPEND, batch__state=MembershipBatch.State.CONFIRMED)
        .exclude(Exists(overdue))
        .select_related("rule")
        .order_by("sanction_on", "pk")
    )
    seen = set()
    for sanction in sanctions:
        items = MembershipBatchItem.objects.filter(
            batch=sanction.batch_id, membership__person=sanction.person_id, change__isnull=False
        ).values_list("membership_id", flat=True)
        for membership in suspended.filter(pk__in=items).order_by("pk"):
            if membership.pk not in seen:
                seen.add(membership.pk)
                yield Suggestion(membership, sanction)


def run(on: datetime.date, association: Organization | None = None, *, notify: bool = True) -> dict[str, int]:
    """The nightly part after the statuses: release, sanctions, then reminders. ``notify=False`` records reminders
    without sending them (the demo)."""
    association = association or this_association()
    counts: dict[str, int] = defaultdict(int)
    counts["released"] = release()
    for rule in RequirementRule.objects.filter(active=True).order_by("pk"):
        for key, n in _sanctions(rule, on, association).items():
            counts[key] += n
        for key, n in _rule_reminders(rule, on, notify).items():
            counts[f"reminders_{key}"] += n
    for key, n in _credential_reminders(on, association, notify).items():
        counts[f"credential_reminders_{key}"] += n
    log.info("requirement consequences run", extra={"fields": dict(counts)})
    return dict(counts)
