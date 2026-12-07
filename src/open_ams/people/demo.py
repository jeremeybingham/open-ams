# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo people (D-0137): the federation, firms and their branch offices, members and other contacts with contact
points and relationships, a custom field, people entered twice (flagged by the matching rules, one pair merged and
one dismissed) and an example import file.

Leaves in ``demo.made``: ``association`` (this install's), ``members`` and ``contacts`` (lists of ``Person``),
``staff_people`` (the association's own employees), ``workplaces`` (firms and offices) and ``member_login`` (the
portal login of one member, ``demo-member@example.org``).
"""

import csv
import datetime
from typing import Any, TextIO

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db import connection

from open_ams.core.models import CustomFieldDefinition
from open_ams.demo import MEMBER_EMAIL, Demo, register
from open_ams.demo.words import FIRM_WORDS, PRACTICE_AREAS, SHORT_NAMES
from open_ams.people.duplicates import dismiss_pair, flag_duplicates
from open_ams.people.federation import store
from open_ams.people.merge import merge_people
from open_ams.people.models import (
    Address,
    ContactKind,
    ContactType,
    DuplicatePair,
    EmailAddress,
    Organization,
    Person,
    Phone,
    Relationship,
    RelationshipRole,
)

_BATCH = 2000
FIRST_MEMBER_NUMBER = 100001


class _Contacts:
    """Collects contact points for one bulk insert per kind."""

    def __init__(self, demo: Demo) -> None:
        self.demo = demo
        self.types = {
            (t.kind, t.code): t for t in ContactType.objects.filter(code__in=["home", "business", "mobile", "other"])
        }
        self.emails: list[EmailAddress] = []
        self.phones: list[Phone] = []
        self.addresses: list[Address] = []

    def add(self, owner: Person | Organization, name_parts: tuple[str, ...], *, business: bool) -> None:
        demo, key = self.demo, "person" if isinstance(owner, Person) else "organization"
        place = "business" if business else "home"
        if business or demo.chance(0.95):
            email_type = self.types[(ContactKind.EMAIL, "business" if business or demo.chance(0.4) else "home")]
            self.emails.append(
                EmailAddress(**{key: owner}, type=email_type, email=demo.email(*name_parts), is_preferred=True)
            )
            if not business and demo.chance(0.1):
                other = self.types[(ContactKind.EMAIL, "other")]
                self.emails.append(EmailAddress(**{key: owner}, type=other, email=demo.email(*name_parts)))
        if (business or demo.chance(0.85)) and (number := demo.phone()):
            phone_type = self.types[(ContactKind.PHONE, "business" if business else "mobile")]
            self.phones.append(
                Phone(**{key: owner}, type=phone_type, number=number, is_preferred=True, no_calls=demo.chance(0.03))
            )
        if business or demo.chance(0.9):
            self.addresses.append(
                Address(
                    **{key: owner},
                    type=self.types[(ContactKind.ADDRESS, place)],
                    is_preferred=True,
                    no_mail=demo.chance(0.05),
                    **demo.address(),
                )
            )

    def save(self) -> None:
        for model, rows in ((EmailAddress, self.emails), (Phone, self.phones), (Address, self.addresses)):
            model.objects.bulk_create(rows, batch_size=_BATCH)
            self.demo.count(str(model._meta.verbose_name_plural), len(rows))
        self.emails, self.phones, self.addresses = [], [], []


def _federation(demo: Demo, contacts: _Contacts) -> Organization:
    national = Organization.objects.create(
        name="National Association of Example Professionals", kind=Organization.Kind.ASSOCIATION
    )
    state = Organization.objects.create(
        name="Example State Association", kind=Organization.Kind.ASSOCIATION, parent=national
    )
    local = Organization.objects.create(
        name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION, parent=state
    )
    for association, slug in ((national, "naep"), (state, "esa"), (local, "riverbend")):
        contacts.add(association, ("info", slug), business=True)
    demo.count("associations", 3)
    store(local)  # this install's association (D-0206)
    return local


def _workplaces(demo: Demo, contacts: _Contacts) -> list[Organization]:
    firms = Organization.objects.bulk_create(
        [
            Organization(name=f"{demo.family_name()} {demo.rng.choice(FIRM_WORDS)}", kind=Organization.Kind.COMPANY)
            for _ in range(max(3, demo.members // 15))
        ],
        batch_size=_BATCH,
    )
    branches = Organization.objects.bulk_create(
        [
            Organization(name=f"{firm.name}, {town}", kind=Organization.Kind.OFFICE, parent=firm)
            for firm in firms
            if demo.chance(0.25)
            for town in demo.rng.sample(["North", "South", "East", "West", "Downtown"], demo.rng.randint(1, 3))
        ],
        batch_size=_BATCH,
    )
    for organization in (*firms, *branches):
        contacts.add(organization, ("office", organization.name.split()[0]), business=True)
    demo.count("firms", len(firms))
    demo.count("branch offices", len(branches))
    return [*firms, *branches]


def _person(demo: Demo, member_number: str | None, practice_area: CustomFieldDefinition) -> Person:
    given = demo.given_name()
    person = Person(member_number=member_number, given_name=given, family_name=demo.family_name())
    if demo.chance(0.3):
        person.middle_name = demo.given_name() if demo.chance(0.5) else f"{demo.given_name()[0]}."
    if given in SHORT_NAMES and demo.chance(0.4):
        person.preferred_name = SHORT_NAMES[given]
    if demo.chance(0.05):
        person.prefix = "Dr."
    if demo.chance(0.03):
        person.suffix = demo.rng.choice(("Jr.", "Sr.", "III"))
    if demo.chance(0.7):
        person.birth_date = demo.date_between(demo.years_ago(75), demo.years_ago(25))
    if demo.chance(0.6):
        person.custom = {practice_area.key: demo.rng.choice(practice_area.choices)}
    return person


def _relationships(
    demo: Demo, members: list[Person], contacts: list[Person], workplaces: list[Organization], association: Organization
) -> list[Person]:
    roles = {r.code: r for r in RelationshipRole.objects.all()}
    rows: list[Relationship] = []
    staff_at: dict[int, list[Person]] = {}
    for person in members:
        if not demo.chance(0.85):
            continue
        start = demo.date_between(demo.years_ago(20), demo.today)
        if demo.chance(0.15) and start > demo.years_ago(15):  # moved here from another firm
            earlier = demo.date_between(demo.years_ago(20), start)
            end = max(earlier, start - datetime.timedelta(days=1))
            rows.append(
                Relationship(
                    person=person,
                    organization=demo.rng.choice(workplaces),
                    role=roles["employee"],
                    start_date=earlier,
                    end_date=end,
                    is_primary=True,
                )
            )
        workplace = demo.rng.choice(workplaces)
        rows.append(
            Relationship(
                person=person, organization=workplace, role=roles["employee"], start_date=start, is_primary=True
            )
        )
        staff_at.setdefault(workplace.pk, []).append(person)
    by_pk = {w.pk: w for w in workplaces}
    for pk, people in staff_at.items():  # the first employee owns the firm; a larger office has a manager
        rows.append(Relationship(person=people[0], organization=by_pk[pk], role=roles["owner"]))
        if len(people) >= 3:
            rows.append(Relationship(person=people[1], organization=by_pk[pk], role=roles["office_manager"]))
    staff_people = contacts[: max(2, len(contacts) // 20)]
    for person in staff_people:
        rows.append(
            Relationship(
                person=person,
                organization=association,
                role=roles["employee"],
                start_date=demo.date_between(demo.years_ago(12), demo.today),
                is_primary=True,
            )
        )
    for person in contacts[len(staff_people) :]:
        if demo.chance(0.5):
            rows.append(
                Relationship(
                    person=person, organization=demo.rng.choice(workplaces), role=roles["contact"], is_primary=True
                )
            )
    Relationship.objects.bulk_create(rows, batch_size=_BATCH)
    demo.count("relationships", len(rows))
    return staff_people


def _swap_two_letters(text: str, demo: Demo) -> str:
    if len(text) < 4:
        return text
    i = demo.rng.randint(1, len(text) - 3)
    return text[:i] + text[i + 1] + text[i] + text[i + 2 :]


def _entered_twice(demo: Demo, members: list[Person], contacts: _Contacts) -> list[tuple[Person, Person]]:
    """People entered a second time (at an event, by another staff member): a short or misspelled name, the same
    email address in other case or the same phone. Returns (original, second record) pairs."""
    pairs = []
    for original in demo.rng.sample(members, min(len(members), max(2, demo.members // 100))):
        given = SHORT_NAMES.get(original.given_name, original.given_name)
        family = _swap_two_letters(original.family_name, demo) if demo.chance(0.5) else original.family_name
        twin = Person.objects.create(given_name=given, family_name=family)
        email = original.email_addresses.first()
        phone = original.phones.first()
        if email and (demo.chance(0.6) or not phone):
            contacts.emails.append(
                EmailAddress(person=twin, type=email.type, email=email.email.upper(), is_preferred=True)
            )
        elif phone:
            contacts.phones.append(Phone(person=twin, type=phone.type, number=phone.number, is_preferred=True))
        pairs.append((original, twin))
    demo.count("people entered twice", len(pairs))
    return pairs


def _import_file(demo: Demo, members: list[Person]) -> None:
    """An example people file for ``import_file`` (match on member number): updates of members (a new phone), new
    people, a new row like someone already there (flagged as a possible duplicate)
    and a row with a bad email address."""
    rows = []
    for person in demo.rng.sample(members, min(5, len(members))):
        rows.append([person.member_number, person.given_name, person.family_name, "", demo.phone() or "", "", "", ""])
    last = FIRST_MEMBER_NUMBER + demo.members
    for n in range(5):
        given, family = demo.given_name(), demo.family_name()
        town = demo.address()
        rows.append(
            [str(last + n), given, family, demo.email(given, family), demo.phone() or "", town["line1"],
             town["locality"], town["postal_code"]]
        )  # fmt: skip
    like = members[0]
    email = like.email_addresses.first()
    rows.append([str(last + 5), like.given_name, like.family_name, email.email if email else "", "", "", "", ""])
    given, family = demo.given_name(), demo.family_name()
    rows.append([str(last + 6), given, family, f"{given.lower()} at example.org", "", "", "", ""])

    def write(out: TextIO) -> None:
        writer = csv.writer(out)
        writer.writerow(
            ["Member #", "First name", "Last name", "Email address", "Phone", "Address line 1", "City or town",
             "Postal code"]
        )  # fmt: skip
        writer.writerows(rows)

    demo.add_file("people.csv", write)


def _member_login() -> Any:
    """A portal login for the first member left after the merge: ``demo-member@example.org``, no usable password."""
    person = Person.objects.filter(member_number__isnull=False).order_by("member_number").first()
    person.account = get_user_model().objects.create_user(MEMBER_EMAIL)  # no usable password
    person.save(update_fields=["account", "updated_at"])
    return person.account


@register(
    "people",
    fills=[
        "people.Person",
        "people.Organization",
        "people.Relationship",
        "people.EmailAddress",
        "people.Phone",
        "people.Address",
        "people.DuplicatePair",
        "people.PersonMerge",
        "people.ThisAssociation",
        "core.CustomFieldDefinition",
    ],
)
def build(demo: Demo) -> None:
    contacts = _Contacts(demo)
    association = _federation(demo, contacts)
    workplaces = _workplaces(demo, contacts)
    practice_area = CustomFieldDefinition.objects.create(
        record_kind=ContentType.objects.get_for_model(Person),
        key="practice_area",
        label="Practice area",
        type=CustomFieldDefinition.Type.CHOICE,
        choices=list(PRACTICE_AREAS),
        # Members keep their own practice area up to date in the portal (D-0106).
        see=["staff", "member", "sync"],
        edit=["staff", "member", "sync"],
    )
    demo.count("custom fields", 1)

    numbers = [str(FIRST_MEMBER_NUMBER + i) for i in range(demo.members)]
    people = [_person(demo, number, practice_area) for number in numbers]
    people += [_person(demo, None, practice_area) for _ in range(max(2, demo.members // 10))]
    people = Person.objects.bulk_create(people, batch_size=_BATCH)
    members, others = people[: demo.members], people[demo.members :]
    demo.count("members", len(members))
    demo.count("other people", len(others))
    for person in people:
        contacts.add(person, (person.given_name, person.family_name), business=False)
    contacts.save()
    staff_people = _relationships(demo, members, others, workplaces, association)

    twins = _entered_twice(demo, members, contacts)
    contacts.save()
    with connection.cursor() as cursor:
        # Rows added in this transaction: the planner needs fresh statistics to use the trigram index, and the index
        # its pending list merged (as a vacuum would), or the name scan takes minutes instead of seconds.
        for model in (Person, EmailAddress, Phone):
            cursor.execute(f"ANALYZE {model._meta.db_table}")
        cursor.execute("SELECT gin_clean_pending_list('people_person_name_trgm'::regclass)")
    demo.count("possible duplicates flagged", flag_duplicates())
    open_pairs = DuplicatePair.objects.filter(status=DuplicatePair.Status.OPEN)
    original, twin = twins[0]
    merge_people(original, twin, by=demo.staff)
    demo.count("merges", 1)
    if (pair := open_pairs.order_by("pk").first()) is not None:
        dismiss_pair(pair, by=demo.staff)

    _import_file(demo, members)
    member_login = _member_login()
    demo.made.update(
        member_login=member_login,
        association=association,
        members=members,
        contacts=others,
        staff_people=staff_people,
        workplaces=workplaces,
    )
