# SPDX-License-Identifier: AGPL-3.0-or-later
"""Text for screen readers only: staff templates use Wagtail's `w-sr-only`. The portal's and website's
`visually-hidden` (and the old `visuallyhidden`) are not defined in the staff shell, so text marked with them showed
on the page (the member page's Edit and Remove links printed the whole address and ran into the next panel)."""

import re
from pathlib import Path

import pytest

import open_ams

SRC = Path(open_ams.__file__).parent
WRONG = re.compile(r"class=\"[^\"]*\b(visually-hidden|visuallyhidden)\b")


def _staff_templates():
    for path in SRC.rglob("templates/**/*.html"):
        parts = path.relative_to(SRC).parts
        if "staff" in parts or "dashboard" in parts:
            yield path


def test_staff_templates_use_the_wagtail_hidden_text_class():
    templates = list(_staff_templates())
    assert len(templates) > 20
    wrong = [str(path.relative_to(SRC)) for path in templates if WRONG.search(path.read_text())]
    assert wrong == []


@pytest.mark.django_db
def test_the_member_page_hides_the_value_in_its_contact_links():
    from open_ams.people.models import ContactKind, ContactType, EmailAddress, Person
    from tests.people.test_staff_edit import staff_client

    person = Person.objects.create(given_name="Ana", family_name="Rivera")
    kind = ContactType.objects.filter(kind=ContactKind.EMAIL).first()
    EmailAddress.objects.create(person=person, email="ana@example.org", type=kind)
    page = staff_client("membership").get(f"/admin/people/{person.pk}/").text
    assert '<span class="w-sr-only"> ana@example.org</span>' in page
