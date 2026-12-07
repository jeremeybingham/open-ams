# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for notes and tasks (#187): add, edit, pin and delete a note on a member or organization page; the task
list ("My tasks" first), a task's page, and add, edit, complete, reopen and delete a task.

Every change goes through ``open_ams.staffwork.edit``, which checks the action permission, the record scopes and the
edit window again. A record the user may not see is a 404; an action they may not take is refused.
"""

from typing import Any, ClassVar

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin
from wagtail.admin.widgets.button import HeaderButton

from open_ams import years
from open_ams.people.models import Organization, Person
from open_ams.people.staff_edit import _FormView, find, record_name, record_url, require
from open_ams.permissions import Subject, can, staff
from open_ams.staffwork import edit, links
from open_ams.staffwork.models import Note, Task

DATE = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
LIST_ROWS = 200


def _show_errors(form: forms.Form, error: ValidationError) -> None:
    if hasattr(error, "error_dict"):
        for field, errors in error.error_dict.items():
            form.add_error(field if field in form.fields else None, errors)
    else:
        form.add_error(None, error)


def _next(request: HttpRequest, default: str) -> str:
    target = request.GET.get("next", "")
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return target
    return default


def _note(subject: Subject, pk: int) -> Note:
    if not can(subject, "staffwork.view_note"):
        raise PermissionDenied
    note = Note.objects.select_related("person", "organization").filter(pk=pk).first()
    if note is None:
        raise Http404
    find(subject, type(note.person or note.organization), (note.person_id or note.organization_id))  # visible?
    return note


def _task(subject: Subject, pk: int) -> Task:
    if not can(subject, "staffwork.view_task"):
        raise PermissionDenied
    task = Task.objects.select_related("assignee", "done_by").filter(pk=pk).first()
    if task is None:
        raise Http404
    return task


# --- notes ---


class NoteForm(forms.Form):
    body = forms.CharField(label=_("Note"), widget=forms.Textarea(attrs={"rows": 6}), max_length=edit.MAX_NOTE)
    pinned = forms.BooleanField(label=_("Pin it to the top"), required=False)


class _NoteView(_FormView):
    header_icon = "edit"

    @property
    def back(self) -> str:
        return _next(self.request, record_url(self.record))

    def attempt(self, request: HttpRequest, action: Any, done: str) -> HttpResponse | None:
        try:
            action()
        except ValidationError as error:
            _show_errors(self.form, error)
            return None
        messages.success(request, done)
        return redirect(self.back)


class NoteAddView(_NoteView):
    page_title = _("Add a note")

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        model = {"person": Person, "organization": Organization}.get(kwargs["kind"])
        if model is None:
            raise Http404
        self.subject = require(request, "staffwork.add_note")
        self.record = find(self.subject, model, kwargs["pk"])
        self.form = NoteForm(request.POST if request.method == "POST" else None)

    def save(self, request: HttpRequest) -> HttpResponse | None:
        data = self.form.cleaned_data
        return self.attempt(
            request,
            lambda: edit.add_note(self.subject, self.record, data["body"], pinned=data["pinned"]),
            _("Note added."),
        )


class NoteEditView(_NoteView):
    page_title = _("Change a note")

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = staff(request.user)
        self.note = _note(self.subject, kwargs["pk"])
        self.record = self.note.person or self.note.organization
        if not (can(self.subject, "staffwork.change_note") or edit.may_edit_note(self.subject, self.note)):
            raise PermissionDenied
        form = NoteForm(request.POST if request.method == "POST" else None, initial={"body": self.note.body})
        del form.fields["pinned"]
        self.form = form

    def save(self, request: HttpRequest) -> HttpResponse | None:
        return self.attempt(
            request, lambda: edit.edit_note(self.subject, self.note, self.form.cleaned_data["body"]), _("Saved.")
        )


class NoteDeleteView(_NoteView):
    page_title = _("Delete a note")
    template_name = "people/staff/confirm.html"

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = staff(request.user)
        self.note = _note(self.subject, kwargs["pk"])
        self.record = self.note.person or self.note.organization
        if not (can(self.subject, "staffwork.delete_note") or edit.may_edit_note(self.subject, self.note)):
            raise PermissionDenied

    def save(self, request: HttpRequest) -> HttpResponse | None:
        edit.delete_note(self.subject, self.note)
        messages.success(request, _("Note deleted."))
        return redirect(self.back)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context.update(text=_("Delete this note? Its history stays in the change history."), button=_("Delete"))
        return context


class NotePinView(View):
    """Pin or unpin a note (a POST from the notes panel)."""

    http_method_names: ClassVar[list[str]] = ["post"]

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        subject = staff(request.user)
        note = _note(subject, pk)
        edit.set_pinned(subject, note, not note.pinned)
        return redirect(_next(request, record_url(note.person or note.organization)))


# --- tasks ---


class TaskForm(forms.Form):
    title = forms.CharField(label=_("Task"), max_length=edit.MAX_TITLE)
    details = forms.CharField(label=_("Details"), required=False, widget=forms.Textarea(attrs={"rows": 4}))
    assignee = forms.ModelChoiceField(edit.staff_users(), label=_("Assigned to"), required=False)
    due_date = forms.DateField(label=_("Due"), required=False, widget=DATE)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["assignee"].queryset = edit.staff_users()
        self.fields["assignee"].label_from_instance = lambda user: user.get_full_name() or user.email


class _TaskView(_FormView):
    header_icon = "tasks"
    list_url_name = "open_ams_staffwork:tasks"
    list_label = _("Tasks")
    task: Task | None = None

    @property
    def back(self) -> str:
        default = reverse("open_ams_staffwork:task", args=[self.task.pk]) if self.task else reverse(self.list_url_name)
        return _next(self.request, default)

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        items = [
            {"url": reverse("wagtailadmin_home"), "label": _("Home")},
            {"url": reverse(self.list_url_name), "label": self.list_label},
        ]
        if self.task is not None:
            items.append({"url": reverse("open_ams_staffwork:task", args=[self.task.pk]), "label": self.task.title})
        return [*items, {"url": "", "label": self.get_page_title()}]


class TaskAddView(_TaskView):
    page_title = _("Add a task")

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "staffwork.add_task")
        self.link = None
        if spec := request.GET.get("link"):
            name, _sep, pk = spec.partition(":")
            kind = links.by_name(name)
            if kind is None or not pk.isdigit():
                raise Http404
            self.link = find(self.subject, kind.model, int(pk))
        initial = {"assignee": request.user.pk}
        self.form = TaskForm(request.POST if request.method == "POST" else None, initial=initial)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        if self.link is not None:
            context["warnings"] = [_("The task is about %(name)s.") % {"name": record_name(self.subject, self.link)}]
        return context

    def save(self, request: HttpRequest) -> HttpResponse | None:
        data = self.form.cleaned_data
        try:
            task = edit.add_task(
                self.subject,
                data["title"],
                details=data["details"],
                assignee=data["assignee"],
                due_date=data["due_date"],
                link=self.link,
            )
        except ValidationError as error:
            _show_errors(self.form, error)
            return None
        messages.success(request, _("Task added."))
        return redirect(_next(request, reverse("open_ams_staffwork:task", args=[task.pk])))


class TaskEditView(_TaskView):
    page_title = _("Change a task")

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "staffwork.view_task", "staffwork.change_task")
        self.task = _task(self.subject, kwargs["pk"])
        initial = {
            "title": self.task.title,
            "details": self.task.details,
            "assignee": self.task.assignee_id,
            "due_date": self.task.due_date,
        }
        self.form = TaskForm(request.POST if request.method == "POST" else None, initial=initial)

    def save(self, request: HttpRequest) -> HttpResponse | None:
        data = self.form.cleaned_data
        try:
            edit.change_task(
                self.subject,
                self.task,
                title=data["title"],
                details=data["details"],
                assignee=data["assignee"],
                due_date=data["due_date"],
            )
        except ValidationError as error:
            _show_errors(self.form, error)
            return None
        messages.success(request, _("Saved."))
        return redirect(self.back)


class TaskDeleteView(_TaskView):
    page_title = _("Delete a task")
    template_name = "people/staff/confirm.html"

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "staffwork.view_task", "staffwork.delete_task")
        self.task = _task(self.subject, kwargs["pk"])

    @property
    def back(self) -> str:
        return _next(self.request, reverse(self.list_url_name))

    def save(self, request: HttpRequest) -> HttpResponse | None:
        edit.delete_task(self.subject, self.task)
        messages.success(request, _("Task deleted."))
        return redirect(self.back)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context.update(text=_("Delete this task?"), button=_("Delete"))
        return context


class TaskStateView(View):
    """Mark a task done or open it again (a POST from the task page, the list or the dashboard tile)."""

    http_method_names: ClassVar[list[str]] = ["post"]
    done = True

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        subject = staff(request.user)
        task = _task(subject, pk)
        (edit.complete_task if self.done else edit.reopen_task)(subject, task)
        return redirect(_next(request, reverse("open_ams_staffwork:task", args=[task.pk])))


class TaskPageView(WagtailAdminTemplateMixin, TemplateView):
    template_name = "staffwork/staff/task_page.html"
    header_icon = "tasks"

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = staff(request.user)
        self.task = _task(self.subject, kwargs["pk"])
        return super().get(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return self.task.title

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [
            {"url": reverse("wagtailadmin_home"), "label": _("Home")},
            {"url": reverse("open_ams_staffwork:tasks"), "label": _("Tasks")},
            {"url": "", "label": self.task.title},
        ]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        task, subject = self.task, self.subject
        link = links.resolve(subject, task.link_type_id, task.link_id)
        context.update(
            task=task,
            link=link,
            has_hidden_link=task.link_type_id is not None and link is None,
            overdue=_overdue(task),
            may_change=can(subject, "staffwork.change_task"),
            may_delete=can(subject, "staffwork.delete_task"),
        )
        return context


def _overdue(task: Task) -> bool:
    return task.done_at is None and task.due_date is not None and task.due_date < years.today()


class TaskListView(WagtailAdminTemplateMixin, TemplateView):
    """Tasks: yours by default, open ones by default; ``?who=all`` and ``?status=done|all`` widen it."""

    template_name = "staffwork/staff/task_list.html"
    page_title = _("Tasks")
    header_icon = "tasks"

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = staff(request.user)
        if not can(self.subject, "staffwork.view_task"):
            raise PermissionDenied
        return super().get(request, *args, **kwargs)

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [{"url": reverse("wagtailadmin_home"), "label": _("Home")}, {"url": "", "label": _("Tasks")}]

    @property
    def header_buttons(self) -> list:
        if can(self.subject, "staffwork.add_task"):
            return [HeaderButton(_("Add a task"), reverse("open_ams_staffwork:task_add"), icon_name="plus")]
        return []

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        who = "all" if self.request.GET.get("who") == "all" else "mine"
        status = self.request.GET.get("status") if self.request.GET.get("status") in ("done", "all") else "open"
        tasks = Task.objects.select_related("assignee")
        if who == "mine":
            tasks = tasks.filter(assignee=self.request.user)
        if status == "open":
            tasks = tasks.filter(done_at__isnull=True)
        elif status == "done":
            tasks = tasks.filter(done_at__isnull=False).order_by("-done_at")
        cache: dict[tuple[int | None, int | None], tuple[str, str] | None] = {}
        rows = []
        change = can(self.subject, "staffwork.change_task")
        for task in tasks[: LIST_ROWS + 1]:
            key = (task.link_type_id, task.link_id)
            if key not in cache:
                cache[key] = links.resolve(self.subject, *key)
            rows.append({"task": task, "link": cache[key], "overdue": _overdue(task), "may_change": change})
        context.update(
            rows=rows[:LIST_ROWS],
            more=len(rows) > LIST_ROWS,
            who=who,
            status=status,
            here=self.request.get_full_path(),
        )
        return context


# --- the search box ---


class SearchView(WagtailAdminTemplateMixin, TemplateView):
    """What the sidebar search box opens: every provider's results, or the record itself when only one matched."""

    template_name = "staffwork/staff/search.html"
    page_title = _("Search")
    header_icon = "search"

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        from open_ams.staffwork import search

        self.subject = staff(request.user)
        if not search.usable(self.subject):
            raise PermissionDenied
        self.q = " ".join(request.GET.get("q", "").split())
        self.found = search.find(self.subject, self.q)
        every = [r for _provider, results in self.found for r in results]
        if len(every) == 1:
            return redirect(every[0].url)
        return super().get(request, *args, **kwargs)

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [{"url": reverse("wagtailadmin_home"), "label": _("Home")}, {"url": "", "label": _("Search")}]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        from open_ams.staffwork import search

        context = super().get_context_data(**kwargs)
        context.update(q=self.q, found=self.found, too_short=0 < len(self.q) < search.MIN_LENGTH, limit=search.LIMIT)
        return context
