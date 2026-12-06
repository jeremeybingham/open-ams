# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for reports (D-0138, D-0171): reports by folder with favourites first, the editor with its field tree
and live preview, a report's result with parameters and drill-down, background runs, exports, copies and favourites.
Every check goes through the permission service; what a report shows is always the reader's (``service``)."""

import json
from typing import Any
from urllib.parse import urlencode

from django import forms
from django.contrib import messages
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from open_ams.lists import service as lists
from open_ams.lists.models import Folder, Kind, SavedList, SavedListRow, Sharing
from open_ams.lists.views import _field_groups, _row
from open_ams.memberships.models import association_today
from open_ams.permissions import Subject, can, staff
from open_ams.reporting import CatalogueError, FieldType, catalogue, filters
from open_ams.reports import definition as spec
from open_ams.reports import editor, engine, service
from open_ams.reports.models import Output, Report, ReportRun, RunState
from open_ams.reports.service import ADD, CHANGE, DELETE, EXPORT, VIEW, ReportRefused

EXPORTS = (Output.CSV, Output.XLSX, Output.PDF, Output.JSON, Output.NDJSON)
EXPORT_LABELS = [(kind.value, kind.label) for kind in EXPORTS]  # the Export menu (#159)
PREVIEW_ROWS = 20
TREE_DEPTH = 2


def _require(request: HttpRequest, *permissions: str) -> Subject:
    subject = staff(request.user)
    if not all(can(subject, p) for p in permissions):
        raise PermissionDenied
    return subject


def _report(request: HttpRequest, pk: int) -> Report:
    found = service.visible_reports(request.user).filter(pk=pk).first()
    if found is None:
        raise Http404
    return found


def _parameters(request: HttpRequest, report: Report) -> dict[str, Any]:
    """The parameter values in the query string (``param-KEY``), as the editor would hold them."""
    found: dict[str, Any] = {}
    for param in report.definition.get("parameters", []):
        values = [v for v in request.GET.getlist(f"param-{param['key']}") if v.strip()]
        if not values:
            continue
        if param.get("many"):
            found[param["key"]] = [p.strip() for v in values for p in v.split(",") if p.strip()]
        else:
            found[param["key"]] = values[0].strip()
    return found


def _query(parameters: dict[str, Any], **extra: Any) -> str:
    pairs = []
    for key, value in parameters.items():
        for item in value if isinstance(value, list) else [value]:
            pairs.append((f"param-{key}", item))
    pairs += [(k, v) for k, v in extra.items() if v not in (None, "")]
    return urlencode(pairs)


class _StaffView(WagtailAdminTemplateMixin, TemplateView):
    header_icon = "table"

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [
            {"url": reverse("wagtailadmin_home"), "label": gettext_lazy("Home")},
            *self.trail(),
            {"url": "", "label": self.get_page_title()},
        ]

    def trail(self) -> list[dict[str, Any]]:
        return [{"url": reverse("open_ams_reports:index"), "label": gettext_lazy("Reports")}]


class IndexView(_StaffView):
    template_name = "reports/staff/index.html"
    page_title = gettext_lazy("Reports")

    def trail(self) -> list[dict[str, Any]]:
        return []

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        user = self.request.user
        favourites = service.favourite_ids(user)
        folders: dict[str, list[Report]] = {}
        starred = []
        for item in service.visible_reports(user).order_by("folder__name", "name", "pk"):
            item.is_favourite = item.pk in favourites
            if item.is_favourite:
                starred.append(item)
            folders.setdefault(item.folder.name if item.folder else "", []).append(item)
        context.update(
            favourites=starred,
            folders=sorted(folders.items()),
            runs=service.visible_runs(user)[:10],
            can_add=can(self.subject, ADD),
            can_publish=can(self.subject, "reports.publish_report"),
        )
        return context


# --- the editor ---


class ReportForm(forms.Form):
    name = forms.CharField(label=gettext_lazy("Name"), max_length=200)
    description = forms.CharField(
        label=gettext_lazy("Description"), widget=forms.Textarea(attrs={"rows": 2}), required=False
    )
    sharing = forms.ChoiceField(label=gettext_lazy("Shared with"), choices=Sharing.choices, widget=forms.RadioSelect)
    roles = forms.ModelMultipleChoiceField(
        label=gettext_lazy("Roles"), queryset=Group.objects.order_by("name"), required=False,
        widget=forms.CheckboxSelectMultiple,
    )  # fmt: skip
    folder = forms.ModelChoiceField(label=gettext_lazy("Folder"), queryset=Folder.objects.all(), required=False)
    new_folder = forms.CharField(label=gettext_lazy("Or a new folder"), max_length=100, required=False)

    def clean(self) -> dict:
        data = super().clean()
        if data.get("sharing") == Sharing.ROLES and not data.get("roles"):
            raise ValidationError(_("Choose the roles the report is shared with."))
        return data


class EditView(_StaffView):
    """Make a report, or change one of your own. Buttons draw the page again; "Save" saves."""

    template_name = "reports/staff/edit.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW, ADD if "pk" not in kwargs else CHANGE)
        self.object = None
        if "pk" in kwargs:
            self.object = _report(request, kwargs["pk"])
            if not service.may_change(request.user, self.object):
                raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return self.object.name if self.object else _("New report")

    def trail(self) -> list[dict[str, Any]]:
        trail = super().trail()
        if self.object:
            trail.append({"url": reverse("open_ams_reports:report", args=[self.object.pk]), "label": self.object.name})
        return trail

    def _initial(self) -> dict[str, Any]:
        if self.object is None:
            return {"sharing": Sharing.PRIVATE}
        o = self.object
        return {"name": o.name, "description": o.description, "sharing": o.sharing, "roles": list(o.roles.all()),
                "folder": o.folder}  # fmt: skip

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = ReportForm(initial=self._initial())
        if self.object is not None:
            stored = self.object.definition
            try:
                normalized = spec.normalize(stored)
            except spec.DefinitionError:
                normalized = None
            if normalized is not None:
                return self.render(form, normalized["source"], editor.from_definition(normalized))
            source = stored.get("source", "people") if isinstance(stored, dict) else "people"
            return self.render(form, source, editor.State(), errors=[self.object.problem])
        source = request.GET.get("source", "people")
        if source not in dict(lists.sources_for(self.subject)):
            source = "people"
        state = editor.State()
        state.filter.columns, state.labels = (["name"], [""]) if source == "people" else ([], [])
        return self.render(form, source, state)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = ReportForm(request.POST)
        source = _source(self.subject, request, self.object)
        state = _state(request, source)
        button = request.POST.get("do", "")
        editor.apply_button(state, button, source)
        if button != "save" or not form.is_valid():
            return self.render(form, source, state, preview=button == "refresh")
        try:
            definition = service.check(self.subject, editor.definition(state, source))
        except ValidationError as error:
            return self.render(form, source, state, errors=error.messages)
        saved = self._save(form.cleaned_data, definition)
        messages.success(request, _("The report is saved."))
        return redirect("open_ams_reports:report", saved.pk)

    def _save(self, data: dict, definition: dict) -> Report:
        with transaction.atomic():
            folder = data["folder"]
            if data["new_folder"].strip():
                folder, _made = Folder.objects.get_or_create(name=data["new_folder"].strip())
            item = self.object or Report(owner=self.request.user)
            item.name, item.description, item.folder = data["name"], data["description"], folder
            item.sharing, item.definition, item.problem = data["sharing"], definition, ""
            item.save()
            item.roles.set(data["roles"] if data["sharing"] == Sharing.ROLES else [])
        return item

    def render(
        self, form: ReportForm, source: str, state: editor.State, *, preview: bool = False, errors: list[str] = ()
    ) -> HttpResponse:
        context = self.get_context_data(form=form, errors=[e for e in errors if e])
        context.update(editor_context(self.request, self.subject, source, state))
        if preview:
            context["preview"] = preview_context(self.request, source, state)
        return self.render_to_response(context)


def _source(subject: Subject, request: HttpRequest, report: Report | None) -> str:
    source = request.POST.get("source", "")
    if source not in dict(lists.sources_for(subject)):
        stored = report.definition if report and isinstance(report.definition, dict) else {}
        source = stored.get("source", "people")
    return source


def _state(request: HttpRequest, source: str) -> editor.State:
    state = editor.from_post(request.POST, source)
    if request.POST.get("previous_source", source) != source:  # a new kind of row: the old fields mean nothing there
        state = editor.State(shape=state.shape)
    return state


def editor_context(request: HttpRequest, subject: Subject, source: str, state: editor.State) -> dict[str, Any]:
    fields = lists.field_paths(subject, source, depth=TREE_DEPTH)
    by_path = {f.path: f for f in fields}
    rows = [_row(n, c, by_path) for n, c in enumerate(state.filter.conditions)]
    as_of_possible = bool(spec.dated_fields(catalogue, source)[0])
    as_of_set = bool(state.as_of or state.as_of_relative or state.as_of_param)
    tree: dict[str, list[dict]] = {}
    for f in fields:
        heading = " / ".join(str(r.label or r.key) for r in f.relations)
        tree.setdefault(heading, []).append({
            "path": f.path,
            "label": str(f.label),
            "groupable": f.type in spec.DATES or f.field.groupable or f.type in (FieldType.CHOICE, FieldType.BOOLEAN),
            "summable": f.type in spec.NUMBERS,
            "current_only": as_of_set and not f.field.dated,
        })  # fmt: skip
    sort_keys = (
        [(f"column:{i}", _field_label(by_path, p)) for i, p in enumerate(state.filter.columns)]
        if state.shape == "list"
        else [(f"group:{i}", _field_label(by_path, g.field)) for i, g in enumerate(state.groups)]
        + [(f"summary:{i}", s.label or str(spec.FUNCTIONS.get(s.fn, s).label if s.fn in spec.FUNCTIONS else s.fn))
           for i, s in enumerate(state.summaries)]
    )  # fmt: skip
    saved_lists = lists.visible_lists(request.user).filter(source=source).order_by("name")
    return {
        "source": source,
        "sources": lists.sources_for(subject),
        "state": state,
        "sections": [
            {"k": k, "match": match, "rows": [r for r in rows if r["cond"].group == k]}
            for k, match in enumerate(state.filter.group_matches)
        ],
        "cond_count": len(rows),
        "group_count": len(state.filter.group_matches) - 1,
        "field_groups": _field_groups(fields),
        "tree": list(tree.items()),
        "column_rows": [
            (n, path, state.labels[n] if n < len(state.labels) else "") for n, path in enumerate(state.filter.columns)
        ],
        "group_rows": list(enumerate(state.groups)),
        "summary_rows": list(enumerate(state.summaries)),
        "sort_rows": list(enumerate(state.sort)),
        "param_rows": list(enumerate(state.parameters)),
        "params": [p.key for p in state.parameters if p.key],
        "sort_keys": sort_keys,
        "groupings": list(spec.GROUPINGS.items()),
        "functions": [(f.key, f.label) for f in spec.FUNCTIONS.values()],
        "relatives": filters.relative_dates(),
        "as_of_possible": as_of_possible,
        "saved_lists": saved_lists,
        "max_groups": spec.MAX_GROUPS,
    }


def _field_label(by_path: dict, path: str) -> str:
    resolved = by_path.get(path)
    return engine._label(resolved) if resolved else path


def preview_context(request: HttpRequest, source: str, state: editor.State) -> dict[str, Any]:
    """The first rows of what the definition in the editor makes, or why it makes nothing yet."""
    try:
        definition = spec.normalize(editor.definition(state, source))
        definition["limit"] = min(definition["limit"] or PREVIEW_ROWS, PREVIEW_ROWS)
        outcome = service.run(request.user, definition, background_ok=False, log_run=False)
    except spec.DefinitionError as error:
        return {"problem": str(error)}
    except ReportRefused as error:
        return {"problem": str(error)}
    except engine.TimedOut:
        return {"problem": _("The preview took too long; narrow the filter.")}
    result = outcome.result
    return {"result": result, "rows": service.table(result), "headers": result.headers}


@require_POST
def preview(request: HttpRequest) -> HttpResponse:
    """The live preview (htmx): the editor's form posted as it changes."""
    subject = _require(request, VIEW)
    source = _source(subject, request, None)
    state = _state(request, source)
    return TemplateResponse(
        request, "reports/staff/_preview.html", {"preview": preview_context(request, source, state)}
    )


# --- a report ---


class ReportView(_StaffView):
    """A report's result on screen. With parameters, their form comes first; the report runs with the defaults."""

    template_name = "reports/staff/report.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW)
        self.object = _report(request, kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return self.object.name

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        item = self.object
        parameters = _parameters(request, item)
        context: dict[str, Any] = {"refused": "", "result": None, "queued": None}
        if item.problem:
            context["refused"] = item.problem
        else:
            try:
                outcome = service.run(request.user, item.definition, parameters, report=item)
            except ReportRefused as error:
                context["refused"] = str(error)
            else:
                if outcome.result is None:
                    messages.info(
                        request,
                        _("This report is big, so it runs in the background. You get a message when it is ready."),
                    )
                    return redirect("open_ams_reports:run", outcome.run.pk)
                context.update(result_context(request, outcome.result, outcome.run))
                context["hidden_columns"] = outcome.prepared.hidden_columns if outcome.prepared else 0
        return self.render_to_response(self.get_context_data(**context, parameters=parameters))

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        item, user = self.object, self.request.user
        parameters = kwargs.get("parameters", {})
        context.update(
            item=item,
            param_fields=[
                {
                    "key": p["key"],
                    "label": p["label"],
                    "value": _text(parameters.get(p["key"], p["default"])),
                    "is_date": not p["field"] or _is_date(item.definition["source"], p["field"]),
                }
                for p in item.definition.get("parameters", [])
            ],
            query=_query(parameters),
            is_favourite=item.pk in service.favourite_ids(user),
            can_change=service.may_change(user, item),
            can_copy=can(self.subject, ADD),
            can_delete=service.may_change(user, item) and can(self.subject, DELETE),
            can_export=can(self.subject, EXPORT) and not context.get("refused"),
            can_publish=can(self.subject, "reports.publish_report") and not context.get("refused"),
            exports=EXPORT_LABELS,
            copy_first=item.is_standard and can(self.subject, ADD) and not service.may_change(user, item),
            drill_url=reverse("open_ams_reports:drill", args=[item.pk]),
        )
        return context


def _text(value: Any) -> str:
    return editor._text(value)


def _is_date(source: str, path: str) -> bool:
    try:
        return catalogue.resolve(source, path).type in spec.DATES
    except CatalogueError:  # a field gone after an upgrade: show a text box
        return False


def result_context(request: HttpRequest, result: engine.Result, run: ReportRun) -> dict[str, Any]:
    page = Paginator(result.rows, service.PAGE_SIZE).get_page(request.GET.get("p"))
    return {
        "result": result,
        "run": run,
        "headers": result.headers,
        "page": page,
        "rows": service.table(result, list(page.object_list)),
    }


def export(request: HttpRequest, pk: int, kind: str) -> HttpResponse:
    _require(request, VIEW, EXPORT)
    item = _report(request, pk)
    if kind not in EXPORTS or item.problem:
        raise Http404
    parameters = _parameters(request, item)
    try:
        outcome = service.run(request.user, item.definition, parameters, report=item, output=kind)
    except ReportRefused as error:
        messages.error(request, str(error))
        return redirect(reverse("open_ams_reports:report", args=[item.pk]) + "?" + _query(parameters))
    if outcome.result is None:
        messages.info(
            request, _("This report is big, so it runs in the background. You get a message when it is ready.")
        )
        return redirect("open_ams_reports:run", outcome.run.pk)
    return service.export(request.user, item, outcome.run, outcome.result, kind)


class DrillView(_StaffView):
    """The rows behind one number of a summary report (or behind a whole report), with the report's columns."""

    template_name = "reports/staff/drill.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW)
        self.object = _report(request, kwargs["pk"])
        if self.object.problem:
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return _("Rows behind the number")

    def trail(self) -> list[dict[str, Any]]:
        return [
            *super().trail(),
            {"url": reverse("open_ams_reports:report", args=[self.object.pk]), "label": self.object.name},
        ]

    def _rows(self, data: Any) -> tuple[Any, list[lists.Column], list[Any], dict]:
        parameters = _parameters(self.request, self.object)
        try:
            values = json.loads(data.get("d") or "[]")
        except ValueError:
            values = None
        if not isinstance(values, list):
            raise Http404
        prepared = engine.prepare(self.subject, self.object.definition, parameters, today=association_today())
        return engine.drill_rows(prepared, values), engine.drill_columns(prepared), values, parameters

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        refused, page, count, cols, values, parameters = "", None, 0, [], [], {}
        try:
            found, cols, values, parameters = self._rows(request.GET)
            count = found.count()
            page = Paginator(lists.values(found, cols), lists.PAGE_SIZE).get_page(request.GET.get("p"))
            page.rows = [[lists.show(c, v) for c, v in zip(cols, row[1:], strict=True)] for row in page.object_list]
        except ReportRefused as error:
            refused = str(error)
        groups = self.object.definition.get("groups", [])
        where = []
        for group, value in zip(groups, values, strict=False):
            resolved = catalogue.resolve(self.object.definition["source"], group["field"])
            header = engine._group_header(resolved, group["by"])
            where.append((header.label, engine.show(header, value) or _("(none)")))
        context = self.get_context_data(
            item=self.object, refused=refused, page=page, count=count, columns=cols, where=where,
            d=json.dumps(values), query=_query(parameters, d=json.dumps(values)),
            can_save=can(self.subject, "lists.add_savedlist") and not refused,
        )  # fmt: skip
        return self.render_to_response(context)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        """Keep the rows as a static saved list of your own."""
        if not can(self.subject, "lists.add_savedlist"):
            raise PermissionDenied
        try:
            found, cols, _values, _parameters = self._rows(request.POST)
        except ReportRefused as error:
            messages.error(request, str(error))
            return redirect("open_ams_reports:report", self.object.pk)
        definition = self.object.definition
        with transaction.atomic():
            saved = SavedList.objects.create(
                name=(request.POST.get("name") or "").strip()[:200]
                or _("Rows from %(report)s") % {"report": self.object.name},
                source=definition["source"], kind=Kind.STATIC, owner=request.user, sharing=Sharing.PRIVATE,
                definition={"version": filters.VERSION, "filter": {"all": []}}, columns=[c.path for c in cols],
            )  # fmt: skip
            pks = list(found.values_list("pk", flat=True))
            SavedListRow.objects.bulk_create([SavedListRow(saved_list=saved, row_pk=pk) for pk in pks])
            saved.snapshot_at = timezone.now()
            saved.save(update_fields=["snapshot_at"])
        messages.success(request, _("The %(count)s rows are kept in a new saved list.") % {"count": len(pks)})
        return redirect("open_ams_lists:list", saved.pk)


# --- background runs ---


def _run(request: HttpRequest, pk: int) -> ReportRun:
    found = service.visible_runs(request.user).filter(pk=pk).first()
    if found is None:
        raise Http404
    return found


class RunView(_StaffView):
    """A background run: waiting, failed, or its kept result."""

    template_name = "reports/staff/run.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW)
        self.object = _run(request, kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return self.object.report.name if self.object.report else _("Report run")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        item = self.object
        result = service.stored_result(item)
        context.update(
            item=item,
            gone=item.state == RunState.DONE and result is None,
            can_export=can(self.subject, EXPORT),
            exports=EXPORT_LABELS,
        )
        if result is not None:
            context.update(result_context(self.request, result, item))
        return context


def run_export(request: HttpRequest, pk: int, kind: str) -> HttpResponse:
    _require(request, VIEW, EXPORT)
    item = _run(request, pk)
    result = service.stored_result(item)
    if result is None or kind not in EXPORTS:
        raise Http404
    return service.export(request.user, item.report, item, result, kind)


# --- copies, favourites, deleting ---


@require_POST
def copy(request: HttpRequest, pk: int) -> HttpResponse:
    _require(request, VIEW, ADD)
    made = service.copy(request.user, _report(request, pk))
    messages.success(request, _("This is your copy; change it as you like."))
    return redirect("open_ams_reports:edit", made.pk)


@require_POST
def favourite(request: HttpRequest, pk: int) -> HttpResponse:
    _require(request, VIEW)
    item = _report(request, pk)
    service.toggle_favourite(request.user, item)
    if request.POST.get("next") == "index":
        return redirect("open_ams_reports:index")
    return redirect("open_ams_reports:report", item.pk)


@require_POST
def delete(request: HttpRequest, pk: int) -> HttpResponse:
    _require(request, VIEW, DELETE)
    item = _report(request, pk)
    if not service.may_change(request.user, item):
        raise PermissionDenied
    item.delete()
    messages.success(request, _("The report is deleted."))
    return redirect("open_ams_reports:index")
