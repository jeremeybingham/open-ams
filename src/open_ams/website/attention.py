# SPDX-License-Identifier: AGPL-3.0-or-later
"""The website's work queue source (#131, D-0163): form submissions not yet marked done. The title names the form,
never the sender; the item links to the form's submissions. Done items are left out here, before the queue's own
limit, so a busy form's handled submissions never hide new ones."""

from django.db.models import CharField
from django.db.models.functions import Cast
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from wagtail.contrib.forms.models import FormSubmission

from open_ams.attention import Item, QueueSource, register_source
from open_ams.attention.models import ItemState
from open_ams.permissions import Subject

KIND = "website_form_submissions"


def _submissions(subject: Subject):
    from open_ams.website.models import FormPage

    done = ItemState.objects.filter(kind=KIND, done_at__isnull=False).values("key")
    submissions = (
        FormSubmission.objects.filter(page__in=FormPage.objects.all())
        .annotate(key=Cast("pk", CharField()))
        .exclude(key__in=done)
        .select_related("page")
        .order_by("submit_time", "pk")
    )
    for submission in submissions:
        yield Item(
            key=str(submission.pk),
            title=_("Form submission: %(form)s") % {"form": submission.page.title},
            since=submission.submit_time,
            url=reverse("wagtailforms:list_submissions", args=[submission.page_id]),
        )


register_source(
    QueueSource(KIND, _("Website form submissions"), "website.view_form_submissions", _submissions, order=500)
)
