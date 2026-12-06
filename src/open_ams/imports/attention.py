# SPDX-License-Identifier: AGPL-3.0-or-later
"""The imports' work queue source (D-0069, D-0032): imports whose job failed, and finished imports with rows the
import refused. Each links to the import's screen (#184), where staff read the report; they clear it with "done"."""

from django.db.models import Q
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from open_ams.attention import Item, QueueSource, register_source
from open_ams.imports.models import ImportRun
from open_ams.imports.registry import Action
from open_ams.permissions import Subject, scoped


def _runs(subject: Subject):
    failing = Q(status=ImportRun.Status.FAILED) | Q(
        status=ImportRun.Status.FINISHED, **{f"counts__{Action.ERROR}__gt": 0}
    )
    for run in scoped(subject, "import_runs", ImportRun.objects.filter(failing)).order_by("created_at", "pk"):
        if run.status == ImportRun.Status.FAILED:
            title = _("Import %(id)s failed") % {"id": run.pk}
            detail = run.error
        else:
            title = _("Import %(id)s refused %(count)s rows") % {"id": run.pk, "count": run.counts.get(Action.ERROR)}
            detail = ""
        yield Item(
            key=str(run.pk),
            title=title,
            since=run.finished_at or run.started_at or run.created_at,
            detail=f"{run.importer}: {detail}" if detail else run.importer,
            url=reverse("open_ams_imports:run", args=[run.pk]),
        )


register_source(QueueSource("import_errors", _("Import errors"), "imports.view_importrun", _runs, order=300))
