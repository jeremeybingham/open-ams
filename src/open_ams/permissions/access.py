# SPDX-License-Identifier: AGPL-3.0-or-later
"""The starter roles (D-0106). Modules and layers add their permissions to them in their own ``access.py``."""

from django.utils.translation import gettext_lazy as _

from open_ams.permissions import StarterRole, grant, register_starter_role

register_starter_role(
    StarterRole(
        "executive", _("Executive"), _("Runs the association: every module's permissions, roles and sensitive fields.")
    ),
    StarterRole("membership", _("Membership"), _("People, organizations, groups and memberships.")),
    StarterRole("accounting", _("Accounting"), _("Invoices, payments and the hand-off to the accounting package.")),
    StarterRole("education", _("Education"), _("Events, courses and credits.")),
    StarterRole("read_only", _("Read-only"), _("Sees what the other roles see, changes nothing.")),
)

grant("executive", "permissions.view_sensitive", "permissions.manage_roles", "permissions.view_role")
grant("read_only", "permissions.view_role")

# Every staff role opens the staff shell, the Wagtail admin (D-0017); what they see inside it is up to the rest.
for _role in ("executive", "membership", "accounting", "education", "read_only"):
    grant(_role, "wagtailadmin.access_admin")
