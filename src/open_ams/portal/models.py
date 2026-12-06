# SPDX-License-Identifier: AGPL-3.0-or-later
"""The theme setting (D-0077, D-0187): logo, favicon, colours and fonts for the portal and the website."""

from django import forms
from django.core.validators import FileExtensionValidator, RegexValidator
from django.db import models
from django.utils.translation import gettext_lazy as _
from wagtail.admin.panels import FieldPanel, MultiFieldPanel
from wagtail.contrib.settings.models import BaseGenericSetting, register_setting

from open_ams.portal import theme

COLOUR = RegexValidator(r"^#[0-9a-fA-F]{6}$", _("Enter a colour as # and six hex digits, such as #1d4e89."))
FONT_CHOICES = [(key, label) for key, (label, _stack) in theme.FONT_STACKS.items()]


def _colour(label, key: str, help_text=""):
    return models.CharField(label, max_length=7, default=theme.DEFAULT_COLOURS[key], validators=[COLOUR],
                            help_text=help_text)  # fmt: skip


def _font_file(label):
    return models.FileField(
        label,
        upload_to="theme/fonts/",
        blank=True,
        validators=[FileExtensionValidator(["woff2", "woff"]), theme.validate_font_file],
        help_text=_("Optional: a WOFF2 or WOFF file you may use on the web, up to 2 MB. Served from this site."),
    )


class ColourInput(forms.TextInput):
    """A hex text box with a colour picker beside it, kept in step by a small script (#161).

    The text box carries the field's name, so the form works without the script, and shows the value to read or paste.
    """

    template_name = "portal/widgets/colour.html"

    class Media:
        css = {"all": ["portal/colour-field.css"]}  # noqa: RUF012 (Django's own attribute)
        js = ["portal/colour-field.js"]  # noqa: RUF012 (Django's own attribute)

    def __init__(self, attrs=None):
        super().__init__({"maxlength": 7, "pattern": "#[0-9a-fA-F]{6}", "size": 8, **(attrs or {})})


COLOUR_INPUT = ColourInput()


@register_setting(icon="image", name="theme")
class ThemeSettings(BaseGenericSetting):
    """The look of the member portal and the website. Contrast pairs failing WCAG 2.2 AA are refused on save."""

    logo = models.ForeignKey(
        "wagtailimages.Image",
        verbose_name=_("logo"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text=_("Shown in the header beside the association's name. It should read well on the brand colour."),
    )
    show_name = models.BooleanField(
        _("show the name beside the logo"),
        default=True,
        help_text=_("Turn off when the logo holds the name; screen readers still read it."),
    )
    favicon = models.ForeignKey(
        "wagtailimages.Image",
        verbose_name=_("favicon"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text=_("The small icon in browser tabs: a square image, cut to 64 by 64 pixels."),
    )
    brand = _colour(_("brand colour"), "brand", _("The header, buttons and links."))
    brand_text = _colour(_("text on the brand colour"), "brand_text")
    text = _colour(_("text colour"), "text")
    muted = _colour(_("quieter text colour"), "muted", _("Help text, dates, captions and form field borders."))
    background = _colour(_("portal background"), "background")
    surface = _colour(_("panel and website background"), "surface")
    border = _colour(_("border colour"), "border", _("Lines between rows; not checked for contrast."))
    focus = _colour(_("focus outline colour"), "focus", _("The outline around the link or field in use."))
    danger = _colour(_("error colour"), "danger")
    success = _colour(_("success colour"), "success")
    body_font = models.CharField(_("text font"), max_length=20, choices=FONT_CHOICES, default="system")
    body_font_file = _font_file(_("text font file"))
    heading_font = models.CharField(_("heading font"), max_length=20, choices=FONT_CHOICES, default="system")
    heading_font_file = _font_file(_("heading font file"))
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    panels = [  # noqa: RUF012 (Wagtail's own attribute)
        MultiFieldPanel([FieldPanel("logo"), FieldPanel("show_name"), FieldPanel("favicon")], heading=_("Logo")),
        MultiFieldPanel(
            [FieldPanel(key, widget=COLOUR_INPUT) for key in theme.DEFAULT_COLOURS],
            heading=_("Colours"),
            help_text=_("Pairs of colours that fall short of WCAG 2.2 AA contrast are refused, with the ratio shown."),
        ),
        MultiFieldPanel(
            [
                FieldPanel("body_font"),
                FieldPanel("body_font_file"),
                FieldPanel("heading_font"),
                FieldPanel("heading_font_file"),
            ],
            heading=_("Fonts"),
            help_text=_("Fonts already on people's devices, or a font file uploaded here. No outside font services."),
        ),
    ]

    class Meta:
        verbose_name = _("theme")

    def clean(self) -> None:
        super().clean()
        colours = {}
        for key in theme.DEFAULT_COLOURS:
            value = (getattr(self, key) or "").lower()
            setattr(self, key, value)
            if COLOUR.regex.match(value):
                colours[key] = value
        labels = {key: str(self._meta.get_field(key).verbose_name) for key in theme.DEFAULT_COLOURS}
        theme.check_contrast(colours, labels)

    @property
    def version(self) -> str:
        """Changes on every save: theme addresses carry it so browsers may keep them for a year."""
        return str(int(self.updated_at.timestamp())) if self.updated_at else "0"
