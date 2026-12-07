# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for the import framework (#184, D-0032, D-0136, D-0202): upload a file, map its columns, test run,
import as a background job, read the report, and the history of past imports.

Every step calls ``open_ams.imports.service``, which checks the permission service and acts as the signed-in staff
member; the screens add no rules of their own. The screens show outcomes and messages by row number, never the
file's cells (a read-only role may view runs); the report download holds the cells and is recorded as an access.
"""

from typing import Any

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from open_ams.imports import registry, service
from open_ams.imports.models import ImportMapping, ImportRun
from open_ams.imports.registry import Action
from open_ams.permissions import Subject, can, scoped, staff

IMPORT, VIEW, SAVE_MAPPING = service.IMPORT, service.VIEW, service.SAVE_MAPPING
Status = ImportRun.Status
MAX_FILE_BYTES = 25 * 1024 * 1024
WORKING = (Status.TESTING, Status.RUNNING)


def _require(request: HttpRequest, *permissions: str) -> Subject:
    subject = staff(request.user)
    if not all(can(subject, p) for p in permissions):
        raise PermissionDenied
    return subject


def _run(subject: Subject, pk: int) -> ImportRun:
    run = scoped(subject, "import_runs", ImportRun.objects.all()).filter(pk=pk).first()
    if run is None:
        raise Http404
    return run


def _problems(error: ValidationError) -> str:
    return " ".join(error.messages)


class _StaffView(WagtailAdminTemplateMixin, TemplateView):
    header_icon = "upload"

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [
            {"url": reverse("wagtailadmin_home"), "label": _("Home")},
            *self.trail(),
            {"url": "", "label": self.get_page_title()},
        ]

    def trail(self) -> list[dict[str, Any]]:
        return [{"url": reverse("open_ams_imports:index"), "label": _("Imports")}]


class RunListView(_StaffView):
    """The history: every import with its state and counts, newest first."""

    template_name = "imports/staff/run_list.html"
    page_title = _("Imports")

    def trail(self) -> list[dict[str, Any]]:
        return []

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        runs = scoped(self.subject, "import_runs", ImportRun.objects.select_related("created_by"))
        page = Paginator(runs.order_by("-created_at", "-pk"), 50).get_page(self.request.GET.get("p"))
        for run in page.object_list:
            run.importer_label = _importer_label(run.importer)
        context.update(page=page, can_import=can(self.subject, IMPORT), error=Action.ERROR)
        return context


def _importer_label(key: str) -> str:
    try:
        return str(registry.importer(key).label)
    except LookupError:
        return key


class UploadForm(forms.Form):
    importer = forms.ChoiceField(label=_("What to import"))
    file = forms.FileField(
        label=_("File"), help_text=_("A CSV file (UTF-8) or an Excel workbook (.xlsx) with the column names in row 1.")
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["importer"].choices = [(i.key, str(i.label)) for i in registry.importers()]

    def clean_file(self) -> Any:
        file = self.cleaned_data["file"]
        if file.size > MAX_FILE_BYTES:
            raise forms.ValidationError(_("The file is larger than 25 MB; split it and import the parts."))
        return file


class UploadView(_StaffView):
    template_name = "imports/staff/upload.html"
    page_title = _("Upload a file")

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, IMPORT)
        self.form = UploadForm(request.POST or None, request.FILES or None)
        return super().dispatch(request, *args, **kwargs)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.form.is_valid():
            file = self.form.cleaned_data["file"]
            try:
                run = service.upload(file, file.name, importer=self.form.cleaned_data["importer"], by=self.subject)
            except ValidationError as error:
                self.form.add_error("file", error)
            else:
                run = service.suggest_mapping(run, by=self.subject)
                if run.columns:
                    messages.success(
                        request,
                        _(
                            "%(mapped)d of %(total)d columns matched a field by name. "
                            "Check the mapping, then run the test."
                        )
                        % {"mapped": len(run.columns), "total": len(run.headers)},
                    )
                else:
                    messages.warning(request, _("No column could be matched by its name; choose the fields below."))
                return redirect("open_ams_imports:run", run.pk)
        return self.render_to_response(self.get_context_data(**kwargs))

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["form"] = self.form
        return context


class MappingForm(forms.Form):
    """One choice per file column, the key rows are matched on, and an optional name to save the mapping under."""

    match_on = forms.ChoiceField(label=_("Match rows to existing records on"), required=False)
    save_as = forms.CharField(
        label=_("Save this mapping as"),
        required=False,
        max_length=200,
        help_text=_("Optional. A saved mapping can be used again for the next file with the same columns."),
    )

    def __init__(self, run: ImportRun, *, can_save: bool, columns: dict[str, str], **kwargs: Any) -> None:
        super().__init__(**kwargs)
        importer = registry.importer(run.importer)
        fields = {f.key: f for f in importer.fields()}
        choices = [("", str(_("(do not import)")))] + [
            (f.key, f"{f.label} *" if f.required else str(f.label)) for f in fields.values()
        ]
        self.columns = {}
        for number, header in enumerate(run.headers):
            name = f"column_{number}"
            self.columns[name] = header
            self.fields[name] = forms.ChoiceField(
                label=header, choices=choices, required=False, initial=columns.get(header, "")
            )
        match = importer.match_keys()
        self.fields["match_on"].choices = [("", str(_("(always add new records)")))] + [
            (key, str(fields[key].label) if key in fields else key) for key in match
        ]
        self.fields["match_on"].initial = run.match_on
        if not can_save:
            del self.fields["save_as"]

    def mapping(self) -> dict[str, str]:
        data = self.cleaned_data
        return {header: data[name] for name, header in self.columns.items() if data.get(name)}

    def column_fields(self) -> list[Any]:
        return [self[name] for name in self.columns]


class StartForm(forms.Form):
    """Start from a ready-made or saved mapping."""

    start = forms.ChoiceField(label=_("Start from a mapping"))

    def __init__(self, run: ImportRun, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        choices = [("suggest", str(_("Match columns by their names")))]
        choices += [(f"ready:{m.key}", str(m.label)) for m in registry.mappings(run.importer)]
        choices += [(f"saved:{m.pk}", m.name) for m in ImportMapping.objects.filter(importer=run.importer)]
        self.fields["start"].choices = choices


class RunView(_StaffView):
    """One import: its state, the mapping form, the test run counts, the button to import and the final counts."""

    template_name = "imports/staff/run.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW)
        self.run = _run(self.subject, kwargs["pk"])
        self.can_import = can(self.subject, IMPORT)
        return super().dispatch(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return f"{_importer_label(self.run.importer)}: {self.run.filename}"

    @property
    def editable(self) -> bool:
        return self.can_import and self.run.status in (Status.UPLOADED, Status.TESTED)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not self.can_import:
            raise PermissionDenied
        action = request.POST.get("action", "")
        try:
            done = {
                "start": self._use_start,
                "save": self._save_mapping,
                "test": self._save_mapping,
                "import": self._import,
            }.get(action, self._unknown)(request, action)
        except ValidationError as error:
            messages.error(request, _problems(error))
            done = None
        if done is not None:
            return done
        return redirect("open_ams_imports:run", self.run.pk)

    def _unknown(self, request: HttpRequest, action: str) -> HttpResponse:
        raise PermissionDenied

    def _use_start(self, request: HttpRequest, action: str) -> HttpResponse | None:
        form = StartForm(self.run, request.POST)
        if not form.is_valid():
            messages.error(request, _("Choose how to start the mapping."))
            return None
        choice = form.cleaned_data["start"]
        if choice == "suggest":
            columns = service.suggest_columns(self.run)
            match_on = service.suggest_match_on(self.run, columns)
            service.set_mapping(self.run, columns=columns, match_on=match_on, by=self.subject)
            if not columns:
                messages.warning(request, _("No column name matches a field; choose the fields below."))
        elif choice.startswith("ready:"):
            service.use_mapping(self.run, choice.removeprefix("ready:"), by=self.subject)
        else:
            saved = ImportMapping.objects.filter(importer=self.run.importer, pk=choice.removeprefix("saved:")).first()
            if saved is None:
                raise Http404
            service.use_mapping(self.run, saved, by=self.subject)
        messages.success(request, _("Mapping filled in. Check it, then run the test."))
        return None

    def _mapping_form(self, data: Any = None) -> MappingForm:
        return MappingForm(
            self.run,
            data=data,
            can_save=can(self.subject, SAVE_MAPPING),
            columns=self.run.columns,
        )

    def _save_mapping(self, request: HttpRequest, action: str) -> HttpResponse | None:
        form = self._mapping_form(request.POST)
        if not form.is_valid():
            self.mapping_form = form
            return self.render_to_response(self.get_context_data())
        run = service.set_mapping(
            self.run, columns=form.mapping(), match_on=form.cleaned_data["match_on"] or None, by=self.subject
        )
        if name := form.cleaned_data.get("save_as", "").strip():
            service.save_mapping(run, name, by=self.subject)
            messages.success(request, _("The mapping is saved."))
        if action == "test":
            service.start_test(run, by=self.subject)
            messages.success(request, _("The test run is queued. Nothing is changed by it."))
        else:
            messages.success(request, _("The mapping is set."))
        return None

    def _import(self, request: HttpRequest, action: str) -> HttpResponse | None:
        service.start_import(self.run, by=self.subject)
        messages.success(request, _("The import is queued."))
        return None

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        run = self.run
        counts = run.counts if run.started_at is not None else run.test_counts
        done = run.rows.exclude(action="").count() if run.status == Status.RUNNING else None
        mapped = bool(run.columns)
        context.update(
            run=run,
            importer_label=_importer_label(run.importer),
            working=run.status in WORKING,
            editable=self.editable,
            can_import=self.can_import,
            mapping_form=getattr(self, "mapping_form", None) or (self._mapping_form() if self.editable else None),
            start_form=StartForm(run) if self.editable else None,
            counts=_count_lines(counts),
            counts_are_test=run.started_at is None,
            progress=done,
            can_start_import=self.can_import and run.status in (Status.TESTED, Status.FAILED) and mapped,
            restart=run.status == Status.FAILED and run.started_at is not None,
            can_test=mapped and run.status == Status.UPLOADED,
            rows_pruned=run.rows_pruned_at is not None,
            error_key=Action.ERROR,
        )
        return context


def _count_lines(counts: dict[str, int]) -> list[tuple[str, int, str]]:
    labels = {
        Action.CREATE: _("Added"),
        Action.UPDATE: _("Updated"),
        Action.UNCHANGED: _("Unchanged"),
        Action.ERROR: _("Refused"),
    }
    lines = [(labels[key], counts.get(key, 0), key) for key in Action.ALL if key in counts]
    if counts.get("duplicates"):
        lines.append((_("Possible duplicates flagged"), counts["duplicates"], "duplicates"))
    return lines


class RowsView(_StaffView):
    """The row-by-row report: outcome and messages for each row number, with a filter on the outcome."""

    template_name = "imports/staff/rows.html"
    page_title = _("Row by row")

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW)
        self.run = _run(self.subject, kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def trail(self) -> list[dict[str, Any]]:
        return [
            {"url": reverse("open_ams_imports:index"), "label": _("Imports")},
            {"url": reverse("open_ams_imports:run", args=[self.run.pk]), "label": self.run.filename},
        ]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        run = self.run
        done = run.started_at is not None
        prefix = "" if done else "test_"
        outcome = self.request.GET.get("outcome", "")
        rows = run.rows.order_by("number")
        if outcome in Action.ALL:
            rows = rows.filter(**{f"{prefix}action": outcome})
        else:
            outcome = ""
        page = Paginator(rows, 100).get_page(self.request.GET.get("p"))
        for row in page.object_list:
            row.shown_action = getattr(row, f"{prefix}action")
            row.shown_messages = getattr(row, f"{prefix}messages")
            row.shown_duplicates = getattr(row, f"{prefix}duplicates")
        context.update(
            run=run,
            page=page,
            outcome=outcome,
            outcomes=[(key, key) for key in Action.ALL],
            is_test=not done,
            rows_pruned=run.rows_pruned_at is not None,
            can_report=can(self.subject, VIEW),
        )
        return context


def report_file(request: HttpRequest, pk: int) -> HttpResponse:
    subject = _require(request, VIEW)
    run = _run(subject, pk)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="import-{run.pk}-report.csv"'
    try:
        service.report(run, response, by=subject)  # type: ignore[arg-type]  # an HttpResponse is a text-writable file
    except ValidationError as error:
        messages.error(request, _problems(error))
        return redirect("open_ams_imports:run", run.pk)
    return response
