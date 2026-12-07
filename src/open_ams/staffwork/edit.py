# SPDX-License-Identifier: AGPL-3.0-or-later
"""Writing notes and tasks (#187, D-0205): the one place that checks the action permission, the record scopes and the
edit window. Screens call these; they raise ``PermissionDenied`` or ``ValidationError``.

- A note is added by anyone with ``staffwork.add_note`` for a person or organization they may see. Its author changes
  or deletes it for ``NOTE_EDIT_WINDOW`` after it was written; ``change_note`` and ``delete_note`` (executive role)
  reach any note at any time. Anyone who may add notes may pin and unpin any note.
- A task is added with ``add_task``, changed and completed or reopened with ``change_task``, removed with
  ``delete_task``. A task linked to a record is added only for a record the staff user may see.
"""

import datetime
from typing import Any

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from open_ams.permissions import Subject, can, scoped
from open_ams.staffwork import links
from open_ams.staffwork.models import Note, Task

NOTE_EDIT_WINDOW = datetime.timedelta(hours=24)
MAX_NOTE = 20_000
MAX_TITLE = 200


def _need(subject: Subject, permission: str) -> None:
    if not can(subject, permission):
        raise PermissionDenied(permission)


def _user(subject: Subject) -> Any:
    user = subject.user
    return user if user is not None and user.is_authenticated and user.pk is not None else None


# --- notes ---


def may_edit_note(subject: Subject, note: Note, now: datetime.datetime | None = None) -> bool:
    """Whether the staff user may change or delete this note: with ``change_note``/``delete_note`` always, as its
    author within the edit window otherwise."""
    user = _user(subject)
    if user is None:
        return False
    own = note.author_id == user.pk and (now or timezone.now()) - note.created_at <= NOTE_EDIT_WINDOW
    return own and can(subject, "staffwork.add_note")


def _clean_body(body: str) -> str:
    body = (body or "").strip()
    if not body:
        raise ValidationError({"body": _("Write the note.")})
    if len(body) > MAX_NOTE:
        raise ValidationError({"body": _("A note holds at most %(max)s characters.") % {"max": MAX_NOTE}})
    return body


def add_note(subject: Subject, target: models.Model, body: str, *, pinned: bool = False) -> Note:
    _need(subject, "staffwork.add_note")
    from open_ams.people.models import Organization, Person

    if not isinstance(target, Person | Organization):
        raise ValidationError(_("Notes go on people and organizations."))
    kind = links.kind_of(type(target))
    assert kind is not None  # people and organizations are registered in links.register_core
    _need(subject, kind.permission)
    if not scoped(subject, kind.source, kind.model.objects.all()).filter(pk=target.pk).exists():
        raise PermissionDenied
    field = "person" if isinstance(target, Person) else "organization"
    return Note.objects.create(**{field: target}, author=_user(subject), body=_clean_body(body), pinned=pinned)


def edit_note(subject: Subject, note: Note, body: str) -> Note:
    _need(subject, "staffwork.view_note")
    if not (can(subject, "staffwork.change_note") or may_edit_note(subject, note)):
        raise PermissionDenied
    note.body = _clean_body(body)
    note.save(update_fields=["body", "updated_at"])
    return note


def set_pinned(subject: Subject, note: Note, pinned: bool) -> Note:
    _need(subject, "staffwork.view_note")
    _need(subject, "staffwork.add_note")
    note.pinned = pinned
    note.save(update_fields=["pinned"])
    return note


def delete_note(subject: Subject, note: Note) -> None:
    _need(subject, "staffwork.view_note")
    if not (can(subject, "staffwork.delete_note") or may_edit_note(subject, note)):
        raise PermissionDenied
    note.delete()


# --- tasks ---


def _clean_title(title: str) -> str:
    title = (title or "").strip()
    if not title:
        raise ValidationError({"title": _("Name the task.")})
    if len(title) > MAX_TITLE:
        raise ValidationError({"title": _("A task title holds at most %(max)s characters.") % {"max": MAX_TITLE}})
    return title


def _check_assignee(assignee: Any) -> None:
    if assignee is not None and not (assignee.is_active and assignee.groups.exists()):
        raise ValidationError({"assignee": _("Choose someone on staff.")})


def _check_link(subject: Subject, link: models.Model | None) -> None:
    if link is None:
        return
    kind = links.kind_of(type(link))
    if kind is None:
        raise ValidationError(_("A task cannot be linked to this kind of record."))
    if (
        not can(subject, kind.permission)
        or not scoped(subject, kind.source, kind.model.objects.all()).filter(pk=link.pk).exists()
    ):
        raise PermissionDenied


def add_task(
    subject: Subject,
    title: str,
    *,
    details: str = "",
    assignee: Any = None,
    due_date: datetime.date | None = None,
    link: models.Model | None = None,
) -> Task:
    _need(subject, "staffwork.add_task")
    title = _clean_title(title)
    _check_assignee(assignee)
    _check_link(subject, link)
    return Task.objects.create(
        title=title,
        details=details or "",
        assignee=assignee,
        due_date=due_date,
        link_type=links.content_type(link) if link is not None else None,
        link_id=link.pk if link is not None else None,
        created_by=_user(subject),
    )


def change_task(
    subject: Subject,
    task: Task,
    *,
    title: str,
    details: str = "",
    assignee: Any = None,
    due_date: datetime.date | None = None,
) -> Task:
    _need(subject, "staffwork.change_task")
    task.title = _clean_title(title)
    _check_assignee(assignee)
    task.details, task.assignee, task.due_date = details or "", assignee, due_date
    task.save(update_fields=["title", "details", "assignee", "due_date", "updated_at"])
    return task


def complete_task(subject: Subject, task: Task) -> Task:
    _need(subject, "staffwork.change_task")
    if task.done_at is None:
        task.done_at, task.done_by = timezone.now(), _user(subject)
        task.save(update_fields=["done_at", "done_by", "updated_at"])
    return task


def reopen_task(subject: Subject, task: Task) -> Task:
    _need(subject, "staffwork.change_task")
    task.done_at = task.done_by = None
    task.save(update_fields=["done_at", "done_by", "updated_at"])
    return task


def delete_task(subject: Subject, task: Task) -> None:
    _need(subject, "staffwork.delete_task")
    with transaction.atomic():
        task.delete()


def staff_users() -> models.QuerySet:
    """Who a task can be assigned to: active logins holding a role (as in Needs attention), by email."""
    return get_user_model().objects.filter(is_active=True, groups__isnull=False).distinct().order_by("email")
