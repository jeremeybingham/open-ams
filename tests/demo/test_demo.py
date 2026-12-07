# SPDX-License-Identifier: AGPL-3.0-or-later
"""The demo data generator (D-0103, D-0113, D-0137): every module's records, the same data from the same seed, an
empty database only, and an example import file the importer takes."""

import datetime
import io

import pytest
from django.apps import apps
from django.core.management import CommandError, call_command
from django.db import transaction
from django.db.models import F

from open_ams import demo
from open_ams.groups.models import Group, GroupMembership
from open_ams.memberships.models import Membership, MembershipTerm, MembershipType, Status
from open_ams.people.federation import federation, this_association
from open_ams.people.merge import resolve_person
from open_ams.people.models import DuplicatePair, Organization, Person, PersonMerge
from open_ams.setup import service as setup

pytestmark = pytest.mark.django_db

TODAY = datetime.date(2026, 6, 15)


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    """The documents step writes real PDFs (D-0169): keep them out of the source tree."""
    settings.MEDIA_ROOT = str(tmp_path)


# Models of our apps the demo does not fill, and why. A new model goes into a demo step or onto this list.
NOT_FILLED = {
    "backups.backuprun": "written by the backup service",
    "core.sensitivefield": "sensitive fields stay off until an association turns them on (D-0101)",
    "history.accessrecord": "written when staff open records",
    "history.loginrecord": "written when people log in",
    "imports.importrun": "written by running the example file",
    "imports.importrow": "written by running the example file",
    "imports.importmapping": "saved by staff",
    "reports.reportingschema": "turned on with reporting_views enable; it creates a database role and schema (D-0176)",
}


def test_every_model_of_our_apps_has_demo_records():
    demo.build(members=60, seed=3, today=TODAY)
    empty = []
    for model in apps.get_models():
        module = model.__module__
        if not module.startswith(("open_ams.", "open_ams_realtor.")) or model._meta.proxy:
            continue
        if model._meta.label_lower in NOT_FILLED or model.__name__.endswith("Event"):  # history events fill themselves
            continue
        if not model.objects.exists():
            empty.append(model._meta.label_lower)
    assert empty == []


def test_the_demo_builds_an_association_with_members_groups_and_duplicates():
    built = demo.build(members=120, seed=1, today=TODAY)
    association = built.made["association"]
    assert [a.name for a in federation(association)] == [
        "Riverbend Area Association",
        "Example State Association",
        "National Association of Example Professionals",
    ]
    assert Person.objects.exclude(member_number=None).count() == 120
    assert built.counts["members"] == 120
    assert Organization.objects.filter(kind=Organization.Kind.COMPANY).count() == 8
    assert Group.objects.filter(name="Board of Directors").exists()
    assert GroupMembership.objects.current(TODAY).filter(group__name="Board of Directors").count() == 10
    assert GroupMembership.objects.filter(group__name="Bylaws Review Task Force", end_date__isnull=True).count() == 0
    assert DuplicatePair.objects.filter(status=DuplicatePair.Status.DISMISSED).count() == 1
    members = Person.objects.exclude(member_number=None)
    assert members.filter(memberships__association=association).distinct().count() == members.count()
    assert MembershipType.objects.filter(active=False).exists()
    assert Membership.objects.exclude(association=association).exists()  # the state association's, for reference
    assert Membership.objects.exclude(organization=None).exists()
    assert Membership.objects.filter(status=Status.ACTIVE).count() > Membership.objects.count() // 2
    assert Membership.objects.renewal_due(TODAY).exists()
    assert not MembershipTerm.objects.filter(end_date__lt=TODAY.replace(year=TODAY.year - 3)).exists()
    merge = PersonMerge.objects.get()
    assert resolve_person(merge.merged_uuid) == merge.survivor
    every_email = list(Person.objects.values_list("email_addresses__email", flat=True).exclude(email_addresses=None))
    assert every_email and all(
        e.lower().rsplit("@", 1)[1] in {"example.com", "example.org", "example.net"} for e in every_email
    )


def test_demo_terms_are_recorded_when_they_start():
    """#160: every term had today's recorded date, so "Renewals in 2026" counted every renewal ever."""
    demo.build(members=120, seed=1, today=TODAY)
    renewals = MembershipTerm.objects.filter(granted=MembershipTerm.Granted.RENEWAL)
    assert renewals.exists()
    assert not renewals.exclude(created_at__date=F("start_date")).exists()


def names() -> list[tuple[str, str]]:
    return list(Person.objects.order_by("member_number", "pk").values_list("given_name", "family_name"))


def test_the_same_seed_gives_the_same_people():
    found = []
    for _ in range(2):
        with transaction.atomic():
            demo.build(members=40, seed=9, today=TODAY)
            found.append(names())
            transaction.set_rollback(True)
    assert found[0] == found[1] and len(found[0]) > 40


def test_the_command_refuses_a_database_with_data():
    Person.objects.create(given_name="Ada", family_name="Quill")
    with pytest.raises(CommandError, match=r"people\.Person"):
        call_command("demo_data", "--members", "10", stdout=io.StringIO())
    assert Person.objects.count() == 1


def test_the_command_prints_counts_and_writes_an_import_file_the_importer_takes(tmp_path):
    out = io.StringIO()
    call_command("demo_data", "--members", "50", "--files", str(tmp_path), stdout=out)
    text = out.getvalue()
    assert "members: 50" in text and "association: Riverbend Area Association" in text
    assert setup.is_finished() and this_association().name == "Riverbend Area Association"  # D-0206
    before = Person.objects.count()

    out = io.StringIO()
    call_command(
        "import_file", "people", str(tmp_path / "people.csv"), "--user", demo.STAFF_EMAIL, "--suggest",
        "--match-on", "member_number", "--run", stdout=out,
    )  # fmt: skip
    counts = out.getvalue().splitlines()[-1]
    assert "'create': 6" in counts and "'update': 5" in counts and "'error': 1" in counts, counts
    assert Person.objects.count() == before + 6
    assert DuplicatePair.objects.filter(status=DuplicatePair.Status.OPEN).exists()
