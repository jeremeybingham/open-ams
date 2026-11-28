# SPDX-License-Identifier: AGPL-3.0-or-later
"""Install the membership types layers register (``registry.register_type``) once, after ``migrate``: a type is
created when no type has its code, and never changed after that, so staff edits stay (D-0034)."""

from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import translation

from open_ams.memberships import registry


def install_types(using: str = "default") -> int:
    from open_ams.memberships.models import EligibilityRule, MembershipType

    made = 0
    specs = registry.types()
    with transaction.atomic(using=using), translation.override(settings.LANGUAGE_CODE):
        for spec in specs.values():
            if MembershipType.objects.using(using).filter(code=spec.code).exists():
                continue
            mtype = MembershipType.objects.using(using).create(
                code=spec.code,
                label=str(spec.label),
                description=str(spec.description),
                holder_kind=spec.holder_kind,
                term_rule=spec.term_rule,
                term_months=spec.term_months,
                renewal_month=spec.renewal_month,
                renewal_day=spec.renewal_day,
                grace_days=spec.grace_days,
                benefits=list(spec.benefits),
            )
            for order, (check, settings_) in enumerate(spec.checks):
                other = settings_.get("other_type")
                EligibilityRule.objects.using(using).create(
                    membership_type=mtype,
                    check_key=check,
                    number=settings_.get("number"),
                    other_type=MembershipType.objects.using(using).get(code=other) if other else None,
                    code=settings_.get("code", ""),
                    sort_order=order,
                )
            made += 1
    return made


def on_post_migrate(sender: Any, using: str = "default", **kwargs: Any) -> None:
    install_types(using=using)
