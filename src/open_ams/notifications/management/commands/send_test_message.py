# SPDX-License-Identifier: AGPL-3.0-or-later
"""Send a test message, to check the email setup of an install (D-0062):

    manage.py send_test_message admin@example.org
    manage.py send_test_message admin@example.org --now   # send here instead of queueing a job

The message is stored like any other; without ``--now`` a worker sends it.
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from open_ams.notifications import send
from open_ams.notifications.models import Message
from open_ams.notifications.service import deliver


class Command(BaseCommand):
    help = "Send a test message to an email address."

    def add_arguments(self, parser) -> None:
        parser.add_argument("address", help="the address to send to")
        parser.add_argument("--now", action="store_true", help="send now, without the worker")

    def handle(self, *args, address: str, now: bool, **options) -> None:
        try:
            with transaction.atomic():
                message = send("notifications.test", to=address, data={"site_name": settings.WAGTAIL_SITE_NAME})
        except ValueError as exc:
            raise CommandError(str(exc)) from None
        if not now:
            self.stdout.write(f"Message {message.uuid} queued; a worker sends it.")
            return
        deliver(message.pk)  # the queued job then finds it claimed and does nothing
        message.refresh_from_db()
        if message.status != Message.Status.HANDED_OFF:
            raise CommandError(f"Message {message.uuid} failed: {message.error}")
        self.stdout.write(f"Message {message.uuid} handed off.")
