# SPDX-License-Identifier: AGPL-3.0-or-later
"""Signals of the memberships module (D-0025): how a layer reacts to a membership's moves.

``status_changed`` is sent once for every applied move, inside the transaction that applies it, with
``membership`` (the membership, its new status saved) and ``change`` (the ``StatusChange`` row). A receiver that talks
to another system queues a job (``open_ams.jobs``) rather than calling out, so a failure there never undoes the move.
"""

from django.dispatch import Signal

status_changed = Signal()
