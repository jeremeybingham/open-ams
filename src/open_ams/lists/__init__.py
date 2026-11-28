# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saved lists, tags and bulk actions (D-0071, D-0170).

A saved list is a catalogue source plus a filter in the reporting filter language (``open_ams.reporting.filters``),
with chosen columns; dynamic (run each time) or static (the rows found when it was saved). Lists are private, shared
with roles or with all staff, and kept in folders. Every read goes through the permission service with the reader's
own permissions (``service.rows``, ``service.table``). Bulk actions are registered in ``actions.py``
(``register_action``): add to a group, add or remove a tag, prepare a membership batch; layers add theirs.
"""
