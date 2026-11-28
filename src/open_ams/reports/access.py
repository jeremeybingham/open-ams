# SPDX-License-Identifier: AGPL-3.0-or-later
"""The reports module's part of the permission service (D-0106, D-0171).

Every staff role makes, changes and deletes its own reports (``reports.add_report``...) and runs reports shared with
it; only a report's owner changes or deletes it. Exporting to CSV, Excel, PDF, JSON or NDJSON needs
``reports.export_report`` (every role but read-only). What a report shows is always the reader's: ``scoped`` rows of
its source and the fields the reader may see. Publishing a report or saved list for outside systems needs
``reports.publish_report`` (executive only: a published report runs with its publisher's permissions; D-0081, D-0173).
"""

from open_ams.permissions import grant

_REPORTS = ("reports.view_report", "reports.add_report", "reports.change_report", "reports.delete_report")

for role in ("executive", "membership", "accounting", "education"):
    grant(role, *_REPORTS, "reports.export_report")
grant("read_only", *_REPORTS)
grant("executive", "reports.publish_report")
