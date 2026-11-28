# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens of the lifecycle (D-0036, D-0041, D-0138): one membership's status (a move, its history, cancelling a
scheduled move) and membership batches (list, prepare, review, confirm or cancel).

Every check goes through the permission service: actions with ``can``, memberships through ``scoped``. Moves go
through the lifecycle service; nothing here writes a status itself.
"""

from typing import Any

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from open_ams.memberships import batches, lifecycle
from open_ams.memberships.models import (
    Membership,
    MembershipBatch,
    MembershipType,
    MoveSource,
    Status,
    StatusChange,
    StatusReason,
    association_today,
    status_labels,
)
from open_ams.people.federation import this_association
from open_ams.permissions import Subject, can, can_see, scoped, staff

MOVE = "memberships.move_membership"
VIEW_BATCH = "memberships.view_membershipbatch"
ADD_BATCH = "memberships.add_membershipbatch"
CONFIRM_BATCH = "memberships.confirm_membershipbatch"
DATE = forms.DateInput(attrs={"type": "date"})


def _require(request: HttpRequest, *permissions: str) -> Subject:
    subject = staff(request.user)
    if not all(can(subject, p) for p in permissions):
        raise PermissionDenied
    return subject


def _reasons() -> Any:
    return StatusReason.objects.filter(active=True)


class _StaffView(WagtailAdminTemplateMixin, TemplateView):
    header_icon = "tasks"

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [
            {"url": reverse("wagtailadmin_home"), "label": _("Home")},
            *self.trail(),
            {"url": "", "label": self.get_page_title()},
        ]

    def trail(self) -> list[dict[str, Any]]:
        return []


# --- one membership ---


class MoveForm(forms.Form):
    to_status = forms.ChoiceField(label=_("Move to"))
    reason = forms.ModelChoiceField(label=_("Reason"), queryset=StatusReason.objects.none())
    effective_on = forms.DateField(label=_("Takes effect"), widget=DATE)
    note = forms.CharField(label=_("Note"), widget=forms.Textarea(attrs={"rows": 3}), required=False)

    def __init__(self, *args: Any, status: str, labels: dict[str, str], **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        allowed = lifecycle.allowed_moves(status)
        self.fields["to_status"].choices = [(s, labels[s]) for s in Status.values if s in allowed]
        self.fields["reason"].queryset = _reasons()


class MembershipStatusView(_StaffView):
    """A membership's status: make a move, see every move, cancel a scheduled one."""

    template_name = "memberships/staff/status.html"
    page_title = _("Membership status")

    def setup_membership(self, request: HttpRequest, pk: int) -> None:
        self.subject = _require(request, MOVE)
        rows = scoped(self.subject, "memberships", Membership.objects.select_related("type", "person"))
        self.membership = rows.filter(pk=pk).first()
        if self.membership is None:
            raise Http404
        self.labels = status_labels()

    def trail(self) -> list[dict[str, Any]]:
        person = self.membership.person
        if person is None:
            return []
        name = person.display_name if can_see(self.subject, "people", "name") else _("Person")
        return [{"url": reverse("open_ams_people:member", args=[person.pk]), "label": name}]

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_membership(request, kwargs["pk"])
        self.form = self.make_form(initial={"effective_on": association_today()})
        return super().get(request, *args, **kwargs)

    def make_form(self, **kwargs: Any) -> MoveForm:
        return MoveForm(status=self.membership.status, labels=self.labels, **kwargs)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_membership(request, kwargs["pk"])
        here = reverse("open_ams_memberships:status", args=[self.membership.pk])
        if cancel_id := request.POST.get("cancel"):
            change = self.membership.status_changes.filter(pk=cancel_id).first()
            if change is None:
                raise Http404
            try:
                lifecycle.cancel(change, note=str(_("Cancelled by staff.")))
            except ValidationError as error:
                messages.error(request, " ".join(error.messages))
            else:
                messages.success(request, _("The scheduled move was cancelled."))
            return redirect(here)
        self.form = self.make_form(data=request.POST)
        if self.form.is_valid():
            data = self.form.cleaned_data
            try:
                change = lifecycle.move(
                    self.membership,
                    data["to_status"],
                    reason=data["reason"],
                    effective_on=data["effective_on"],
                    note=data["note"],
                    by=request.user,
                    source=MoveSource.STAFF,
                )
            except ValidationError as error:
                self.form.add_error(None, error)
            else:
                if change.state == StatusChange.State.APPLIED:
                    messages.success(request, _("The status was changed."))
                else:
                    messages.success(request, _("The move is scheduled for its day."))
                return redirect(here)
        return self.render_to_response(self.get_context_data(**kwargs))

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        changes = self.membership.status_changes.select_related("reason", "created_by", "batch").order_by(
            "-effective_on", "-pk"
        )
        context.update(
            membership=self.membership,
            status_label=self.labels[self.membership.status],
            labels=self.labels,
            form=self.form,
            can_move=bool(lifecycle.allowed_moves(self.membership.status)),
            changes=[
                {"change": c, "from": self.labels[c.from_status], "to": self.labels[c.to_status]} for c in changes
            ],
        )
        return context


# --- batches ---


class BatchListView(_StaffView):
    template_name = "memberships/staff/batch_list.html"
    page_title = _("Membership batches")

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW_BATCH)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        rows = MembershipBatch.objects.select_related("reason").annotate(
            included=Count("items", filter=Q(items__included=True))
        )
        page = Paginator(rows.order_by("-created_at", "-pk"), 50).get_page(self.request.GET.get("p"))
        labels = status_labels()
        for batch in page:
            batch.to_label = labels[batch.to_status]
        context.update(page=page, can_add=can(self.subject, ADD_BATCH))
        return context


class BatchForm(forms.Form):
    title = forms.CharField(label=_("Title"), max_length=200)
    to_status = forms.ChoiceField(label=_("Move to"))
    reason = forms.ModelChoiceField(label=_("Reason"), queryset=StatusReason.objects.none())
    effective_on = forms.DateField(label=_("Takes effect"), widget=DATE)
    note = forms.CharField(label=_("Note"), widget=forms.Textarea(attrs={"rows": 3}), required=False)
    types = forms.ModelMultipleChoiceField(
        label=_("Membership types"),
        queryset=MembershipType.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        help_text=_("Memberships of these types, with this association."),
    )
    from_statuses = forms.MultipleChoiceField(label=_("Now in status"), widget=forms.CheckboxSelectMultiple, choices=())

    def __init__(self, *args: Any, labels: dict[str, str], **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        choices = [(s, labels[s]) for s in Status.values]
        self.fields["to_status"].choices = choices
        self.fields["from_statuses"].choices = choices
        self.fields["reason"].queryset = _reasons()


class BatchCreateView(_StaffView):
    """Prepare a batch by hand: one move for the memberships of some types now in some statuses."""

    template_name = "memberships/staff/batch_new.html"
    page_title = _("Prepare a membership batch")

    def trail(self) -> list[dict[str, Any]]:
        return [{"url": reverse("open_ams_memberships:batches"), "label": _("Membership batches")}]

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW_BATCH, ADD_BATCH)
        self.labels = status_labels()
        initial = {"effective_on": association_today()}
        self.form = BatchForm(request.POST or None, labels=self.labels, initial=initial)
        return super().dispatch(request, *args, **kwargs)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.form.is_valid():
            data = self.form.cleaned_data
            rows = scoped(
                self.subject,
                "memberships",
                Membership.objects.filter(
                    type__in=data["types"], status__in=data["from_statuses"], association=this_association()
                ),
            )
            batch = batches.prepare_batch(
                title=data["title"],
                to_status=data["to_status"],
                reason=data["reason"],
                effective_on=data["effective_on"],
                memberships=rows.only("pk", "status"),
                note=data["note"],
                by=request.user,
            )
            return redirect("open_ams_memberships:batch", batch.pk)
        return self.render_to_response(self.get_context_data(**kwargs))

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["form"] = self.form
        return context


class BatchView(_StaffView):
    """Review one batch: take memberships out, then confirm or cancel it; afterwards, what happened to each."""

    template_name = "memberships/staff/batch.html"

    def trail(self) -> list[dict[str, Any]]:
        return [{"url": reverse("open_ams_memberships:batches"), "label": _("Membership batches")}]

    def get_page_title(self) -> str:
        return self.batch.title

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW_BATCH)
        self.batch = MembershipBatch.objects.select_related("reason").filter(pk=kwargs["pk"]).first()
        if self.batch is None:
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    def items(self) -> Any:
        """The batch's items whose membership this user may see."""
        visible = scoped(self.subject, "memberships", Membership.objects.all()).values("pk")
        return (
            self.batch.items.filter(membership__in=visible)
            .select_related("membership__type", "membership__person", "membership__organization", "change")
            .order_by("pk")
        )

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        _require(request, CONFIRM_BATCH)
        here = reverse("open_ams_memberships:batch", args=[self.batch.pk])
        if self.batch.state != MembershipBatch.State.PREPARED:
            messages.error(request, _("This batch has already been confirmed or cancelled."))
            return redirect(here)
        page_ids = {int(v) for v in request.POST.getlist("on_page") if v.isdigit()}
        kept = {int(v) for v in request.POST.getlist("included") if v.isdigit()}
        mine = self.items().filter(pk__in=page_ids)
        mine.filter(pk__in=kept).update(included=True)
        mine.exclude(pk__in=kept).update(included=False)
        action = request.POST.get("action")
        try:
            if action == "confirm":
                counts = batches.confirm_batch(self.batch, by=request.user)
                messages.success(
                    request,
                    _("Batch confirmed: %(moved)d moved, %(skipped)d could not move, %(left_out)d left out.") % counts,
                )
            elif action == "cancel":
                batches.cancel_batch(self.batch, by=request.user)
                messages.success(request, _("Batch cancelled: nothing was moved."))
            else:
                messages.success(request, _("Your choices were saved."))
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
        return redirect(f"{here}?p={request.POST.get('p', '1')}")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        items = self.items()
        page = Paginator(items, 100).get_page(self.request.GET.get("p"))
        names = can_see(self.subject, "people", "name")
        labels = status_labels()
        rows = []
        for item in page:
            membership = item.membership
            holder = membership.holder
            if membership.person_id and not names:
                label = _("Person %(id)s") % {"id": membership.person_id}
            else:
                label = getattr(holder, "display_name", None) or str(holder)
            rows.append({"item": item, "holder": label, "membership": membership, "status": labels[membership.status]})
        prepared = self.batch.state == MembershipBatch.State.PREPARED
        context.update(
            batch=self.batch,
            to_label=labels[self.batch.to_status],
            rows=rows,
            page=page,
            counts=items.aggregate(all=Count("pk"), included=Count("pk", filter=Q(included=True))),
            prepared=prepared,
            can_confirm=prepared and can(self.subject, CONFIRM_BATCH),
        )
        return context
