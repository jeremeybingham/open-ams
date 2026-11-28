# SPDX-License-Identifier: AGPL-3.0-or-later
"""The reports module's background jobs and retention steps (D-0019, D-0108, D-0171, D-0173)."""

from open_ams.jobs import register_pruner, schedule, task
from open_ams.reports import publishing, service, webhooks


@task(name="open_ams.reports.run_report")
def run_report(run_id: int) -> None:
    service.run_in_background(run_id)


@task(name="open_ams.reports.run_published")
def run_published(run_id: int) -> None:
    publishing.run_in_background(run_id)


@task(name="open_ams.reports.deliver_webhook")
def deliver_webhook(delivery_id: int) -> None:
    webhooks.deliver(delivery_id)


@schedule("* * * * *", name="open_ams.reports.retry_webhooks")
def retry_webhooks() -> None:
    """Every minute: the webhook deliveries whose next try is due."""
    for pk in webhooks.due():
        webhooks.deliver(pk)


@register_pruner("report results")
def prune_report_results() -> int:
    return service.prune_results()


@register_pruner("published report runs")
def prune_published_runs() -> int:
    return publishing.prune()


@task(name="open_ams.reports.refresh_reporting_views")
def refresh_reporting_views() -> None:
    """Rebuild the reporting views for outside tools, after a role they are built for changed (D-0176)."""
    from open_ams.reports import outside

    outside.refresh_all()


@schedule("20 3 * * *", name="open_ams.reports.refresh_reporting_views_nightly")
def refresh_reporting_views_nightly() -> None:
    """Every night: rebuild the reporting views, so nothing a role lost stays in them for long (D-0176)."""
    from open_ams.reports import outside

    outside.refresh_all()
