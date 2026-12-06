# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for saved lists (D-0138, D-0170): the lists by folder, the editor, a list's rows, exports and bulk
actions. Every check goes through the permission service; rows and columns are always the reader's (``service``)."""

from typing import Any

from django import forms
from django.contrib import messages
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from open_ams.lists import actions, editor, service
from open_ams.lists.models import Folder, Kind, SavedList, Sharing
from open_ams.lists.service import ADD, CHANGE, DELETE, EXPORT, VIEW, ListRefused
from open_ams.permissions import Subject, can, staff
from open_ams.reporting import FieldType, filters

PREVIEW_ROWS = 10
# The Export menu (#159): the kinds ``export`` answers, in the order shown.
EXPORT_LABELS = [
    ("csv", gettext_lazy("CSV")),
    ("xlsx", gettext_lazy("Excel")),
    ("json", gettext_lazy("JSON")),
    ("ndjson", gettext_lazy("NDJSON")),
]


def _require(request: HttpRequest, *permissions: str) -> Subject:
    subject = staff(request.user)
    if not all(can(subject, p) for p in permissions):
        raise PermissionDenied
    return subject


def _list(request: HttpRequest, pk: int) -> SavedList:
    found = service.visible_lists(request.user).filter(pk=pk).first()
    if found is None:
        raise Http404
    return found


class _StaffView(WagtailAdminTemplateMixin, TemplateView):
    header_icon = "list-ul"

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [
            {"url": reverse("wagtailadmin_home"), "label": gettext_lazy("Home")},
            *self.trail(),
            {"url": "", "label": self.get_page_title()},
        ]

    def trail(self) -> list[dict[str, Any]]:
        return [{"url": reverse("open_ams_lists:index"), "label": gettext_lazy("Saved lists")}]


class IndexView(_StaffView):
    template_name = "lists/staff/index.html"
    page_title = gettext_lazy("Saved lists")

    def trail(self) -> list[dict[str, Any]]:
        return []

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        folders: dict[str, list[SavedList]] = {}
        for item in service.visible_lists(self.request.user).order_by("folder__name", "name", "pk"):
            folders.setdefault(item.folder.name if item.folder else "", []).append(item)
        context.update(folders=sorted(folders.items()), can_add=can(self.subject, ADD))
        return context


# --- the editor ---


class ListForm(forms.Form):
    name = forms.CharField(label=gettext_lazy("Name"), max_length=200)
    description = forms.CharField(
        label=gettext_lazy("Description"), widget=forms.Textarea(attrs={"rows": 2}), required=False
    )
    source = forms.ChoiceField(label=gettext_lazy("Rows"), help_text=gettext_lazy("What each row of the list is."))
    kind = forms.ChoiceField(label=gettext_lazy("Kind"), choices=Kind.choices, widget=forms.RadioSelect)
    sharing = forms.ChoiceField(label=gettext_lazy("Shared with"), choices=Sharing.choices, widget=forms.RadioSelect)
    roles = forms.ModelMultipleChoiceField(
        label=gettext_lazy("Roles"), queryset=Group.objects.order_by("name"), required=False,
        widget=forms.CheckboxSelectMultiple,
    )  # fmt: skip
    folder = forms.ModelChoiceField(label=gettext_lazy("Folder"), queryset=Folder.objects.all(), required=False)
    new_folder = forms.CharField(label=gettext_lazy("Or a new folder"), max_length=100, required=False)

    def __init__(self, *args: Any, subject: Subject, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["source"].choices = service.sources_for(subject)
        self.fields["source"].widget.attrs["data-refresh"] = ""

    def clean(self) -> dict:
        data = super().clean()
        if data.get("sharing") == Sharing.ROLES and not data.get("roles"):
            raise ValidationError(_("Choose the roles the list is shared with."))
        return data


class EditView(_StaffView):
    """Make a list, or change one of your own. "Refresh" and the add buttons draw the page again; "Save" saves."""

    template_name = "lists/staff/edit.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW, ADD if "pk" not in kwargs else CHANGE)
        self.object = None
        if "pk" in kwargs:
            self.object = _list(request, kwargs["pk"])
            if not service.may_change(request.user, self.object):
                raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return self.object.name if self.object else _("New list")

    def _initial(self) -> dict[str, Any]:
        if self.object is None:
            return {"kind": Kind.DYNAMIC, "sharing": Sharing.PRIVATE, "source": "people"}
        o = self.object
        return {"name": o.name, "description": o.description, "source": o.source, "kind": o.kind,
                "sharing": o.sharing, "roles": list(o.roles.all()), "folder": o.folder}  # fmt: skip

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = ListForm(initial=self._initial(), subject=self.subject)
        if self.object:
            state = editor.from_definition(self.object.definition, self.object.columns, self.object.source)
        else:
            state = editor.State(columns=["name"] if self._initial()["source"] == "people" else [])
        return self.render(form, self._initial()["source"], state)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = ListForm(request.POST, subject=self.subject)
        source = request.POST.get("source", "")
        if source not in dict(service.sources_for(self.subject)):
            source = self.object.source if self.object else "people"
        previous = request.POST.get("previous_source", source)
        state = editor.from_post(request.POST, source)
        if previous != source:  # a new kind of row: the old fields mean nothing there
            state = editor.State()
        button = request.POST.get("do", "")
        editor.apply_button(state, button)
        if button != "save" or not form.is_valid():
            return self.render(form, source, state, preview=button == "refresh")
        try:
            definition, columns = service.check(self.subject, source, editor.definition(state), state.columns)
        except ValidationError as error:
            return self.render(form, source, state, errors=error.messages)
        saved = self._save(form.cleaned_data, source, definition, columns)
        messages.success(request, _("The list is saved."))
        return redirect("open_ams_lists:list", saved.pk)

    def _save(self, data: dict, source: str, definition: dict, columns: list[str]) -> SavedList:
        with transaction.atomic():
            folder = data["folder"]
            if data["new_folder"].strip():
                folder, _made = Folder.objects.get_or_create(name=data["new_folder"].strip())
            item = self.object or SavedList(owner=self.request.user)
            item.name, item.description, item.source = data["name"], data["description"], source
            item.kind, item.sharing, item.folder = data["kind"], data["sharing"], folder
            item.definition, item.columns = definition, columns
            item.save()
            item.roles.set(data["roles"] if data["sharing"] == Sharing.ROLES else [])
            if item.static:
                service.take_snapshot(self.subject, item)
            else:
                item.rows.all().delete()
                if item.snapshot_at:
                    item.snapshot_at = None
                    item.save(update_fields=["snapshot_at"])
        return item

    def render(
        self, form: ListForm, source: str, state: editor.State, *, preview: bool = False, errors: list[str] = ()
    ) -> HttpResponse:
        fields = service.field_paths(self.subject, source)
        by_path = {f.path: f for f in fields}
        rows = [_row(n, c, by_path) for n, c in enumerate(state.conditions)]
        count = None
        if preview:
            try:
                count = service.preview(self.subject, source, editor.definition(state)).count()
            except ListRefused as error:
                errors = [str(error)]
        context = self.get_context_data(
            form=form,
            source=source,
            state=state,
            sections=[
                {"k": k, "match": match, "rows": [r for r in rows if r["cond"].group == k]}
                for k, match in enumerate(state.group_matches)
            ],
            cond_count=len(rows),
            group_count=len(state.group_matches) - 1,
            field_groups=_field_groups(fields),
            column_rows=list(enumerate(state.columns)),
            errors=errors,
            count=count,
            relatives=filters.relative_dates(),
        )
        return self.render_to_response(context)


def _field_groups(fields: list) -> list[tuple[str, list[tuple[str, str]]]]:
    groups: dict[str, list[tuple[str, str]]] = {}
    for f in fields:
        heading = " / ".join(str(r.label or r.key) for r in f.relations)
        groups.setdefault(heading, []).append((f.path, str(f.label)))
    return list(groups.items())


def _row(n: int, cond: editor.Condition, by_path: dict) -> dict[str, Any]:
    resolved = by_path.get(cond.field)
    kind = resolved.type if resolved else None
    ops = filters.operators_for(kind) if kind else []
    op = filters.OPERATORS.get(cond.op) if cond.op in {o.key for o in ops} else (ops[0] if ops else None)
    relative = next((r for r in filters.relative_dates() if r.key == cond.relative), None)
    return {
        "n": n,
        "cond": cond,
        "op": op.key if op else "",
        "ops": [(o.key, o.label) for o in ops],
        "needs": op.value if op else "none",
        "is_date": kind in (FieldType.DATE, FieldType.DATETIME),
        "choices": [(str(k), str(v)) for k, v in resolved.choices] if kind is FieldType.CHOICE and resolved else [],
        "relative": relative,
        "arg_options": relative.options() if relative and relative.options else [],
    }


# --- a list ---


class ListView(_StaffView):
    template_name = "lists/staff/list.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW)
        self.object = _list(request, kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return self.object.name

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        item, subject = self.object, self.subject
        cols = service.columns(subject, item.source, item.columns)
        refused, page, count = "", None, 0
        try:
            found = service.rows(subject, item)
            count = found.count()
            page = Paginator(service.values(found, cols), service.PAGE_SIZE).get_page(self.request.GET.get("p"))
            page.rows = [[service.show(c, v) for c, v in zip(cols, row[1:], strict=True)] for row in page.object_list]
        except ListRefused as error:
            refused = str(error)
        context.update(
            item=item,
            columns=cols,
            hidden_columns=len(item.columns) - len(cols),
            page=page,
            count=count,
            refused=refused,
            can_change=service.may_change(self.request.user, item),
            can_delete=service.may_change(self.request.user, item) and can(subject, DELETE),
            can_export=can(subject, EXPORT) and not refused,
            exports=EXPORT_LABELS,
            can_publish=can(subject, "reports.publish_report") and not refused,  # published by the reports module
            actions=[] if refused else actions.actions_for(subject, item.source),
            source_label=dict(service.sources_for(subject)).get(item.source, item.source),
        )
        return context


def export(request: HttpRequest, pk: int, kind: str) -> HttpResponse:
    subject = _require(request, VIEW, EXPORT)
    item = _list(request, pk)
    try:
        if kind == "csv":
            return service.export_csv(request.user, subject, item)
        if kind == "xlsx":
            return service.export_xlsx(request.user, subject, item)
        if kind in ("json", "ndjson"):
            return service.export_json(request.user, subject, item, kind)
    except ListRefused as error:
        messages.error(request, str(error))
        return redirect("open_ams_lists:list", item.pk)
    raise Http404


@require_POST
def delete(request: HttpRequest, pk: int) -> HttpResponse:
    _require(request, VIEW, DELETE)
    item = _list(request, pk)
    if not service.may_change(request.user, item):
        raise PermissionDenied
    item.delete()
    messages.success(request, _("The list is deleted."))
    return redirect("open_ams_lists:index")


@require_POST
def snapshot(request: HttpRequest, pk: int) -> HttpResponse:
    subject = _require(request, VIEW, CHANGE)
    item = _list(request, pk)
    if not service.may_change(request.user, item) or not item.static:
        raise PermissionDenied
    try:
        count = service.take_snapshot(subject, item)
    except ListRefused as error:
        messages.error(request, str(error))
    else:
        messages.success(request, _("The list now holds the %(count)s rows found today.") % {"count": count})
    return redirect("open_ams_lists:list", item.pk)


class ActionView(_StaffView):
    """A bulk action: its settings, then what it will do and to how many rows, then the staff member confirms."""

    template_name = "lists/staff/action.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW)
        self.object = _list(request, kwargs["pk"])
        self.action = actions.get_action(kwargs["key"])
        if self.action is None or self.action not in actions.actions_for(self.subject, self.object.source):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return str(self.action.label)

    def trail(self) -> list[dict[str, Any]]:
        return [
            *super().trail(),
            {"url": reverse("open_ams_lists:list", args=[self.object.pk]), "label": self.object.name},
        ]

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        return self.render_to_response(self.get_context_data(form=self.action.form(subject=self.subject)))

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = self.action.form(request.POST, subject=self.subject)
        try:
            rows = service.rows(self.subject, self.object)
        except ListRefused as error:
            messages.error(request, str(error))
            return redirect("open_ams_lists:list", self.object.pk)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form))
        count = rows.count()
        if request.POST.get("confirm") != "yes":
            description = self.action.describe(form.cleaned_data, count)
            return self.render_to_response(self.get_context_data(form=form, review=description, count=count))
        try:
            result = actions.run(
                self.action, rows, form.cleaned_data, by=request.user, subject=self.subject, saved_list=self.object
            )
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
            return redirect("open_ams_lists:list", self.object.pk)
        messages.success(request, _("Done: %(changed)s changed.") % {"changed": result.changed})
        return redirect(result.next_url or reverse("open_ams_lists:list", args=[self.object.pk]))

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context.update(item=self.object, action=self.action)
        return context
