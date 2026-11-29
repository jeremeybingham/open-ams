# SPDX-License-Identifier: AGPL-3.0-or-later
"""The theme of the portal and the website (D-0077, D-0187): colours, fonts, logo and favicon set by staff.

The theme is a stylesheet of CSS custom properties written from the theme setting (``/theme/theme.css``), linked
after the portal's and the website's own stylesheets, so it overrides their defaults with no build step. Uploaded
font files are served from the install (``/theme/fonts/<slot>``) whatever the file storage, so the Content
Security Policy stays as it is (D-0143). Colour pairs are checked for WCAG 2.2 AA contrast when the theme is saved.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

if TYPE_CHECKING:
    from open_ams.portal.models import ThemeSettings

# The default colours, the same as the defaults in portal/portal.css and website/website.css (a test checks it).
DEFAULT_COLOURS = {
    "brand": "#1d4e89",
    "brand_text": "#ffffff",
    "text": "#1f2328",
    "muted": "#575f68",
    "background": "#f5f6f8",
    "surface": "#ffffff",
    "border": "#c9ced6",
    "focus": "#b35c00",
    "danger": "#a4161a",
    "success": "#1e6b35",
}

# Font stacks of fonts already on people's devices (no outside font service, D-0185).
FONT_STACKS = {
    "system": (_("System sans-serif"), 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'),
    "humanist": (
        _("Humanist sans-serif"),
        'Seravek, "Gill Sans Nova", Ubuntu, Calibri, "DejaVu Sans", source-sans-pro, sans-serif',
    ),
    "geometric": (_("Geometric sans-serif"), 'Avenir, Montserrat, Corbel, "URW Gothic", source-sans-pro, sans-serif'),
    "transitional": (_("Transitional serif"), 'Charter, "Bitstream Charter", "Sitka Text", Cambria, serif'),
    "old_style": (_("Old style serif"), '"Iowan Old Style", "Palatino Linotype", "URW Palladio L", P052, serif'),
}
FONT_SLOTS = ("body", "heading")
FONT_FORMATS = {b"wOF2": ("woff2", "font/woff2"), b"wOFF": ("woff", "font/woff")}
FONT_MAX_BYTES = 2 * 1024 * 1024

TEXT = 4.5  # WCAG 2.2 AA, 1.4.3: normal text
NON_TEXT = 3.0  # WCAG 2.2 AA, 1.4.11: focus outlines and other parts that must be seen


@dataclass(frozen=True)
class Pair:
    foreground: str
    background: str
    minimum: float
    use: str


# Every place one theme colour sits on another in the portal and website stylesheets.
PAIRS = (
    Pair("brand_text", "brand", TEXT, _("the header, and text on buttons")),
    Pair("brand_text", "danger", TEXT, _("text on buttons that remove something")),
    Pair("text", "background", TEXT, _("text on the portal background")),
    Pair("text", "surface", TEXT, _("text on panels and website pages")),
    Pair("muted", "background", TEXT, _("quieter text on the portal background")),
    Pair("muted", "surface", TEXT, _("quieter text and form field borders on panels and website pages")),
    Pair("brand", "background", TEXT, _("links on the portal background")),
    Pair("brand", "surface", TEXT, _("links on panels and website pages")),
    Pair("danger", "background", TEXT, _("error messages on the portal background")),
    Pair("danger", "surface", TEXT, _("error messages on panels")),
    Pair("success", "background", TEXT, _("success marks on the portal background")),
    Pair("success", "surface", TEXT, _("success marks on panels")),
    Pair("focus", "background", NON_TEXT, _("the focus outline on the portal background")),
    Pair("focus", "surface", NON_TEXT, _("the focus outline on panels and website pages")),
)


def _channel(value: int) -> float:
    c = value / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(colour: str) -> float:
    """The relative luminance of a ``#rrggbb`` colour (WCAG 2.2)."""
    r, g, b = (int(colour[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast(a: str, b: str) -> float:
    """The contrast ratio of two ``#rrggbb`` colours, from 1 to 21."""
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def check_contrast(colours: dict[str, str], labels: dict[str, str]) -> None:
    """Raise a ``ValidationError`` on each foreground colour whose pair falls short of WCAG 2.2 AA."""
    errors: dict[str, list[ValidationError]] = {}
    for pair in PAIRS:
        fg, bg = colours.get(pair.foreground), colours.get(pair.background)
        if not fg or not bg:
            continue
        ratio = contrast(fg, bg)
        if ratio < pair.minimum:
            errors.setdefault(pair.foreground, []).append(
                ValidationError(
                    _(
                        "Contrast with %(other)s is %(ratio)s:1, used for %(use)s; WCAG 2.2 AA needs at least "
                        "%(minimum)s:1."
                    ),
                    code="contrast",
                    params={
                        "other": labels[pair.background],
                        # rounded down, so a failing pair never shows as the minimum
                        "ratio": f"{math.floor(ratio * 100) / 100:.2f}",
                        "use": pair.use,
                        "minimum": f"{pair.minimum:g}",
                    },
                )
            )
    if errors:
        raise ValidationError(errors)


def validate_font_file(file) -> None:
    """Accept only WOFF2 and WOFF files up to 2 MB, by their first bytes, not their names."""
    if file.size > FONT_MAX_BYTES:
        raise ValidationError(_("A font file may be at most 2 MB."), code="font_size")
    position = file.tell()
    file.seek(0)
    head = file.read(4)
    file.seek(position)
    if head not in FONT_FORMATS:
        raise ValidationError(_("Upload a WOFF2 or WOFF font file."), code="font_format")


def font_format(file) -> tuple[str, str]:
    """The CSS format name and content type of a stored font file."""
    with file.open("rb") as f:
        return FONT_FORMATS.get(f.read(4), ("woff2", "font/woff2"))


def _quote(family: str) -> str:
    return '"' + family.replace("\\", "").replace('"', "") + '"'


def stylesheet(theme: ThemeSettings, font_url) -> str:
    """The theme as CSS custom properties for both the portal (``--portal-*``) and the website (``--site-*``)."""
    colours = {key: getattr(theme, key) or default for key, default in DEFAULT_COLOURS.items()}
    lines: list[str] = []
    fonts = {}
    for slot in FONT_SLOTS:
        stack = FONT_STACKS.get(getattr(theme, f"{slot}_font"), FONT_STACKS["system"])[1]
        file = getattr(theme, f"{slot}_font_file")
        if file:
            family = _quote(f"open-ams {slot}")
            css_format, _type = font_format(file)
            lines += [
                "@font-face {",
                f"  font-family: {family};",
                f'  src: url("{font_url(slot)}") format("{css_format}");',
                "  font-display: swap;",
                "}",
            ]
            stack = f"{family}, {stack}"
        fonts[slot] = stack
    portal = {key.replace("_", "-"): value for key, value in colours.items()}
    site = {
        "brand": colours["brand"],
        "brand-text": colours["brand_text"],
        "text": colours["text"],
        "muted": colours["muted"],
        "background": colours["surface"],  # website pages sit on the panel colour
        "border": colours["border"],
        "focus": colours["focus"],
    }
    lines.append(":root {")
    lines += [f"  --portal-{key}: {value};" for key, value in portal.items()]
    lines += [f"  --portal-font: {fonts['body']};", f"  --portal-heading-font: {fonts['heading']};"]
    lines += [f"  --site-{key}: {value};" for key, value in site.items()]
    lines += [f"  --site-font: {fonts['body']};", f"  --site-heading-font: {fonts['heading']};"]
    lines.append("}")
    return "\n".join(lines) + "\n"
