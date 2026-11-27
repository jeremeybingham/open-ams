# SPDX-License-Identifier: AGPL-3.0-or-later
"""Change history, admin action records, login and access records (D-0021, D-0100, D-0108, D-0130).

The only place that talks to django-pghistory (import-linter checks it).

- ``@track()`` on a model records every insert, update and delete in an event table (PostgreSQL triggers, so bulk
  updates and raw SQL too), with the request's user and path. ``exclude=`` leaves fields out (password hashes,
  counters). Kept forever (D-0108).
- ``context(**values)`` adds values to the events recorded inside it (``with context(source="import"): ...``).
  Ids and short labels only, never personal data (D-0099).
- ``events_for(obj)`` lists the recorded changes to one record, newest first, for the member page;
  ``former_pks=`` adds the records merged into it (D-0030). ``is_event_model(model)`` tells event tables apart.
- ``log_action(obj, action, user=...)`` writes Wagtail's audit log (admin actions); Wagtail's own admin views
  write it themselves.
- ``record_access(user, action, obj=...)`` notes that someone saw or exported something (D-0100, D-0105).
- Logins, logouts and failed logins are recorded by themselves (``LoginRecord``). Login and access records are
  pruned after ``OPEN_AMS_RETENTION_ACCESS_RECORDS_DAYS`` (default 365) by the nightly job.
"""

from open_ams.history.core import context, events_for, is_event_model, log_action, record_access, track

__all__ = ["context", "events_for", "is_event_model", "log_action", "record_access", "track"]
