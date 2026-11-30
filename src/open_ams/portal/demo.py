# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo theme (D-0137, D-0187, #135): a green palette, a round logo with the association's initials (also the
favicon), a humanist text font and a serif for headings, all fonts already on people's devices. The colours pass the
contrast checks the staff screen applies."""

from open_ams.demo import Demo, register
from open_ams.demo.pictures import logo_png, wagtail_image
from open_ams.portal.models import ThemeSettings

COLOURS = {
    "brand": "#0b5d4b",
    "brand_text": "#ffffff",
    "text": "#1c2421",
    "muted": "#4f5a56",
    "background": "#f3f6f4",
    "surface": "#ffffff",
    "border": "#c5d0cb",
    "focus": "#9a4d00",
    "danger": "#a4161a",
    "success": "#1e6b35",
}


@register("theme", fills=["portal.ThemeSettings"])
def build(demo: Demo) -> None:
    logo = wagtail_image(
        "Riverbend Area Association logo",
        logo_png("RAA", COLOURS["brand"], COLOURS["brand_text"]),
        description="Riverbend Area Association",
    )
    theme = ThemeSettings(logo=logo, favicon=logo, body_font="humanist", heading_font="transitional", **COLOURS)
    theme.full_clean()  # the same contrast checks as the staff screen
    theme.save()
    demo.made["logo"] = logo
    demo.count("theme", 1)
