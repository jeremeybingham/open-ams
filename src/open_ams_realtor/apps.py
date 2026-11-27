# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class RealtorConfig(AppConfig):
    name = "open_ams_realtor"
    label = "realtor"
    verbose_name = _("REALTOR® layer")
    default_auto_field = "django.db.models.BigAutoField"
