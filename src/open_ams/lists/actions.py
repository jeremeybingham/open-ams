# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bulk actions on a list's rows (D-0071, D-0036, D-0170).

An action is registered with ``register_action(BulkAction(...))``: the sources whose rows it takes, the permissions it
needs, a form for its settings, ``describe(data, count)`` (what staff are asked to confirm) and ``run(rows, data, by,
subject)``, which returns how many rows it changed and, optionally, where to go next. Nothing runs before a staff
member has seen the description and the number of rows and confirmed. Changes to memberships are never made here: the
membership action prepares a batch, which staff confirm on its own screen (D-0041). Layers register their own actions.
"""

import datetime
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models, transaction
from django.db.models import Q
from django.urls import reverse
from django.utils.text import slugify
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from open_ams.accounts import invitations
from open_ams.groups.models import Group, GroupMembership, Position
from open_ams.lists.models import PersonTag, Tag
from open_ams.memberships import batches
from open_ams.memberships.models import Membership, MembershipType, StatusReason, association_today, status_labels
from open_ams.people.federation import this_association
from open_ams.permissions import Subject, can, scoped

DATE = forms.DateInput(attrs={"type": "date"})


@dataclass(frozen=True)
class Result:
    changed: int
    next_url: str = ""


@dataclass(frozen=True)
class BulkAction:
    key: str
    label: Any
    sources: tuple[str, ...]
    permissions: tuple[str, ...]
    form: Callable[..., forms.Form]  # called with (data, subject=...)
    describe: Callable[[dict, int], str]
    run: Callable[[models.QuerySet, dict, Any, Subject], Result]
    help_text: Any = ""


_actions: dict[str, BulkAction] = {}


def register_action(*items: BulkAction) -> None:
    for item in items:
        if item.key in _actions:
            raise ValueError(f"Bulk action {item.key!r} is registered twice")
        _actions[item.key] = item


def actions_for(subject: Subject, source_key: str) -> list[BulkAction]:
    return [a for a in _actions.values() if source_key in a.sources and all(can(subject, p) for p in a.permissions)]


def get_action(key: str) -> BulkAction | None:
    return _actions.get(key)


# --- add to a group ---


class GroupForm(forms.Form):
    group = forms.ModelChoiceField(label=gettext_lazy("Group"), queryset=Group.objects.none())
    position = forms.ModelChoiceField(label=gettext_lazy("Position"), queryset=Position.objects.none())
    start_date = forms.DateField(label=gettext_lazy("From"), widget=DATE)
    end_date = forms.DateField(label=gettext_lazy("Until"), widget=DATE, required=False)

    def __init__(self, *args: Any, subject: Subject, **kwargs: Any) -> None:
        kwargs.setdefault("initial", {"start_date": association_today()})
        super().__init__(*args, **kwargs)
        self.fields["group"].queryset = scoped(subject, "groups", Group.objects.all()).order_by("name")
        self.fields["position"].queryset = Position.objects.filter(active=True)

    def clean(self) -> dict:
        data = super().clean()
        start, end = data.get("start_date"), data.get("end_date")
        if start and end and end < start:
            raise ValidationError(_("The end date comes before the start date."))
        return data


def _add_to_group(rows: models.QuerySet, data: dict, by: Any, subject: Subject) -> Result:
    group, position, start, end = data["group"], data["position"], data["start_date"], data["end_date"]
    clashing = GroupMembership.objects.filter(group=group, position=position).filter(
        Q(start_date__isnull=True) | Q(start_date__lte=end or datetime.date.max),
        Q(end_date__isnull=True) | Q(end_date__gte=start),
    )
    people = rows.exclude(pk__in=clashing.values("person")).values_list("pk", flat=True)
    terms = [
        GroupMembership(group=group, position=position, person_id=pk, start_date=start, end_date=end) for pk in people
    ]
    GroupMembership.objects.bulk_create(terms)
    return Result(len(terms))


def _describe_group(data: dict, count: int) -> str:
    return _("Add %(count)s people to %(group)s as %(position)s from %(start)s. People who already hold that position "
             "there on any of those days are left as they are.") % {
        "count": count, "group": data["group"], "position": data["position"], "start": data["start_date"],
    }  # fmt: skip


# --- tags ---


class TagForm(forms.Form):
    tag = forms.ModelChoiceField(label=gettext_lazy("Tag"), queryset=Tag.objects.none(), required=False)
    new_tag = forms.CharField(
        label=gettext_lazy("Or a new tag"), max_length=200, required=False,
        help_text=gettext_lazy("Makes the tag if there is none with this name."),
    )  # fmt: skip

    def __init__(self, *args: Any, subject: Subject, adding: bool = True, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["tag"].queryset = Tag.objects.filter(active=True)
        if not adding or not can(subject, "lists.add_tag"):
            del self.fields["new_tag"]
            self.fields["tag"].required = True

    def clean(self) -> dict:
        data = super().clean()
        if not data.get("tag") and not data.get("new_tag", "").strip():
            raise ValidationError(_("Choose a tag or name a new one."))
        return data


def _tag_for(data: dict) -> Tag:
    if data.get("tag"):
        return data["tag"]
    label = data["new_tag"].strip()
    found = Tag.objects.filter(label__iexact=label).first()
    if found is not None:
        return found
    base = slugify(label).replace("-", "_")[:40] or "tag"
    if not base[0].isalpha():
        base = "tag_" + base
    code, n = base, 1
    while Tag.objects.filter(code=code).exists():
        n += 1
        code = f"{base}_{n}"
    return Tag.objects.create(code=code, label=label)


def _add_tag(rows: models.QuerySet, data: dict, by: Any, subject: Subject) -> Result:
    tag = _tag_for(data)
    people = rows.exclude(tags__tag=tag).values_list("pk", flat=True)
    made = PersonTag.objects.bulk_create([PersonTag(person_id=pk, tag=tag, added_by=by) for pk in people])
    return Result(len(made))


def _remove_tag(rows: models.QuerySet, data: dict, by: Any, subject: Subject) -> Result:
    removed, _counts = PersonTag.objects.filter(tag=data["tag"], person__in=rows.values("pk")).delete()
    return Result(removed)


def _describe_tag(data: dict, count: int) -> str:
    name = data.get("tag") or data.get("new_tag")
    return _("Tag %(count)s people with “%(tag)s” (people who have it already are left as they are).") % {
        "count": count, "tag": name,
    }  # fmt: skip


def _describe_untag(data: dict, count: int) -> str:
    return _("Remove the tag “%(tag)s” from those of these %(count)s people who have it.") % {
        "count": count, "tag": data["tag"],
    }  # fmt: skip


# --- prepare a membership batch ---


class BatchForm(forms.Form):
    title = forms.CharField(label=gettext_lazy("Title"), max_length=200)
    to_status = forms.ChoiceField(label=gettext_lazy("Move to"))
    reason = forms.ModelChoiceField(label=gettext_lazy("Reason"), queryset=StatusReason.objects.none())
    effective_on = forms.DateField(label=gettext_lazy("Takes effect"), widget=DATE)
    note = forms.CharField(label=gettext_lazy("Note"), widget=forms.Textarea(attrs={"rows": 3}), required=False)
    types = forms.ModelMultipleChoiceField(
        label=gettext_lazy("Membership types"), queryset=MembershipType.objects.all(),
        widget=forms.CheckboxSelectMultiple, required=False,
        help_text=gettext_lazy("For a list of people: their memberships of these types with this association (all "
                               "types if none is chosen)."),
    )  # fmt: skip

    def __init__(self, *args: Any, subject: Subject, **kwargs: Any) -> None:
        kwargs.setdefault("initial", {"effective_on": association_today()})
        super().__init__(*args, **kwargs)
        labels = status_labels()
        self.fields["to_status"].choices = list(labels.items())
        self.fields["reason"].queryset = StatusReason.objects.filter(active=True)


def _memberships(rows: models.QuerySet, data: dict, subject: Subject) -> models.QuerySet:
    if rows.model is Membership:
        found = rows
    else:
        found = Membership.objects.filter(person__in=rows.values("pk"), association=this_association())
        if data.get("types"):
            found = found.filter(type__in=data["types"])
    return scoped(subject, "memberships", found)


def _prepare_batch(rows: models.QuerySet, data: dict, by: Any, subject: Subject) -> Result:
    batch = batches.prepare_batch(
        title=data["title"], to_status=data["to_status"], reason=data["reason"], effective_on=data["effective_on"],
        memberships=_memberships(rows, data, subject).only("pk", "status"), note=data["note"], by=by,
    )  # fmt: skip
    return Result(batch.items.count(), reverse("open_ams_memberships:batch", args=[batch.pk]))


def _describe_batch(data: dict, count: int) -> str:
    return _(
        "Prepare a membership batch “%(title)s” from these %(count)s rows: their memberships that may move to "
        "%(status)s. Nothing changes until someone confirms the batch on its own screen."
    ) % {"title": data["title"], "count": count, "status": status_labels().get(data["to_status"], data["to_status"])}


# --- portal invitations (#183, D-0201) ---


class InviteForm(forms.Form):
    """The invitation has no settings."""

    def __init__(self, *args: Any, subject: Subject, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)


def _invite(rows: models.QuerySet, data: dict, by: Any, subject: Subject) -> Result:
    base_url = invitations.base_url_for()
    sent = 0
    for person in rows.filter(account__isnull=True):
        try:
            invitations.invite(person, by=subject, base_url=base_url)
        except ValidationError, PermissionDenied:  # no address, or the address is someone else's login: skip
            continue
        sent += 1
    return Result(sent)


def _describe_invite(data: dict, count: int) -> str:
    return _(
        "Send a portal invitation to the people among these %(count)s rows who have no login and an email address. "
        "People who already have an unused invitation get a new one that replaces it."
    ) % {"count": count}


register_action(
    BulkAction(
        "invite", gettext_lazy("Invite to the member portal"), ("people",), ("accounts.add_invitation",), InviteForm,
        _describe_invite, _invite,
    ),
    BulkAction(
        "add_to_group", gettext_lazy("Add to a group"), ("people",),
        ("groups.view_group", "groups.add_groupmembership"), GroupForm, _describe_group, _add_to_group,
    ),
    BulkAction(
        "add_tag", gettext_lazy("Add a tag"), ("people",), ("lists.add_persontag",), TagForm, _describe_tag,
        _add_tag,
    ),
    BulkAction(
        "remove_tag", gettext_lazy("Remove a tag"), ("people",), ("lists.delete_persontag",),
        lambda *a, **k: TagForm(*a, adding=False, **k), _describe_untag, _remove_tag,
    ),
    BulkAction(
        "membership_batch", gettext_lazy("Prepare a membership batch"), ("people", "memberships"),
        ("memberships.view_membershipbatch", "memberships.add_membershipbatch"), BatchForm, _describe_batch,
        _prepare_batch,
        help_text=gettext_lazy("Staff confirm the batch on the membership batch screen before anything changes."),
    ),
)  # fmt: skip


def run(action: BulkAction, rows: models.QuerySet, data: dict, *, by: Any, subject: Subject, saved_list=None) -> Result:
    """Run a confirmed action and record it (counts only)."""
    import logging

    from open_ams.lists.models import BulkActionRun

    if not all(can(subject, p) for p in action.permissions):
        raise ValidationError(_("You may not do this."))
    count = rows.count()
    with transaction.atomic():
        result = action.run(rows, data, by, subject)
        BulkActionRun.objects.create(
            saved_list=saved_list, action=action.key, rows=count, changed=result.changed, by=by
        )
    logging.getLogger(__name__).info(
        "bulk action run", extra={"fields": {"action": action.key, "rows": count, "changed": result.changed}}
    )
    return result
