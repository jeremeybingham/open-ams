# SPDX-License-Identifier: AGPL-3.0-or-later
"""The membership status labels (one per fixed state, D-0036) and the starter status change reasons, labelled in the
association's language. Staff may rename them; reasons may also be reordered or retired. ``grace_ended`` is the
reason the grace job uses and stays."""

from django.conf import settings
from django.db import migrations
from django.utils import translation
from django.utils.translation import gettext_lazy as _

STATUSES = (
    ("applied", _("Applied")),
    ("rejected", _("Rejected")),
    ("withdrawn", _("Withdrawn")),
    ("provisional", _("Provisional")),
    ("active", _("Active")),
    ("suspended", _("Suspended")),
    ("lapsed", _("Lapsed")),
    ("terminated", _("Terminated")),
    ("resigned", _("Resigned")),
    ("deceased", _("Deceased")),
)

REASONS = (
    ("approved", _("Application approved")),
    ("not_approved", _("Application not approved")),
    ("withdrawn", _("Application withdrawn")),
    ("conditions_met", _("Conditions met")),
    ("requirement_not_met", _("Requirement not met")),
    ("non_payment", _("Dues not paid")),
    ("sanction", _("Sanction")),
    ("member_request", _("Member's request")),
    ("grace_ended", _("Grace period ended")),
    ("reinstated", _("Reinstated")),
    ("deceased", _("Death")),
    ("correction", _("Correction")),
    ("other", _("Other")),
)


def add(apps, schema_editor):
    StatusLabel = apps.get_model("memberships", "StatusLabel")
    StatusReason = apps.get_model("memberships", "StatusReason")
    with translation.override(settings.LANGUAGE_CODE):
        for status, label in STATUSES:
            StatusLabel.objects.get_or_create(status=status, defaults={"label": str(label)})
        for order, (code, label) in enumerate(REASONS):
            StatusReason.objects.get_or_create(code=code, defaults={"label": str(label), "order": order})


class Migration(migrations.Migration):
    dependencies = [("memberships", "0002_lifecycle")]

    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
