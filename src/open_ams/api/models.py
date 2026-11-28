# SPDX-License-Identifier: AGPL-3.0-or-later
"""API clients and their calls (D-0107, D-0108, D-0172).

An ``ApiClient`` is a named outside system with one token. The token is shown once when it is made; only its first
characters (``prefix``, to find it) and a SHA-256 hash of the whole token are kept. ``access`` says what the client may
do with each API resource (``{"people": "read"}``); ``published_reports`` names the published reports it may fetch;
``record_scopes`` limits it to the rows of registered record
scopes (empty: every row). Every call is an ``ApiCall``: client, method, route (the URL pattern, never the path),
status, time; kept for ``OPEN_AMS_RETENTION_API_CALLS_DAYS``.
"""

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from open_ams.history import track


def _default_rate_limit() -> int:
    return settings.API_RATE_LIMIT


@track(exclude=["token_hash"])
class ApiClient(models.Model):
    name = models.CharField(_("name"), max_length=200, unique=True)
    description = models.TextField(_("description"), blank=True)
    prefix = models.CharField(_("token prefix"), max_length=16, unique=True, editable=False)
    token_hash = models.CharField(_("token hash"), max_length=64, editable=False)
    access = models.JSONField(_("access"), default=dict, blank=True)
    record_scopes = ArrayField(
        models.CharField(max_length=100), default=list, blank=True, verbose_name=_("record scopes")
    )
    published_reports = models.ManyToManyField(
        "reports.Publication", blank=True, related_name="clients", verbose_name=_("published reports"),
        help_text=_("The published reports this client may fetch and run (D-0081)."),
    )  # fmt: skip
    rate_limit = models.PositiveIntegerField(
        _("calls per minute"), default=_default_rate_limit, help_text=_("Calls over this in any minute get 429.")
    )
    expires_at = models.DateTimeField(_("expires"), null=True, blank=True)
    revoked_at = models.DateTimeField(_("revoked"), null=True, blank=True, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+", verbose_name=_("created by")
    )
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("API client")
        verbose_name_plural = _("API clients")
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name

    @property
    def active(self) -> bool:
        if self.revoked_at is not None:
            return False
        return self.expires_at is None or self.expires_at > timezone.now()


class ApiCall(models.Model):
    """One call to the API. ``client`` is empty when the token was missing or not accepted."""

    client = models.ForeignKey(
        ApiClient, on_delete=models.CASCADE, null=True, related_name="calls", verbose_name=_("client")
    )
    at = models.DateTimeField(_("at"), default=timezone.now)
    method = models.CharField(_("method"), max_length=10)
    route = models.CharField(_("endpoint"), max_length=200)
    status = models.PositiveSmallIntegerField(_("status"))
    duration_ms = models.PositiveIntegerField(_("duration (ms)"))

    class Meta:
        verbose_name = _("API call")
        verbose_name_plural = _("API calls")
        indexes = (models.Index(fields=("client", "at")), models.Index(fields=("at",)))

    def __str__(self) -> str:
        return f"{self.method} {self.route} {self.status}"
