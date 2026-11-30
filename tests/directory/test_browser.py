# SPDX-License-Identifier: AGPL-3.0-or-later
"""The directory's pages in a real browser (#133, D-0077, D-0143): the portal page, the snippet and the website page
pass the axe check with no Content Security Policy violation. Uses the ``browser`` fixture from
``tests/conftest.py``. Names are invented."""

import datetime

import pytest
from django.test import override_settings
from django.urls import reverse

from tests.helpers import starter_code_lists
from tests.website.test_accessibility import WCAG, _site

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]


def test_directory_pages_pass_axe_without_csp_violations(browser, live_server, client):
    from axe_playwright_python.sync_playwright import Axe

    from open_ams.accounts.models import User
    from open_ams.directory.models import DirectorySettings
    from open_ams.memberships.models import Membership, MembershipType
    from open_ams.people.models import ContactType, EmailAddress, Organization, Person
    from open_ams.website.models import DirectoryPage, HomePage

    starter_code_lists()
    _site()
    HomePage.objects.get().add_child(instance=DirectoryPage(title="Find a member", slug="find"))
    association = Organization.objects.create(name="Harbour Keepers Association", kind=Organization.Kind.ASSOCIATION)
    regular = MembershipType.objects.create(code="regular", label="Regular", benefits=["directory"])
    email = ContactType.objects.get(kind="email", code="home")
    user = User.objects.create_user("ada@example.org", password="a long passphrase here")
    for n, family in enumerate(("Quill", "Rook", "Stone")):
        who = Person.objects.create(given_name="Ada", family_name=family, account=user if n == 0 else None)
        EmailAddress.objects.create(person=who, email=f"ada{n}@example.org", type=email, is_preferred=True)
        Membership.objects.create(
            type=regular, person=who, association=association, joined_on=datetime.date(2025, 1, 1)
        )
    config = DirectorySettings.load()
    config.enabled, config.fields, config.public_fields = (
        True,
        ["name", "email_addresses.email", "memberships.type"],
        ["name"],
    )
    config.save()

    client.force_login(user)
    context = browser.new_context()
    context.add_cookies([{"name": "sessionid", "value": client.cookies["sessionid"].value, "url": live_server.url}])
    page = context.new_page()
    csp_errors: list[str] = []
    page.on("console", lambda m: csp_errors.append(m.text) if "Content Security Policy" in m.text else 0)
    found: dict[str, list[str]] = {}
    paths = [
        reverse("directory_portal:directory"),
        reverse("directory_portal:directory") + "?q=quill&type=regular",
        reverse("portal:profile"),
        reverse("directory_public:embed"),
        "/find/",
    ]
    with override_settings(WEBSITE=True, ASSOCIATION_UUID=association.uuid):
        for path in paths:
            response = page.goto(live_server.url + path)
            assert response is not None and response.status == 200, path
            page.wait_for_load_state("networkidle")
            results = Axe().run(page, options=WCAG)
            violations = [f"{v['id']}: {n['target']}" for v in results.response["violations"] for n in v["nodes"]]
            if violations:
                found[path] = violations
    context.close()
    assert not found and not csp_errors, (found, csp_errors)
