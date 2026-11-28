# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.db.models.signals import m2m_changed, post_migrate, post_save, pre_delete, pre_migrate
from django.utils.translation import gettext_lazy as _


class ReportsConfig(AppConfig):
    name = "open_ams.reports"
    label = "reports"
    verbose_name = _("Reports")

    def ready(self) -> None:
        # grants, the upgrade check, the gauge, the core standard reports and dashboard tiles
        from open_ams.reports import access, checks, dashboard, metrics, standard  # noqa: F401

        post_migrate.connect(checks.on_post_migrate, sender=self, dispatch_uid="open_ams.reports.check")
        self._connect_reporting_views()

    def _connect_reporting_views(self) -> None:
        """The reporting views for outside tools (D-0176): dropped before ``migrate``, built after it, rebuilt
        when the staff role they are built for changes, dropped with it."""
        from django.contrib.auth.models import Group

        from open_ams.permissions.models import Role
        from open_ams.reports import outside

        pre_migrate.connect(outside.on_pre_migrate, dispatch_uid="open_ams.reports.outside.pre")
        post_migrate.connect(outside.on_post_migrate, dispatch_uid="open_ams.reports.outside.post")
        m2m_changed.connect(
            outside.on_group_permissions_changed,
            sender=Group.permissions.through,
            dispatch_uid="open_ams.reports.outside.perms",
        )
        post_save.connect(outside.on_role_saved, sender=Role, dispatch_uid="open_ams.reports.outside.role")
        pre_delete.connect(outside.on_group_deleted, sender=Group, dispatch_uid="open_ams.reports.outside.delete")
