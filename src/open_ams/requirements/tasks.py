# SPDX-License-Identifier: AGPL-3.0-or-later
"""The requirements module's background jobs (D-0019, D-0039)."""

from open_ams.jobs import schedule, task
from open_ams.memberships.models import association_today
from open_ams.requirements import consequences, engine
from open_ams.requirements.models import RequirementRule


@task(name="open_ams.requirements.recalculate_rule", lock="open_ams.requirements.recalculate_rule")
def recalculate_rule(rule_id: int) -> None:
    """Work out every person's status for one rule again, after the rule changed."""
    rule = RequirementRule.objects.filter(pk=rule_id).first()
    if rule is not None:
        engine.recalculate_rule(rule)


@schedule("30 0 * * *", name="open_ams.requirements.recalculate_all")
def recalculate_all() -> None:
    """Every night, after the membership moves of the day (00:05): work out every status again, so due becomes
    overdue on the day after the deadline and credentials that expired stop counting; then prepare the sanction
    batches and send the reminders that are due (D-0168), from the statuses just worked out."""
    today = association_today()
    engine.recalculate_all(today)
    consequences.run(today)
