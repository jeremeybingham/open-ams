# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo groups (D-0137): the board with yearly officer terms for three years, committees with a subcommittee,
chapters (one per 1,500 members), interest groups with open-ended terms and a dissolved task force.

Reads ``members`` and ``staff_people`` from the people step; leaves ``groups`` in ``demo.made``.
"""

import datetime

from open_ams.demo import Demo, register
from open_ams.demo.words import TOWNS
from open_ams.groups.models import Group, GroupMembership, GroupType, Position

COMMITTEES = ("Education", "Membership", "Finance", "Governance", "Communications", "Awards")
OFFICERS = ("chair", "vice_chair", "secretary", "treasurer")


@register("groups", fills=["groups.Group", "groups.GroupMembership"])
def build(demo: Demo) -> None:
    members, staff_people = demo.made["members"], demo.made["staff_people"]
    types = {t.code: t for t in GroupType.objects.all()}
    positions = {p.code: p for p in Position.objects.all()}
    year = demo.today.year
    terms: list[GroupMembership] = []

    def group(name: str, kind: str, visibility: str, **fields) -> Group:
        return Group.objects.create(name=name, type=types[kind], visibility=visibility, **fields)

    def seat(g: Group, people: list, codes: list[str], start: datetime.date | None, end: datetime.date | None) -> None:
        for person, code in zip(people, codes, strict=False):
            terms.append(
                GroupMembership(group=g, person=person, position=positions[code], start_date=start, end_date=end)
            )

    def yearly(g: Group, officers: tuple[str, ...], size: int, years: range) -> None:
        for y in years:
            people = demo.rng.sample(members, min(len(members), size))
            codes = [*officers, *["member"] * (size - len(officers))]
            seat(g, people, codes, datetime.date(y, 1, 1), datetime.date(y, 12, 31))

    board = group(
        "Board of Directors", "board", Group.Visibility.PUBLIC, start_date=datetime.date(year - 30, 1, 1),
        description="Elected each year at the annual meeting.",
    )  # fmt: skip
    yearly(board, OFFICERS, 9, range(year - 2, year + 1))
    seat(board, staff_people[:1], ["staff_liaison"], datetime.date(year - 2, 1, 1), None)
    groups = [board]

    for name in COMMITTEES:
        committee = group(f"{name} Committee", "committee", Group.Visibility.MEMBERS)
        yearly(committee, ("chair", "vice_chair"), demo.rng.randint(5, 11), range(year - 1, year + 1))
        groups.append(committee)
    scholarships = group("Scholarship Subcommittee", "committee", Group.Visibility.STAFF, parent=groups[1])
    yearly(scholarships, ("chair",), 4, range(year, year + 1))
    groups.append(scholarships)

    towns = [town for town, _postal in TOWNS]
    for n in range(max(1, demo.members // 1500)):
        name = f"{towns[n % len(towns)]} Chapter" + (f" {n // len(towns) + 1}" if n >= len(towns) else "")
        chapter = group(name, "chapter", Group.Visibility.PUBLIC)
        yearly(
            chapter, ("chair", "vice_chair", "secretary"), min(30, max(3, demo.members // 200)), range(year, year + 1)
        )
        groups.append(chapter)

    for name in ("Young Professionals Network", "Technology Interest Group"):
        interest = group(name, "interest_group", Group.Visibility.MEMBERS)
        people = demo.rng.sample(members, min(len(members), max(3, demo.members // 50)))
        for person in people:
            seat(interest, [person], ["member"], demo.date_between(demo.years_ago(4), demo.today), None)
        groups.append(interest)

    start, end = datetime.date(year - 2, 3, 1), datetime.date(year - 1, 6, 30)
    task_force = group("Bylaws Review Task Force", "task_force", Group.Visibility.STAFF, start_date=start, end_date=end)
    seat(task_force, demo.rng.sample(members, min(len(members), 5)), ["chair", *["member"] * 4], start, end)
    groups.append(task_force)

    GroupMembership.objects.bulk_create(terms, batch_size=2000)
    demo.count("groups", len(groups))
    demo.count("group terms", len(terms))
    demo.made["groups"] = groups
