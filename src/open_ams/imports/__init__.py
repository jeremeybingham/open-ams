# SPDX-License-Identifier: AGPL-3.0-or-later
"""The one import framework (D-0032, D-0136): upload a CSV or Excel file, map its columns to fields, test run, import
as a background job, download the report.

A module or a layer offers an importer in its ``imports.py`` (found at start-up)::

    from open_ams.imports import Importer, Mapping, register_importer, register_mapping

    register_importer(PersonImporter())
    register_mapping(Mapping("m1_members", importer="people", label=_("M1 member file"), columns={...}))

The steps are in ``open_ams.imports.service`` (it loads models, so it is not imported here), each checked through
the permission service for the acting ``staff(user)``: ``upload`` keeps the file's rows as an ``ImportRun``;
``suggest_columns``, ``suggest_match_on``, ``suggest_mapping`` (both at once; the staff screens apply it at upload),
``set_mapping``, ``use_mapping`` and ``save_mapping`` set the mapping (file column → field key,
and the key rows are matched on); ``start_test`` queues the test run, which applies every row and rolls everything
back, recording what would be created, updated, left unchanged or refused, and the possible duplicates;
``start_import`` queues the import itself (after a test run of the same mapping); ``report`` writes the outcome of
every row as CSV. Changes carry ``source="import"`` and the run's id in the change history; an importer that links
what it creates to the import reads the run from ``current_run()``.
"""

from open_ams.imports.registry import (
    Action,
    Importer,
    ImportField,
    Mapping,
    Outcome,
    current_run,
    importer,
    importers,
    mapping,
    mappings,
    register_importer,
    register_mapping,
)

__all__ = [
    "Action",
    "ImportField",
    "Importer",
    "Mapping",
    "Outcome",
    "current_run",
    "importer",
    "importers",
    "mapping",
    "mappings",
    "register_importer",
    "register_mapping",
]
