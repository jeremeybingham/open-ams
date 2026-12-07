# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo notes and tasks (D-0137, #187): a few invented notes on members and offices (some pinned) and tasks for the demo
staff member, some overdue, some done, most about a member.

Reads ``members`` and ``workplaces`` from the people step.
"""

import datetime

from django.utils import timezone

from open_ams.demo import Demo, register
from open_ams.staffwork import links
from open_ams.staffwork.models import Note, Task

NOTES = (
    "Called about the renewal; wants the invoice sent to the office.",
    "Asked for the board's meeting dates.",
    "Moved to a new brokerage in the spring; check the office record.",
    "Prefers email over phone.",
    "Volunteered for the education committee.",
)
TASKS = (
    "Call about the unpaid invoice",
    "Send the welcome packet",
    "Check the license number",
    "Follow up on the application",
    "Confirm the new office address",
)


@register("staffwork", fills=["staffwork.Note", "staffwork.Task"])
def build(demo: Demo) -> None:
    members, workplaces = demo.made["members"], demo.made["workplaces"]
    user = demo.staff.user
    notes = []
    for person in demo.rng.sample(members, max(1, min(len(members), len(members) // 20))):
        notes.append(Note(person=person, author=user, body=demo.rng.choice(NOTES), pinned=demo.rng.random() < 0.2))
    for organization in workplaces[: max(1, len(workplaces) // 20)]:
        notes.append(Note(organization=organization, author=user, body=demo.rng.choice(NOTES)))
    Note.objects.bulk_create(notes)

    person_type = links.content_type(members[0])
    tasks = []
    for _ in range(max(3, min(len(members), len(members) // 40))):
        due = demo.today + datetime.timedelta(days=demo.rng.randint(-20, 30))
        done = demo.rng.random() < 0.3
        tasks.append(
            Task(
                title=demo.rng.choice(TASKS),
                assignee=user,
                due_date=due,
                link_type=person_type,
                link_id=demo.rng.choice(members).pk,
                created_by=user,
                done_at=timezone.now() - datetime.timedelta(days=1) if done else None,
                done_by=user if done else None,
            )
        )
    Task.objects.bulk_create(tasks)
    demo.count("notes", len(notes))
    demo.count("tasks", len(tasks))
