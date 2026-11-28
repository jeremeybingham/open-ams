# SPDX-License-Identifier: AGPL-3.0-or-later
"""The reports' work queue sources (D-0163, D-0171, D-0173): reports the upgrade check found no longer valid, for
their owners to fix (or anyone who may change reports, for reports whose owner left); published reports that stopped
because their publisher can no longer run them; webhook pushes that failed after every retry."""

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from open_ams.attention import Item, QueueSource, register_source
from open_ams.permissions import Subject
from open_ams.reports.models import DeliveryState, Publication, Report, WebhookDelivery


def _invalid(subject: Subject):
    found = Report.objects.exclude(problem="").order_by("updated_at", "pk")
    if subject.user is not None and not subject.user.is_superuser:
        found = found.filter(owner=subject.user) | found.filter(owner__isnull=True)
    for report in found:
        yield Item(
            key=str(report.pk),
            title=_("Report %(id)s no longer runs") % {"id": report.pk},
            since=report.updated_at,
            url=reverse("open_ams_reports:edit", args=[report.pk]),
            detail=report.problem,
        )


register_source(QueueSource("invalid_reports", _("Reports to fix"), "reports.change_report", _invalid, order=420))


def _stopped(subject: Subject):
    for pub in Publication.objects.filter(stopped_at__isnull=False).order_by("stopped_at", "pk"):
        yield Item(
            key=str(pub.pk),
            title=_("Published report %(key)s stopped") % {"key": pub.key},
            since=pub.stopped_at,
            url=reverse("open_ams_reports:publication", args=[pub.pk]),
            detail=pub.stop_reason,
        )


def _failed_deliveries(subject: Subject):
    found = WebhookDelivery.objects.filter(state=DeliveryState.FAILED).select_related("target__publication")
    for delivery in found.order_by("created_at", "pk"):
        pub = delivery.target.publication
        yield Item(
            key=str(delivery.pk),
            title=_("Webhook push of %(key)s failed") % {"key": pub.key},
            since=delivery.created_at,
            url=reverse("open_ams_reports:publication", args=[pub.pk]),
            detail=delivery.last_error or _("Answer %(status)s") % {"status": delivery.last_status},
        )


register_source(
    QueueSource("stopped_publications", _("Stopped published reports"), "reports.publish_report", _stopped, order=421)
)
register_source(
    QueueSource(
        "failed_report_webhooks", _("Failed webhook pushes"), "reports.publish_report", _failed_deliveries, order=422
    )
)
