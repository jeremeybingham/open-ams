# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build an invented association in an empty database (D-0103, D-0137).

    manage.py demo_data                         # 1,000 members, seed 1
    manage.py demo_data --members 10000 --seed 7 --files /tmp/demo

Prints counts, the association's UUID for ``OPEN_AMS_ASSOCIATION`` and the demo staff user. With ``--files`` it
writes the example files the steps offer (``people.csv`` for ``import_file``).
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from open_ams import demo


class Command(BaseCommand):
    help = "Fill an empty database with an invented association: people, organizations, groups and more."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--members", type=int, default=1000, help="how many members (default 1000)")
        parser.add_argument("--seed", type=int, default=1, help="the same seed gives the same data (default 1)")
        parser.add_argument("--files", type=Path, help="write the example files into this folder")

    def handle(self, *args, **options) -> None:
        if options["members"] < 1:
            raise CommandError("--members must be at least 1")
        try:
            built = demo.build(members=options["members"], seed=options["seed"])
        except demo.NotEmpty as error:
            raise CommandError(f"the database has data already ({error}); demo data goes into an empty one") from None
        for what, n in built.counts.items():
            self.stdout.write(f"{what}: {n}")
        if association := built.made.get("association"):
            self.stdout.write(f"association: {association.name} (stored as this install's, D-0206)")
        self.stdout.write(f"staff user: {built.staff.user.email} (no password; log in with an emailed code)")
        if member := built.made.get("member_login"):
            self.stdout.write(f"member user: {member.email} (no password; log in with an emailed code at /portal/)")
        if options["files"]:
            options["files"].mkdir(parents=True, exist_ok=True)
            for name, write in built.files.items():
                path = options["files"] / name
                with path.open("w", newline="", encoding="utf-8") as out:
                    write(out)
                self.stdout.write(f"wrote {path}")
