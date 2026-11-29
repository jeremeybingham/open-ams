# SPDX-License-Identifier: AGPL-3.0-or-later
"""The portal's part of the permission service (D-0106): who changes the theme of the portal and the website
(D-0187). The "Website editor" role of #130 may get it too."""

from open_ams.permissions import access as _starter_roles  # noqa: F401 (portal is installed before permissions)
from open_ams.permissions import grant

grant("executive", "portal.change_themesettings")
