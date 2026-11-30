# SPDX-License-Identifier: AGPL-3.0-or-later
"""The blocks editors build page bodies from (D-0185, D-0186).

Rich text (no images or embeds inside it: those are blocks of their own, so alt text and the embed checks always
apply), an image with required alt text, a call to action, a video embed from the allowed providers, a people list
from a public group and a published report. The last two read through the permission service as a website visitor
(``visitor()``): a group's people list shows names and positions only, of current terms in a public group; a
published report shows only when none of its fields holds personal data, the same rule as secret URLs (D-0081).
"""

import logging
from typing import Any

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.utils import formats
from django.utils.translation import gettext_lazy as _
from wagtail import blocks
from wagtail.embeds.blocks import EmbedBlock
from wagtail.embeds.embeds import get_embed
from wagtail.embeds.exceptions import EmbedException
from wagtail.images.blocks import ImageChooserBlock

from open_ams.website import embeds

log = logging.getLogger(__name__)

RICH_TEXT_FEATURES = ["h2", "h3", "h4", "bold", "italic", "ol", "ul", "hr", "link", "document-link"]
REPORT_CACHE_SECONDS = 24 * 60 * 60  # a stored run never changes, so its rendered rows can stay a day


# --- choices read when the editor opens the form ---


def public_groups() -> list[tuple[str, str]]:
    """Groups a visitor may see (the permission service's visitor scope), as choices."""
    from open_ams.permissions import scoped, visitor

    return [(str(uuid), name) for uuid, name in scoped(visitor(), "groups").values_list("uuid", "name")]


def public_reports() -> list[tuple[str, str]]:
    """Published reports without personal data, as choices."""
    from open_ams.reports.models import Publication
    from open_ams.reports.publishing import may_have_secret

    found = Publication.objects.select_related("report", "saved_list").filter(stopped_at__isnull=True)
    return [(pub.key, f"{pub.name} ({pub.key})") for pub in found if may_have_secret(pub)]


# --- links ---


class LinkValue(blocks.StructValue):
    @property
    def href(self) -> str:
        page = self.get("page")
        return page.url if page else (self.get("url") or "")

    @property
    def text(self) -> str:
        page = self.get("page")
        return self.get("label") or (page.title if page else self.get("url") or "")


class LinkBlock(blocks.StructBlock):
    """A link to a page of the site or to an address; the text defaults to the page's title."""

    label = blocks.CharBlock(label=_("text"), required=False, max_length=80)
    page = blocks.PageChooserBlock(label=_("page"), required=False)
    url = blocks.URLBlock(label=_("or address"), required=False)

    class Meta:
        value_class = LinkValue
        icon = "link"
        label = _("Link")

    def clean(self, value):
        value = super().clean(value)
        if bool(value.get("page")) == bool(value.get("url")):
            raise blocks.StructBlockValidationError(
                block_errors={"page": ValidationError(_("Choose a page or give an address, not both."))}
            )
        if value.get("url") and not value.get("label"):
            raise blocks.StructBlockValidationError(
                block_errors={"label": ValidationError(_("A link to an address needs its text."))}
            )
        return value


# --- body blocks ---


class ImageBlock(blocks.StructBlock):
    """An image with its alt text, required unless the editor marks the image decorative (#134): a decorative
    image gets an empty ``alt`` so screen readers pass over it."""

    image = ImageChooserBlock(label=_("image"))
    alt = blocks.CharBlock(
        label=_("alt text"),
        required=False,
        max_length=250,
        help_text=_("What the image shows, for people who cannot see it."),
    )
    decorative = blocks.BooleanBlock(
        label=_("decorative"),
        required=False,
        help_text=_("Only for an image that adds nothing to the text (a border, a mood picture): it gets no alt text."),
    )
    caption = blocks.CharBlock(label=_("caption"), required=False, max_length=250)

    class Meta:
        icon = "image"
        label = _("Image")
        template = "website/blocks/image.html"

    def clean(self, value):
        value = super().clean(value)
        if value.get("decorative"):
            value["alt"] = ""
        elif not (value.get("alt") or "").strip():
            raise blocks.StructBlockValidationError(
                block_errors={"alt": ValidationError(_("Give the alt text, or mark the image decorative."))}
            )
        return value


class CallToActionBlock(blocks.StructBlock):
    heading = blocks.CharBlock(label=_("heading"), max_length=120)
    text = blocks.TextBlock(label=_("text"), required=False, max_length=500)
    link = LinkBlock(label=_("button"))

    class Meta:
        icon = "pick"
        label = _("Call to action")
        template = "website/blocks/call_to_action.html"


class VideoBlock(blocks.StructBlock):
    video = EmbedBlock(label=_("video address"), help_text=_("A YouTube or Vimeo address."))
    title = blocks.CharBlock(
        label=_("title"), max_length=150, help_text=_("Names the video for people using a screen reader.")
    )
    caption = blocks.CharBlock(label=_("caption"), required=False, max_length=250)

    class Meta:
        icon = "media"
        label = _("Video")
        template = "website/blocks/video.html"

    def clean(self, value):
        value = super().clean(value)
        if value.get("video") and _player(value["video"].url) is None:
            raise blocks.StructBlockValidationError(
                block_errors={"video": ValidationError(_("Only YouTube and Vimeo videos can be shown."))}
            )
        return value

    def get_context(self, value, parent_context=None):
        context = super().get_context(value, parent_context)
        context["player"] = _player(value["video"].url) if value.get("video") else None
        return context


def _player(url: str) -> str | None:
    try:
        return embeds.player_url(get_embed(url).html)
    except EmbedException:
        return None


class PeopleBlock(blocks.StructBlock):
    heading = blocks.CharBlock(label=_("heading"), required=False, max_length=120)
    group = blocks.ChoiceBlock(
        label=_("group"),
        choices=public_groups,
        help_text=_("Only groups shown to the public can be listed; the list shows names and positions."),
    )

    class Meta:
        icon = "group"
        label = _("People in a group")
        template = "website/blocks/people.html"

    def get_context(self, value, parent_context=None):
        context = super().get_context(value, parent_context)
        request = (parent_context or {}).get("request")
        context["people"] = roster(value.get("group"), getattr(request, "user", None))
        return context


def roster(group_uuid: str | None, user: Any = None) -> list[dict] | None:
    """The current terms of a public group as ``{"name", "position"}``, read as a website visitor; ``None`` when the
    group is not (or no longer) public or a visitor may not see names."""
    from open_ams.permissions import scoped, visible_paths, visitor
    from open_ams.reporting import catalogue

    if not group_uuid:
        return None
    subject = visitor(user)
    group = scoped(subject, "groups").filter(uuid=group_uuid).first()
    paths = ["person.name", "position"]
    if group is None or visible_paths(subject, "group_memberships", paths) != paths:
        return None
    name, position = (catalogue.resolve("group_memberships", path).expression() for path in paths)
    rows = (
        scoped(subject, "group_memberships")
        .filter(group=group)
        .annotate(shown_name=name, shown_position=position)
        .order_by("position__order", "shown_name", "pk")
        .values_list("shown_name", "shown_position")
    )
    return [{"name": n, "position": p} for n, p in rows]


class ReportBlock(blocks.StructBlock):
    heading = blocks.CharBlock(label=_("heading"), required=False, max_length=120)
    publication = blocks.ChoiceBlock(
        label=_("published report"),
        choices=public_reports,
        help_text=_("Only published reports whose fields hold no personal data can be shown on the website."),
    )
    max_rows = blocks.IntegerBlock(label=_("most rows shown"), default=50, min_value=1, max_value=500)

    class Meta:
        icon = "table"
        label = _("Published report")
        template = "website/blocks/report.html"

    def get_context(self, value, parent_context=None):
        context = super().get_context(value, parent_context)
        context["table"] = report_table(value.get("publication"), value.get("max_rows") or 50)
        return context


def report_table(key: str | None, max_rows: int) -> dict | None:
    """The newest run of a published report as a table for the page, or ``None`` when there is nothing to show: no
    such publication, it holds personal data, it stopped, or it has never run (a run is then started)."""
    from open_ams.reports.models import Publication
    from open_ams.reports.publishing import BadParameters, Stopped, latest_for_website, may_have_secret, stored

    if not key:
        return None
    pub = Publication.objects.select_related("report", "saved_list", "publisher").filter(key=key).first()
    if pub is None or not may_have_secret(pub):
        return None
    try:
        run = latest_for_website(pub)
    except Stopped, BadParameters:
        return None
    if run is None:
        return None
    cache_key = f"website:report:{run.uuid.hex}:{max_rows}"
    table = cache.get(cache_key)
    if table is None:
        result = stored(run)
        if result is None:
            return None
        table = {
            "headers": [h.label for h in result.headers],
            "rows": [
                {
                    "kind": row.kind,
                    "cells": [
                        {"text": _shown(h, v), "number": h.number}
                        for h, v in zip(result.headers, result.values(row), strict=True)
                    ],
                }
                for row in result.rows[:max_rows]
            ],
            "more": len(result.rows) > max_rows or result.truncated,
            "as_of": run.finished_at,
        }
        cache.set(cache_key, table, REPORT_CACHE_SECONDS)
        log.info("website report rendered", extra={"fields": {"publication": pub.pk, "run": run.pk}})
    return table


def _shown(header: Any, value: Any) -> str:
    if value is None:
        return ""
    if header.choices:
        value = header.choices.get(str(value), value)
    if isinstance(value, bool):
        return str(_("Yes") if value else _("No"))
    return str(formats.localize(value))


class BodyBlock(blocks.StreamBlock):
    rich_text = blocks.RichTextBlock(
        label=_("Text"), features=RICH_TEXT_FEATURES, template="website/blocks/rich_text.html"
    )
    image = ImageBlock()
    call_to_action = CallToActionBlock()
    video = VideoBlock()
    people = PeopleBlock()
    report = ReportBlock()
