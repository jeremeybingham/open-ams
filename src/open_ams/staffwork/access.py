# SPDX-License-Identifier: AGPL-3.0-or-later
"""The staffwork module's part of the permission service (#187, D-0205): starter-role grants.

Notes and tasks are staff-only: no field rule gives them to members, visitors or API clients. Everyone on staff may read
them (the read-only role too); the roles that work with members write them. A note's author edits and deletes it for a
day (``edit.NOTE_EDIT_WINDOW``); changing or deleting any note is for the executive role.
"""

from open_ams.permissions import grant


def _perms(actions: tuple[str, ...], *models: str) -> list[str]:
    return [f"staffwork.{action}_{model}" for action in actions for model in models]


grant("executive", *_perms(("view", "add", "change", "delete"), "note", "task"))
grant("membership", *_perms(("view", "add"), "note"), *_perms(("view", "add", "change", "delete"), "task"))
for role in ("accounting", "education"):
    grant(role, *_perms(("view", "add"), "note"), *_perms(("view", "add", "change"), "task"))
grant("read_only", *_perms(("view",), "note", "task"))
