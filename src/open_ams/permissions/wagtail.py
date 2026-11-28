# SPDX-License-Identifier: AGPL-3.0-or-later
"""A Wagtail permission policy that asks the permission service (D-0106), for staff screens built on Wagtail's
``ModelViewSet``::

    class MembershipTypeViewSet(ModelViewSet):
        model = MembershipType

        @property
        def permission_policy(self):
            return ServicePermissionPolicy(self.model)
"""

from wagtail.permission_policies.base import ModelPermissionPolicy

from open_ams.permissions import can, staff


class ServicePermissionPolicy(ModelPermissionPolicy):
    """Wagtail's model permission policy with every check of one user through ``can(staff(user), ...)``."""

    def user_has_permission(self, user, action):
        return can(staff(user), self._get_permission_name(action))

    def user_has_any_permission(self, user, actions):
        return any(self.user_has_permission(user, action) for action in actions)
