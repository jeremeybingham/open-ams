# SPDX-License-Identifier: AGPL-3.0-or-later
"""Checks of credentials with outside issuers (D-0042, D-0165): adapters a layer registers, and the one service that
runs them. The core registers none; manual entry always works.

A layer registers from its ``AppConfig.ready``::

    from open_ams.requirements.credentials import CheckResult, CredentialAdapter, register_adapter

    def look_up(credential):
        row = state_file.find(credential.number)  # the layer's own lookup
        if row is None:
            return CheckResult(found=False)
        return CheckResult(found=True, status="active", expires_on=row.expires)

    register_adapter(CredentialAdapter("fl_license", _("Florida license file"), look_up, types=("re_license",)))

``check(credential, adapter_key, by=subject)`` runs one adapter on one credential: when the issuer has the
credential, the status and dates the adapter returns replace the stored ones (and the source becomes the outside
system); either way ``checked_at``, ``checked_against`` (the adapter's label) and ``check_note`` record the check.
An adapter returns a short note at most, never personal values beyond the credential's own number; it raises for
a failure to reach the issuer, and nothing is stored then.
"""

import datetime
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.functional import Promise
from django.utils.translation import gettext as _

from open_ams.permissions import Subject, can

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CheckResult:
    """What the issuer says. ``status`` is a ``CredentialStatus`` value; ``None`` fields leave the stored value."""

    found: bool
    status: str | None = None
    issued_on: datetime.date | None = None
    expires_on: datetime.date | None = None
    note: str = ""


@dataclass(frozen=True)
class CredentialAdapter:
    """A check with an outside issuer. ``types`` are the credential type codes it can check (empty: any type)."""

    key: str
    label: str | Promise
    run: Callable[[Any], CheckResult]
    types: tuple[str, ...] = ()

    def handles(self, credential: Any) -> bool:
        return not self.types or credential.type.code in self.types


_ADAPTERS: dict[str, CredentialAdapter] = {}


def register_adapter(*items: CredentialAdapter) -> None:
    for item in items:
        if item.key in _ADAPTERS:
            raise ValueError(f"credential adapter {item.key!r} is registered twice")
        _ADAPTERS[item.key] = item


def adapters() -> dict[str, CredentialAdapter]:
    return dict(_ADAPTERS)


def adapters_for(credential: Any) -> list[CredentialAdapter]:
    return [a for a in _ADAPTERS.values() if a.handles(credential)]


def unregister(*keys: str) -> None:
    """Remove adapters (for tests)."""
    for key in keys:
        _ADAPTERS.pop(key, None)


def check(credential: Any, adapter_key: str, *, by: Subject) -> CheckResult:
    """Check ``credential`` with the adapter ``adapter_key`` and record the outcome (see the module docstring)."""
    from open_ams.requirements.models import CredentialSource, CredentialStatus

    if not can(by, "requirements.change_credential"):
        raise PermissionDenied
    adapter = _ADAPTERS.get(adapter_key)
    if adapter is None or not adapter.handles(credential):
        raise ValidationError(_("This check is not available for this credential."))
    result = adapter.run(credential)
    if result.status is not None and result.status not in CredentialStatus.values:
        raise ValueError(f"credential adapter {adapter_key!r} returned an unknown status {result.status!r}")
    with transaction.atomic():
        if result.found:
            for name in ("status", "issued_on", "expires_on"):
                if (value := getattr(result, name)) is not None:
                    setattr(credential, name, value)
            credential.source = CredentialSource.SYNC
            note = result.note or _("Found with the issuer.")
        else:
            note = result.note or _("Not found with the issuer.")
        credential.checked_at = timezone.now()
        credential.checked_against = str(adapter.label)[:200]
        credential.check_note = note[:500]
        credential.full_clean()
        credential.save()
    logger.info(
        "credential checked",
        extra={"fields": {"credential_id": credential.pk, "adapter": adapter_key, "found": result.found}},
    )
    return result
