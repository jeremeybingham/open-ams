# SPDX-License-Identifier: AGPL-3.0-or-later
"""The directory's setting and the per-person opt-out (D-0193)."""

from urllib.parse import urlsplit

from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _
from wagtail.admin.panels import FieldPanel
from wagtail.contrib.settings.models import BaseGenericSetting, register_setting

from open_ams.directory.forms import DirectorySettingsForm
from open_ams.history import track


def _origin(line: str) -> str | None:
    parts = urlsplit(line)
    if parts.scheme != "https" or not parts.hostname or parts.path not in ("", "/") or parts.query or parts.fragment:
        return None
    return f"https://{parts.netloc}"


@register_setting(icon="group", name="directory")
class DirectorySettings(BaseGenericSetting):
    """The member directory: on or off, the fields it shows and which of them anyone may see (D-0193)."""

    enabled = models.BooleanField(
        _("directory on"),
        default=False,
        help_text=_(
            "Members with a current membership see the directory in the portal. Who is listed: people whose current "
            "membership type gives the benefit “Listed in the member directory”, unless they opted out."
        ),
    )
    fields = ArrayField(
        models.CharField(max_length=100),
        verbose_name=_("fields shown"),
        default=list,
        blank=True,
        help_text=_("What members see of each listed person."),
    )
    public_fields = ArrayField(
        models.CharField(max_length=100),
        verbose_name=_("public fields"),
        default=list,
        blank=True,
        help_text=_(
            "Of the fields shown, those anyone may see: on the website's directory page and in the snippet other "
            "sites embed. None: the directory stays members-only."
        ),
    )
    embed_sites = models.TextField(
        _("sites that may embed the directory"),
        blank=True,
        help_text=_("One address per line, such as https://www.example.org. Only these sites may show the snippet."),
    )
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    base_form_class = DirectorySettingsForm
    panels = [  # noqa: RUF012 (Wagtail's own attribute)
        FieldPanel("enabled"),
        FieldPanel("fields"),
        FieldPanel("public_fields"),
        FieldPanel("embed_sites"),
    ]

    class Meta:
        verbose_name = _("member directory")

    def clean(self) -> None:
        super().clean()
        errors = {}
        extra = [path for path in self.public_fields if path not in self.fields]
        if extra:
            errors["public_fields"] = _("A public field must also be a field shown.")
        bad = [line for line in self.embed_sites.split() if _origin(line) is None]
        if bad:
            errors["embed_sites"] = _("Not a site address (https:// and a host name, no path): %(lines)s") % {
                "lines": ", ".join(bad)
            }
        if errors:
            raise ValidationError(errors)

    @property
    def origins(self) -> list[str]:
        """The sites that may frame the snippet, for the CSP ``frame-ancestors`` directive."""
        found = (_origin(line) for line in self.embed_sites.split())
        return list(dict.fromkeys(origin for origin in found if origin))


@track()
class OptOut(models.Model):
    """A person who asked not to be listed (or whom staff took out). No row: listed when their membership allows."""

    person = models.OneToOneField(
        "people.Person", on_delete=models.CASCADE, related_name="directory_opt_out", verbose_name=_("person")
    )
    by_staff = models.BooleanField(_("by staff"), default=False)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        verbose_name = _("directory opt-out")
        verbose_name_plural = _("directory opt-outs")

    def __str__(self) -> str:
        return str(self.person)
