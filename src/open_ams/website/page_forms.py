# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page editor's forms for website pages: the heading-order check (#134, ``open_ams.website.headings``).

Publishing (the editor's "Publish" action, scheduled or not) is refused while the page's headings skip a level or
one is empty; saving a draft goes through, with the same problems shown as a warning (``wagtail_hooks``). A page
already published by another way (a workflow approved from the dashboard) is not checked again: the editor is
where headings are written."""

from types import SimpleNamespace

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _
from wagtail.admin.forms import WagtailAdminPageForm
from wagtail.contrib.forms.forms import WagtailAdminFormPageForm

from open_ams.website import headings


class HeadingCheck:
    def clean(self):
        cleaned = super().clean()
        if "action-publish" in self.data:
            found = headings.problems(
                SimpleNamespace(**{k: v for k, v in cleaned.items() if k in headings.STREAM_FIELDS})
            )
            if found:
                raise ValidationError(
                    [_("Fix the headings before publishing (save a draft to keep your changes):"), *found]
                )
        return cleaned


class WebsitePageForm(HeadingCheck, WagtailAdminPageForm):
    pass


class WebsiteFormPageForm(HeadingCheck, WagtailAdminFormPageForm):
    pass
