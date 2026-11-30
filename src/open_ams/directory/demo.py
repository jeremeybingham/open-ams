# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo member directory (D-0137, D-0193): on, showing names, organization, role, membership type, email, phone and
town; name, organization and town public; one in thirty members opted out (one in five of those by staff).

Reads ``members`` from the people step.
"""

from open_ams.demo import Demo, register
from open_ams.directory.models import DirectorySettings, OptOut

FIELDS = [
    "name",
    "relationships.organization.name",
    "relationships.role",
    "memberships.type",
    "email_addresses.email",
    "phones.number",
    "addresses.locality",
]
PUBLIC = ["name", "relationships.organization.name", "addresses.locality"]


@register("directory", fills=["directory.DirectorySettings", "directory.OptOut"])
def build(demo: Demo) -> None:
    config = DirectorySettings.load()
    config.enabled = True
    config.fields = FIELDS
    config.public_fields = PUBLIC
    config.embed_sites = "https://chapter.example.org"
    config.save()
    rows = [OptOut(person=person, by_staff=demo.chance(0.2)) for person in demo.made["members"] if demo.chance(1 / 30)]
    OptOut.objects.bulk_create(rows)
    demo.count("directory opt-outs", len(rows))
