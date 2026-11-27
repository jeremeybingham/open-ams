# SPDX-License-Identifier: AGPL-3.0-or-later
"""The delivery job (D-0019, D-0062): one job per message, with only its id as argument (D-0099)."""

from open_ams.jobs import task
from open_ams.notifications import service


@task(name="open_ams.notifications.deliver_message")
def deliver_message(message_id: int) -> None:
    service.deliver(message_id)
