# SPDX-License-Identifier: AGPL-3.0-or-later
"""The member directory (D-0193, #133): who is listed, which fields show, the portal page, the embeddable snippet,
the API endpoint and the per-person opt-out.

The directory is off until staff turn it on (``DirectorySettings``). Everything it shows is read as the directory
reader (``open_ams.permissions.directory_reader``): its scopes give the rows (people with a current membership of a
type with the "directory" benefit who have not opted out, their preferred contact points, their current
relationships), and the field policy gives the fields staff may choose from. Layers add searches through
``registry.register_directory_search``.
"""
