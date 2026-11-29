# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prune website form submissions (#131): each form keeps its submissions for its own number of days."""

import datetime

from django.utils import timezone
from wagtail.contrib.forms.models import FormSubmission

from open_ams.jobs import register_pruner


@register_pruner("website form submissions")
def prune_form_submissions() -> int:
    from open_ams.website.models import FormPage

    now = timezone.now()
    pruned = 0
    for page_id, days in FormPage.objects.values_list("pk", "retention_days"):
        cutoff = now - datetime.timedelta(days=days)
        pruned += FormSubmission.objects.filter(page_id=page_id, submit_time__lt=cutoff).delete()[0]
    return pruned
