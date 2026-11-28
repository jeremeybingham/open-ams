# SPDX-License-Identifier: AGPL-3.0-or-later
"""The work queue's part of the permission service (D-0106): each source is shown to staff holding its own
permission; failed and stuck background jobs need ``attention.view_job_problems``, held by the executive role."""

from open_ams.permissions import grant

grant("executive", "attention.view_job_problems")
