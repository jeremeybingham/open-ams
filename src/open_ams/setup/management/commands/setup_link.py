# SPDX-License-Identifier: AGPL-3.0-or-later
"""Print a fresh first-run setup link (D-0206); the one printed by the last ``migrate`` stops working."""

from django.core.management.base import BaseCommand, CommandError

from open_ams.setup import service


class Command(BaseCommand):
    help = "Print a new link to the first-run setup screen, while setup is unfinished."

    def handle(self, *args, **options) -> None:
        if service.finish_if_ready():
            raise CommandError("Setup is finished: there is an association and a staff login with a role.")
        self.stdout.write(service.setup_url(service.new_token()))
