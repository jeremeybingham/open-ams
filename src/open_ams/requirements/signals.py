# SPDX-License-Identifier: AGPL-3.0-or-later
"""What makes the engine work a status out again (D-0039, D-0167).

A change to a person's evidence, credentials, memberships or exemptions recalculates that person's statuses in the
same transaction, so a report read straight after sees the new status (and a rolled-back change leaves none). A
change to a rule queues ``tasks.recalculate_rule`` for everyone it may touch. A merge drops the merged person's rows
(the survivor's are worked out again afterwards).
"""

from typing import Any

from django.db import transaction
from django.db.models.signals import m2m_changed, post_delete, post_save
from django.dispatch import receiver

from open_ams.memberships.models import Membership
from open_ams.people.merge import person_merged, person_merging
from open_ams.requirements import engine
from open_ams.requirements.models import (
    Credential,
    Evidence,
    RequirementExemption,
    RequirementRule,
    RequirementStatus,
)


def _person_changed(sender: Any, instance: Any, **kwargs: Any) -> None:
    person_id = getattr(instance, "person_id", None)
    if person_id is not None and not kwargs.get("raw"):
        engine.recalculate_person(person_id)


for model in (Evidence, Credential, Membership, RequirementExemption):
    name = model._meta.label_lower
    post_save.connect(_person_changed, sender=model, dispatch_uid=f"open_ams.requirements.saved.{name}")
    post_delete.connect(_person_changed, sender=model, dispatch_uid=f"open_ams.requirements.deleted.{name}")


def _queue_rule(rule_id: int) -> None:
    from open_ams.requirements.tasks import recalculate_rule

    transaction.on_commit(lambda: recalculate_rule.defer(rule_id=rule_id))


@receiver(post_save, sender=RequirementRule, dispatch_uid="open_ams.requirements.rule_saved")
def _rule_saved(sender: Any, instance: RequirementRule, raw: bool = False, **kwargs: Any) -> None:
    if not raw:
        _queue_rule(instance.pk)


def _rule_links_changed(sender: Any, instance: Any, action: str, **kwargs: Any) -> None:
    if action in ("post_add", "post_remove", "post_clear") and isinstance(instance, RequirementRule):
        _queue_rule(instance.pk)


for through in (
    RequirementRule.membership_types.through,
    RequirementRule.exempt_types.through,
    RequirementRule.evidence_kinds.through,
):
    m2m_changed.connect(_rule_links_changed, sender=through, dispatch_uid=f"open_ams.requirements.{through.__name__}")


@receiver(person_merging, dispatch_uid="open_ams.requirements.merging")
def _merging(sender: Any, survivor: Any, merged: Any, **kwargs: Any) -> None:
    RequirementStatus.objects.filter(person=merged).delete()


@receiver(person_merged, dispatch_uid="open_ams.requirements.merged")
def _merged(sender: Any, survivor: Any, **kwargs: Any) -> None:
    engine.recalculate_person(survivor.pk)
