# SPDX-License-Identifier: AGPL-3.0-or-later
"""Page types (D-0185). Each extends ``website/base.html``; more types and their blocks come in #127."""

from typing import ClassVar

from django.utils.translation import gettext_lazy as _
from wagtail.models import Page


class HomePage(Page):
    """The site's root page: one per site, directly under Wagtail's root."""

    parent_page_types: ClassVar[list[str]] = ["wagtailcore.Page"]
    max_count_per_parent = 1
    template = "website/home_page.html"

    class Meta:
        verbose_name = _("home page")
        verbose_name_plural = _("home pages")
