# SPDX-License-Identifier: AGPL-3.0-or-later
"""System checks: every registered message kind has its default templates (D-0062), and a production install says
which address it sends from."""

from django.conf import settings
from django.core.checks import Error, Warning, register
from django.template import TemplateDoesNotExist
from django.template.loader import get_template

from open_ams.notifications.kinds import kinds


@register()
def check_templates(app_configs, **kwargs) -> list:
    problems = []
    for kind in kinds():
        parts = ["subject.txt", "body.txt", *(["body.html"] if kind.has_html else [])]
        for part in parts:
            try:
                get_template(kind.template(part))
            except TemplateDoesNotExist:
                problems.append(
                    Error(f"Message kind {kind.key!r} has no template {kind.template(part)}", id="notifications.E001")
                )
    return problems


@register(deploy=True)
def check_from_address(app_configs, **kwargs) -> list:
    if not settings.FROM_EMAIL_SET:
        return [
            Warning(
                "OPEN_AMS_FROM_EMAIL is not set: messages go out from a placeholder address", id="notifications.W001"
            )
        ]
    return []
