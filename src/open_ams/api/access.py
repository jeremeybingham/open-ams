# SPDX-License-Identifier: AGPL-3.0-or-later
"""The API module's part of the permission service (D-0106, D-0107): only the executive role makes, changes and
revokes API clients and sees their calls. What a client itself may see is the field policy for ``Actor.API_CLIENT``,
registered by the module that owns each field (see ``open_ams/people/access.py``)."""

from open_ams.permissions import grant

grant("executive", "api.view_apiclient", "api.add_apiclient", "api.change_apiclient")
