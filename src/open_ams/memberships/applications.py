# SPDX-License-Identifier: AGPL-3.0-or-later
"""Online membership applications (D-0038, D-0164): submit, check, approve or reject, and tick checklist steps.

- ``submit`` makes the membership in ``applied`` (its starting status) with an ``Application`` holding the answers to
  the type's questions and one open ``ApplicationStep`` per checklist step of the type, runs the checks and sends
  the "received" message. A person may not apply for a type they already hold or have applied for here.
- ``run_checks`` runs the type's eligibility checks and every registered application check and stores the results
  on the application. It runs on submission and again on approval; a failed check informs staff and rejects nothing.
- ``approve`` (a staff member) sets the join date to the day of approval, moves the membership to provisional while
  steps are open, or to active when none are, through the lifecycle service, and grants the first term.
- ``tick`` marks a step done (or open again); when the last open step of a provisional membership is done, the
  membership moves to active.
- ``reject`` moves the membership to rejected with the staff member's note.

- ``start`` and ``submit_for`` (#183, D-0201) are for staff: ``start`` keeps the answers staff filled in as a draft and
  invites the person (with a login if they have none) to review and send it in the portal; ``submit_for`` makes the
  application on the person's behalf, recorded as submitted by the staff member. The same checks and checklist steps
  apply either way.

Payment with the application comes with billing (v0.3). Log lines carry ids and counts only (D-0099).
"""

import datetime
import logging
from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import QuerySet
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from open_ams.accounts import invitations
from open_ams.memberships import lifecycle, registry
from open_ams.memberships.models import (
    Application,
    ApplicationDraft,
    ApplicationQuestion,
    ApplicationStep,
    HolderKind,
    Membership,
    MembershipTerm,
    MembershipType,
    MoveSource,
    Status,
    association_today,
)
from open_ams.memberships.terms import grant_term
from open_ams.people.federation import this_association
from open_ams.people.models import Person
from open_ams.permissions import Subject, can, scoped

log = logging.getLogger(__name__)

# A person with a membership of the type in one of these states (with this association) cannot apply for it again.
OPEN_OR_HELD = (Status.APPLIED, Status.PROVISIONAL, Status.ACTIVE, Status.SUSPENDED)
APPROVED, NOT_APPROVED, CONDITIONS_MET = "approved", "not_approved", "conditions_met"


def open_types() -> QuerySet[MembershipType]:
    """The types a person may apply for online."""
    return MembershipType.objects.filter(
        active=True, applications_open=True, holder_kind__in=(HolderKind.PERSON, HolderKind.EITHER)
    )


def blocked(person: Person, membership_type: MembershipType, *, by_staff: bool = False) -> str | None:
    """Why ``person`` may not apply for ``membership_type`` now, or ``None``. Staff may enter an application for any
    active type the person can hold, also one that takes no online applications (a paper form)."""
    if by_staff:
        if not membership_type.active or not membership_type.holds(person):
            return str(_("This person cannot hold this membership type."))
    elif not open_types().filter(pk=membership_type.pk).exists():
        return str(_("This membership type does not take online applications."))
    held = person.memberships.filter(type=membership_type, status__in=OPEN_OR_HELD, association=this_association())
    if held.filter(status=Status.APPLIED).exists():
        return str(_("You have already applied for this membership."))
    if held.exists():
        return str(_("You already hold this membership."))
    return None


def clean_answers(membership_type: MembershipType, answers: dict[str, Any]) -> dict[str, Any]:
    """The answers to the type's questions, checked: text as text, yes/no as true or false, a choice from its list.
    Raises ``ValidationError`` naming each question that is missing or wrong; unknown keys are refused."""
    questions = {q.key: q for q in membership_type.application_questions.all()}
    errors: dict[str, str] = {}
    cleaned: dict[str, Any] = {}
    for key in set(answers) - set(questions):
        errors[key] = str(_("There is no question with this key."))
    for key, question in questions.items():
        value = answers.get(key)
        if value is None or value == "":
            if question.required:
                errors[key] = str(_("This question needs an answer."))
            continue
        kind = question.kind
        if kind == ApplicationQuestion.Kind.YES_NO and not isinstance(value, bool):
            errors[key] = str(_("Answer yes or no."))
        elif kind == ApplicationQuestion.Kind.CHOICE and value not in question.choices:
            errors[key] = str(_("Choose one of the listed answers."))
        elif kind in (ApplicationQuestion.Kind.TEXT, ApplicationQuestion.Kind.LONG_TEXT) and not isinstance(value, str):
            errors[key] = str(_("Enter text."))
        else:
            cleaned[key] = value
    if errors:
        raise ValidationError({"answers": [f"{key}: {text}" for key, text in sorted(errors.items())]})
    return cleaned


def submit(
    person: Person,
    membership_type: MembershipType,
    *,
    answers: dict[str, Any] | None = None,
    custom: dict[str, Any] | None = None,
    today: datetime.date | None = None,
    submitted_by=None,
    by_staff: bool = False,
) -> Application:
    """Make the application and its membership in ``applied``; raises ``ValidationError`` when the person may not
    apply or an answer is wrong. ``submitted_by`` is the staff member who entered it for the person."""
    today = today or association_today()
    if reason := blocked(person, membership_type, by_staff=by_staff or submitted_by is not None):
        raise ValidationError(reason)
    answers = clean_answers(membership_type, answers or {})
    with transaction.atomic():
        membership = Membership(
            type=membership_type, person=person, status=Status.APPLIED, joined_on=today, custom=custom or {}
        )
        membership.full_clean()
        membership.save()
        application = Application.objects.create(
            membership=membership,
            person=person,
            type=membership_type,
            submitted_at=timezone.now(),
            answers=answers,
            submitted_by=submitted_by,
        )
        ApplicationDraft.objects.filter(person=person, type=membership_type).delete()
        ApplicationStep.objects.bulk_create(
            ApplicationStep(application=application, step_id=link.step_id, order=link.sort_order or 0)
            for link in membership_type.checklist_steps.all()
        )
        run_checks(application, today=today)
        _tell(person, "memberships.application_received", membership_type)
    log.info(
        "membership application submitted",
        extra={"fields": {"application": application.pk, "failed_checks": len(application.failed_checks)}},
    )
    return application


def _staff_may(by: Subject, person: Person, *permissions: str) -> None:
    allowed = all(can(by, p) for p in ("memberships.add_application", *permissions))
    if not allowed or not scoped(by, "people", Person.objects.filter(pk=person.pk)).exists():
        raise PermissionDenied("memberships.add_application")


def start(
    person: Person,
    membership_type: MembershipType,
    *,
    by: Subject,
    base_url: str,
    answers: dict[str, Any] | None = None,
    custom: dict[str, Any] | None = None,
) -> ApplicationDraft:
    """Start an application for ``person``: keep what staff filled in as a draft and tell the person. A person with
    no login gets an invitation that lands in the application; one with a login gets a message with the link."""
    needs_login = person.account_id is None
    _staff_may(by, person, *((invitations.ADD,) if needs_login else ()))
    if reason := blocked(person, membership_type):
        raise ValidationError(reason)
    if needs_login:
        invitations.check_can_invite(person)
    else:
        invitations.address_of(person)  # raises when there is nowhere to send the message
    path = reverse("memberships_portal:apply", args=[membership_type.code])
    with transaction.atomic():
        draft, _created = ApplicationDraft.objects.update_or_create(
            person=person,
            type=membership_type,
            defaults={"answers": answers or {}, "custom": custom or {}, "started_by": by.user},
        )
        if needs_login:
            invitations.send_invitation(
                person, by_user=by.user, base_url=base_url, next_path=path, membership_type=membership_type.label
            )
        else:
            from open_ams.notifications import send

            data = {"membership_type": membership_type.label, "apply_url": base_url.rstrip("/") + path}
            send("memberships.application_started", to=person, data=data)
    log.info("membership application started", extra={"fields": {"person": person.pk, "type": membership_type.pk}})
    return draft


def submit_for(
    person: Person,
    membership_type: MembershipType,
    *,
    by: Subject,
    answers: dict[str, Any] | None = None,
    custom: dict[str, Any] | None = None,
) -> Application:
    """Submit an application on the person's behalf (for example from a paper form), recorded as submitted by the
    staff member. The same checks and steps apply as for an application the person sends."""
    _staff_may(by, person)
    user = by.user if by.user is not None and by.user.pk else None  # an API client has no staff user
    return submit(person, membership_type, answers=answers, custom=custom, submitted_by=user, by_staff=True)


def run_checks(application: Application, *, today: datetime.date | None = None) -> list[dict[str, Any]]:
    """Run the type's eligibility checks and the registered application checks; store and return the results."""
    today = today or association_today()
    results: list[dict[str, Any]] = []
    found = registry.checks()
    holder = application.person
    for rule in application.type.eligibility_checks.select_related("other_type"):
        check = found.get(rule.check_key)
        if check is None:
            reason: Any = _("The check %(check)s is no longer available.") % {"check": rule.check_key}
            results.append({"key": rule.check_key, "label": rule.check_key, "passed": False, "reason": str(reason)})
            continue
        reason = check.run(holder, rule, today)
        results.append(_result(check.key, check.label, reason))
    for check in registry.application_checks().values():
        results.append(_result(check.key, check.label, check.run(application)))
    application.checks = results
    application.checked_at = timezone.now()
    application.save(update_fields=["checks", "checked_at"])
    return results


def _result(key: str, label: Any, reason: Any) -> dict[str, Any]:
    return {"key": key, "label": str(label), "passed": reason is None, "reason": "" if reason is None else str(reason)}


def open_steps(application: Application) -> QuerySet[ApplicationStep]:
    return application.steps.filter(done_at__isnull=True)


def _locked(application: Application) -> tuple[Application, Membership]:
    locked = Application.objects.select_for_update().select_related("type", "person").get(pk=application.pk)
    return locked, Membership.objects.select_for_update().get(pk=locked.membership_id)


def approve(application: Application, *, by, note: str = "", today: datetime.date | None = None) -> Application:
    """Admit the applicant: provisional while checklist steps are open, active otherwise; grant the first term."""
    today = today or association_today()
    _needs_person(by)
    with transaction.atomic():
        application, membership = _locked(application)
        if membership.status != Status.APPLIED:
            raise ValidationError(_("Only an application waiting for a decision can be approved."))
        run_checks(application, today=today)
        membership.joined_on = today
        membership.save(update_fields=["joined_on", "updated_at"])
        to = Status.PROVISIONAL if open_steps(application).exists() else Status.ACTIVE
        lifecycle.move(membership, to, reason=APPROVED, note=note, by=by, source=MoveSource.STAFF, today=today)
        grant_term(membership, MembershipTerm.Granted.JOIN, check=False, on=today)
        _decided(application, by, note)
        _tell(application.person, "memberships.application_approved", application.type)
    log.info("membership application approved", extra={"fields": {"application": application.pk, "to": to}})
    return application


def reject(application: Application, *, by, note: str = "", today: datetime.date | None = None) -> Application:
    _needs_person(by)
    with transaction.atomic():
        application, membership = _locked(application)
        if membership.status != Status.APPLIED:
            raise ValidationError(_("Only an application waiting for a decision can be rejected."))
        lifecycle.move(membership, Status.REJECTED, reason=NOT_APPROVED, note=note, by=by, today=today)
        _decided(application, by, note)
        _tell(application.person, "memberships.application_rejected", application.type)
    log.info("membership application rejected", extra={"fields": {"application": application.pk}})
    return application


def tick(step: ApplicationStep, *, by, done: bool = True, today: datetime.date | None = None) -> ApplicationStep:
    """Mark a checklist step done (or open again). The last open step of a provisional membership makes it active."""
    _needs_person(by)
    with transaction.atomic():
        application, membership = _locked(step.application)
        if membership.status not in (Status.APPLIED, Status.PROVISIONAL):
            raise ValidationError(_("The steps of this application can no longer change."))
        step = ApplicationStep.objects.select_for_update().get(pk=step.pk)
        step.done_at, step.done_by = (timezone.now(), by) if done else (None, None)
        step.save(update_fields=["done_at", "done_by"])
        if done and membership.status == Status.PROVISIONAL and not open_steps(application).exists():
            lifecycle.move(
                membership, Status.ACTIVE, reason=CONDITIONS_MET, by=by, source=MoveSource.STAFF, today=today
            )
            log.info("membership application steps done", extra={"fields": {"application": application.pk}})
    return step


def _needs_person(by) -> None:
    if by is None or not by.pk:
        raise ValidationError(_("A staff member decides an application."))


def _decided(application: Application, by, note: str) -> None:
    application.decided_by, application.decided_at, application.decision_note = by, timezone.now(), note
    application.save(update_fields=["decided_by", "decided_at", "decision_note"])


def _tell(person: Person, kind: str, membership_type: MembershipType) -> None:
    from open_ams.notifications import NoAddress, send

    try:
        send(kind, to=person, data={"membership_type": membership_type.label})
    except NoAddress:
        log.info("no email address for an application message", extra={"fields": {"person": person.pk, "kind": kind}})
