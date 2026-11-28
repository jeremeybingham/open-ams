# SPDX-License-Identifier: AGPL-3.0-or-later
"""The lists module's part of the permission service (D-0106, D-0170).

Every staff role makes, changes and deletes its own lists (``lists.add_savedlist``...) and sees lists shared with it;
only a list's owner changes or deletes it. Exporting to CSV or Excel needs ``lists.export_savedlist`` (every role but
read-only). Tags: the executive and membership roles add and remove them (``lists.add_persontag``,
``lists.delete_persontag``, ``lists.add_tag`` for a new tag); every role sees them. The rows a list shows are always
the reader's: ``scoped`` rows of its source and the fields the reader may see.
"""

from open_ams.permissions import grant

_LISTS = ("lists.view_savedlist", "lists.add_savedlist", "lists.change_savedlist", "lists.delete_savedlist")
_SEE_TAGS = ("lists.view_tag", "lists.view_persontag")
_TAGGING = ("lists.add_tag", "lists.change_tag", "lists.add_persontag", "lists.delete_persontag")

for role in ("executive", "membership"):
    grant(role, *_LISTS, "lists.export_savedlist", *_SEE_TAGS, *_TAGGING)
for role in ("accounting", "education"):
    grant(role, *_LISTS, "lists.export_savedlist", *_SEE_TAGS)
grant("read_only", *_LISTS, *_SEE_TAGS)
