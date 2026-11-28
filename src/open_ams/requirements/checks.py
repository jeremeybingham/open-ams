# SPDX-License-Identifier: AGPL-3.0-or-later
"""The "holds a credential type" eligibility check (D-0034, D-0165), registered into the memberships registry from
here because requirements sit above memberships (D-0024). The rule's code is the credential type's code; the holder
passes with a credential of that type valid on the day (active, issued, not expired)."""

import datetime
from typing import Any

from django.utils.translation import gettext_lazy as _

from open_ams.memberships.registry import EligibilityCheck, register_check
from open_ams.people.models import Person


def holds_credential(holder: Any, rule: Any, on: datetime.date) -> Any:
    from open_ams.requirements.models import Credential, CredentialType

    if not isinstance(holder, Person):
        return _("Only a person can hold a credential.")
    kind = CredentialType.objects.filter(code=rule.code).first()
    if kind is None:
        return _("There is no credential type with the code %(code)s.") % {"code": rule.code}
    if not Credential.objects.filter(person=holder, type=kind).valid(on).exists():
        return _("Does not hold a valid %(type)s.") % {"type": kind.label}
    return None


register_check(
    EligibilityCheck(
        "holds_credential", _("Holds a credential type"), holds_credential, uses={"code"},
        help_text=_("The person holds a valid credential of the type whose code is given (active, not expired)."),
    ),
)  # fmt: skip
