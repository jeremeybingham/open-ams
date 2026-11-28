# SPDX-License-Identifier: AGPL-3.0-or-later
"""The "Needs attention" staff screen (D-0069, D-0163): every open item of the sources the staff member may see,
filtered by kind, assignee and age; each item can be assigned, snoozed or marked done.

Every check goes through the permission service: a source's items are shown, and its states changed, only for staff
holding the source's permission, and only for items the source currently gives that staff member.
"""

import datetime
from typing import Any

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from open_ams.attention.core import queue, source, visible_sources
from open_ams.attention.models import ItemState
from open_ams.permissions import Subject, can, staff

AGES = (("", _("Any age")), ("1", _("Over a day")), ("7", _("Over a week")), ("30", _("Over 30 days")))
SNOOZES = (("1", _("a day")), ("7", _("a week")), ("30", _("30 days")))


def staff_users() -> Any:
    """Who an item can be assigned to: active logins holding at least one role."""
    return get_user_model().objects.filter(is_active=True, groups__isnull=False).distinct().order_by("email")


def user_label(user: Any) -> str:
    return user.get_full_name() or user.email


class FilterForm(forms.Form):
    kind = forms.ChoiceField(label=_("Kind"), required=False)
    assignee = forms.ChoiceField(label=_("Assigned to"), required=False)
    age = forms.ChoiceField(label=_("Age"), required=False, choices=AGES)
    snoozed = forms.BooleanField(label=_("Show snoozed items"), required=False)

    def __init__(self, *args: Any, subject: Subject, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["kind"].choices = [("", _("Every kind")), *((s.kind, s.label) for s in visible_sources(subject))]
        self.fields["assignee"].choices = [
            ("", _("Anyone")),
            ("me", _("Me")),
            ("none", _("Nobody")),
            *((str(u.pk), user_label(u)) for u in staff_users()),
        ]


def _require(request: HttpRequest) -> Subject:
    subject = staff(request.user)
    if not visible_sources(subject):
        raise PermissionDenied
    return subject


class QueueView(WagtailAdminTemplateMixin, TemplateView):
    template_name = "attention/staff/queue.html"
    page_title = _("Needs attention")
    header_icon = "warning"

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [{"url": reverse("wagtailadmin_home"), "label": _("Home")}, {"url": "", "label": self.page_title}]

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        form = FilterForm(self.request.GET or None, subject=self.subject)
        filters = form.cleaned_data if form.is_valid() else {}
        kind = filters.get("kind")
        rows, more = queue(self.subject, [kind] if kind else None)
        now = timezone.now()
        if not filters.get("snoozed"):
            rows = [r for r in rows if not r.snoozed(now)]
        assignee = filters.get("assignee")
        if assignee == "me":
            rows = [r for r in rows if r.assigned_to == self.request.user]
        elif assignee == "none":
            rows = [r for r in rows if r.assigned_to is None]
        elif assignee:
            rows = [r for r in rows if r.assigned_to and str(r.assigned_to.pk) == assignee]
        if filters.get("age"):
            cutoff = now - datetime.timedelta(days=int(filters["age"]))
            rows = [r for r in rows if r.item.since <= cutoff]
        page = Paginator(rows, 50).get_page(self.request.GET.get("p"))
        context.update(
            form=form,
            page=page,
            more=[source(k).label for k in sorted(more)],
            assignees=[(u.pk, user_label(u)) for u in staff_users()],
            snoozes=SNOOZES,
            now=now,
            query=self.request.GET.urlencode(),
        )
        return context

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        subject = _require(request)
        kind, key, action = request.POST.get("kind", ""), request.POST.get("key", ""), request.POST.get("action")
        try:
            s = source(kind)
        except KeyError:
            raise Http404 from None
        if not can(subject, s.permission):
            raise PermissionDenied
        if not any(item.key == key for item in s.items(subject)):
            messages.error(request, _("That item no longer needs attention."))
            return self._back(request)
        state, _created = ItemState.objects.get_or_create(kind=kind, key=key)
        if action == "assign":
            chosen = request.POST.get("assigned_to") or None
            if chosen and not staff_users().filter(pk=chosen).exists():
                raise Http404
            state.assigned_to_id = chosen
        elif action == "snooze":
            days = request.POST.get("days")
            if days not in dict(SNOOZES):
                raise Http404
            state.snoozed_until = timezone.now() + datetime.timedelta(days=int(days))
        elif action == "wake":
            state.snoozed_until = None
        elif action == "done":
            state.done_at, state.done_by = timezone.now(), request.user
        else:
            raise Http404
        state.save()
        return self._back(request)

    def _back(self, request: HttpRequest) -> HttpResponse:
        query = request.POST.get("query", "")
        return redirect(reverse("open_ams_attention:queue") + (f"?{query}" if query else ""))
