# SPDX-License-Identifier: AGPL-3.0-or-later
"""Axe checks on every portal page and the login pages in a real browser (D-0077, the definition of done D-0113).

Needs a Chromium for Playwright: ``uv run playwright install chromium`` (CI does), or point OPEN_AMS_CHROMIUM at a
Chromium binary. Without one the test is skipped locally and fails in CI. Leave it out with ``-m "not browser"``.
"""

import glob
import os
from pathlib import Path

import pytest
from django.urls import reverse

from open_ams.accounts.models import User
from open_ams.people.models import Address, ContactType, EmailAddress, Person

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

# WCAG 2.0, 2.1 and 2.2 at levels A and AA (D-0077).
WCAG = {"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]}}


def _chromium(default: str) -> str | None:
    candidates = [os.environ.get("OPEN_AMS_CHROMIUM", ""), default]
    candidates += sorted(glob.glob(str(Path.home() / ".cache/ms-playwright/chromium-*/chrome-linux64/chrome")))[::-1]
    return next((path for path in candidates if path and Path(path).is_file()), None)


@pytest.fixture
def browser(monkeypatch):
    sync_api = pytest.importorskip("playwright.sync_api")
    # Playwright runs an event loop in this thread; the test's own database calls are still synchronous.
    monkeypatch.setenv("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
    with sync_api.sync_playwright() as playwright:
        path = _chromium(playwright.chromium.executable_path)
        if path is None:
            if os.environ.get("CI"):
                pytest.fail("No Chromium for the accessibility check: run `uv run playwright install chromium`")
            pytest.skip("No Chromium for Playwright (uv run playwright install chromium, or set OPEN_AMS_CHROMIUM)")
        browser = playwright.chromium.launch(executable_path=path)
        yield browser
        browser.close()


def _member() -> Person:
    # After another transaction test's flush the starter contact types are gone, so make them when missing.
    types = {
        kind: ContactType.objects.get_or_create(kind=kind, code="home", defaults={"label": "Home"})[0]
        for kind in ("email", "address")
    }
    user = User.objects.create_user("ada@example.org")
    person = Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001", account=user)
    EmailAddress.objects.create(person=person, email="ada@example.org", type=types["email"], is_preferred=True)
    Address.objects.create(person=person, line1="12 Example Lane", locality="Sampleton", type=types["address"])
    return person


def _violations(page) -> list[str]:
    from axe_playwright_python.sync_playwright import Axe

    results = Axe().run(page, options=WCAG)
    return [f"{v['id']}: {node['target']}" for v in results.response["violations"] for node in v["nodes"]]


def _check(page, url: str, found: dict[str, list[str]]) -> None:
    response = page.goto(url)
    assert response is not None and response.status == 200, url
    if violations := _violations(page):
        found[url] = violations


def test_portal_and_login_pages_pass_axe(browser, live_server, client):
    person = _member()
    email = person.email_addresses.get()
    found: dict[str, list[str]] = {}

    anonymous = browser.new_page()
    for name in ("account_login", "account_request_login_code", "account_reset_password"):
        _check(anonymous, live_server.url + reverse(name), found)
    anonymous.close()

    client.force_login(person.account)
    context = browser.new_context(viewport={"width": 390, "height": 844})  # a phone first (D-0010)
    context.add_cookies([{"name": "sessionid", "value": client.cookies["sessionid"].value, "url": live_server.url}])
    page = context.new_page()
    urls = [
        reverse("portal:home"),
        reverse("portal:profile"),
        reverse("portal:edit_details"),
        reverse("portal:add_contact", args=["email_addresses"]),
        reverse("portal:add_contact", args=["addresses"]),
        reverse("portal:edit_contact", args=["email_addresses", email.pk]),
        reverse("portal:remove_contact", args=["email_addresses", email.pk]),
        reverse("account_email"),
        reverse("account_change_password"),
        reverse("mfa_index"),
    ]
    for url in urls:
        _check(page, live_server.url + url, found)

    # A form with errors: the messages must be tied to their fields.
    page.goto(live_server.url + reverse("portal:add_contact", args=["email_addresses"]))
    page.fill("input[name=email]", "not an address")
    page.click("button[type=submit]:not(.link-button)")
    assert page.locator(".errorlist").count() >= 1
    if violations := _violations(page):
        found["add email with errors"] = violations

    page.set_viewport_size({"width": 1280, "height": 900})
    _check(page, live_server.url + reverse("portal:profile"), found)
    context.close()

    assert not found, found
