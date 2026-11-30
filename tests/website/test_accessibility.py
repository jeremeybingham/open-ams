# SPDX-License-Identifier: AGPL-3.0-or-later
"""Website pages in a real browser (D-0077, D-0143, D-0185): the axe check and no Content Security Policy violation.
Uses the ``browser`` fixture from ``tests/conftest.py``. Each page type adds its page here (#127, #134)."""

import importlib

import pytest
from django.apps import apps
from django.db import connection
from django.test import override_settings
from wagtail.models import Collection, Locale, Page

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

WCAG = {"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]}}


def _site() -> None:
    # A transaction test's flush removes the page tree, Site and root collection the migrations made: make them again.
    if not Collection.objects.exists():
        Collection.add_root(name="Root")
    if not Page.objects.exists():
        Page.add_root(instance=Page(title="Root", locale=Locale.objects.get_or_create(language_code="en")[0]))
    with connection.schema_editor() as editor:
        importlib.import_module("open_ams.website.migrations.0002_home_page").create_home_page(apps, editor)


def _pages() -> None:
    from wagtail.images.models import Image
    from wagtail.images.tests.utils import get_test_image_file
    from wagtail.rich_text import RichText

    from open_ams.website.models import (
        ContentPage,
        FooterSettings,
        FormField,
        FormPage,
        HomePage,
        NewsIndexPage,
        NewsPost,
        SectionPage,
    )

    home = HomePage.objects.get()
    text = ("rich_text", RichText('<h2>About</h2><p>Some text with <a href="/">a link</a>.</p>'))
    cta = (
        "call_to_action",
        {"heading": "Join us", "text": "It is easy.", "link": {"label": "", "page": home, "url": ""}},
    )
    section = home.add_child(instance=SectionPage(title="About us", slug="about", intro="Who we are.", body=[text]))
    photo = Image.objects.create(title="Lamp", file=get_test_image_file())
    images = [
        ("image", {"image": photo, "alt": "The old lamp room", "decorative": False, "caption": "Before 1900."}),
        ("image", {"image": photo, "alt": "", "decorative": True, "caption": ""}),
    ]
    section.add_child(
        instance=ContentPage(title="Our history", slug="history", show_in_menus=True, body=[text, *images, cta])
    )
    news = home.add_child(instance=NewsIndexPage(title="News", slug="news", intro="What we do."))
    for n in range(12):
        news.add_child(instance=NewsPost(title=f"Item {n}", slug=f"item-{n}", summary="A short summary.", body=[text]))
    FooterSettings.objects.update_or_create(defaults={"address": "1 Main St", "phone": "+1 555 0100"})
    contact = home.add_child(instance=FormPage(title="Contact us", slug="contact", intro=[text]))
    fields = (
        ("Your name", "singleline", ""),
        ("Email", "email", "We answer here."),
        ("Topic", "dropdown", ""),
        ("Message", "multiline", ""),
        ("Send me the newsletter", "checkbox", ""),
    )
    for n, (label, kind, help_text) in enumerate(fields):
        FormField.objects.create(
            page=contact, sort_order=n, label=label, field_type=kind, required=n < 2, help_text=help_text,
            choices="Membership\nEvents" if kind == "dropdown" else "",
        )  # fmt: skip


@pytest.mark.parametrize(
    "path",
    ["/", "/about/", "/about/history/", "/news/", "/news/?page=2", "/news/item-3/", "/search/?q=item", "/contact/"],
)
def test_website_pages_pass_axe_without_csp_violations(browser, live_server, path, tmp_path):
    from axe_playwright_python.sync_playwright import Axe

    page = browser.new_page()
    csp_errors: list[str] = []
    page.on("console", lambda m: csp_errors.append(m.text) if "Content Security Policy" in m.text else 0)
    with override_settings(WEBSITE=True, MEDIA_ROOT=tmp_path):
        _site()
        _pages()
        response = page.goto(live_server.url + path)
        assert response is not None and response.status == 200
        page.wait_for_load_state("networkidle")
        results = Axe().run(page, options=WCAG)
    violations = [f"{v['id']}: {node['target']}" for v in results.response["violations"] for node in v["nodes"]]
    page.close()
    assert not violations and not csp_errors, (violations, csp_errors)


def test_the_members_only_refusal_passes_axe_without_csp_violations(browser, live_server, client):
    """The friendly page a signed-in person without access sees (#130)."""
    from axe_playwright_python.sync_playwright import Axe

    from open_ams.accounts.models import User
    from open_ams.groups.models import Group, GroupType
    from open_ams.memberships.models import MembershipType
    from open_ams.website.models import HomePage, MembersOnly, SectionPage

    _site()
    section = HomePage.objects.get().add_child(instance=SectionPage(title="Keepers", slug="keepers", intro="Rota."))
    rule = MembersOnly.objects.create(page=section)
    rule.membership_types.set([MembershipType.objects.create(code="regular", label="Regular")])
    board_type, _made = GroupType.objects.get_or_create(code="board", defaults={"label": "Board"})
    rule.groups.set([Group.objects.create(name="Lamp Board", type=board_type, visibility="members")])
    client.force_login(User.objects.create_user("una@example.org", password="a long passphrase here"))
    context = browser.new_context()
    context.add_cookies([{"name": "sessionid", "value": client.cookies["sessionid"].value, "url": live_server.url}])
    page = context.new_page()
    csp_errors: list[str] = []
    page.on("console", lambda m: csp_errors.append(m.text) if "Content Security Policy" in m.text else 0)
    with override_settings(WEBSITE=True):
        response = page.goto(live_server.url + "/keepers/")
        assert response is not None and response.status == 403
        page.wait_for_load_state("networkidle")
        results = Axe().run(page, options=WCAG)
    violations = [f"{v['id']}: {node['target']}" for v in results.response["violations"] for node in v["nodes"]]
    context.close()
    assert not violations and not csp_errors, (violations, csp_errors)


def test_the_form_thank_you_page_passes_axe_without_csp_violations(browser, live_server, tmp_path):
    """What a visitor sees after sending a form (#131, #134), reached by filling the form in the browser."""
    from axe_playwright_python.sync_playwright import Axe

    page = browser.new_page()
    csp_errors: list[str] = []
    page.on("console", lambda m: csp_errors.append(m.text) if "Content Security Policy" in m.text else 0)
    with override_settings(WEBSITE=True, MEDIA_ROOT=tmp_path, WEBSITE_FORM_MIN_SECONDS=0):
        _site()
        _pages()
        page.goto(live_server.url + "/contact/")
        page.get_by_label("Your name").fill("Una Example")
        page.get_by_label("Email").fill("una@example.org")
        with page.expect_navigation():
            page.locator("main form button[type=submit], main form input[type=submit]").first.click()
        assert "Your name" not in page.content()
        page.wait_for_load_state("networkidle")
        results = Axe().run(page, options=WCAG)
    violations = [f"{v['id']}: {node['target']}" for v in results.response["violations"] for node in v["nodes"]]
    page.close()
    assert not violations and not csp_errors, (violations, csp_errors)


def test_an_editor_sees_the_content_checker_without_csp_violations(browser, live_server, tmp_path):
    """Wagtail's user bar with its accessibility checker on public pages for editors (#134)."""
    from axe_playwright_python.sync_playwright import Axe
    from django.contrib.auth.models import Group as Role
    from django.test import Client

    from open_ams.accounts.models import User
    from tests.helpers import with_mfa

    page_errors: list[str] = []
    with override_settings(WEBSITE=True, MEDIA_ROOT=tmp_path):
        _site()
        _pages()
        user = User.objects.create_user("nell@example.org", password="a long passphrase here", is_staff=True)
        user.groups.add(Role.objects.get(role__starter="website_editor"))
        client = Client()
        client.force_login(with_mfa(user))
        context = browser.new_context()
        cookie = client.cookies["sessionid"].value
        context.add_cookies([{"name": "sessionid", "value": cookie, "url": live_server.url}])
        page = context.new_page()
        page.on("console", lambda m: page_errors.append(m.text) if "Content Security Policy" in m.text else 0)
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        response = page.goto(live_server.url + "/about/history/")
        assert response is not None and response.status == 200
        page.wait_for_load_state("networkidle")
        userbar = page.locator("wagtail-userbar")
        assert userbar.count() == 1
        page.locator("#wagtail-userbar-trigger").click()
        page.locator("#checker-trigger").click()  # runs Wagtail's checker (axe) and opens its results
        page.locator("#checker-results").wait_for()
        results = Axe().run(page, options=WCAG)
    violations = [f"{v['id']}: {node['target']}" for v in results.response["violations"] for node in v["nodes"]]
    context.close()
    assert not violations and not page_errors, (violations, page_errors)


def test_the_first_tab_reaches_the_skip_link_and_it_moves_focus_to_the_content(browser, live_server, tmp_path):
    """Keyboard use (#134): the skip link comes first and takes focus past the header."""
    page = browser.new_page()
    with override_settings(WEBSITE=True, MEDIA_ROOT=tmp_path):
        _site()
        _pages()
        page.goto(live_server.url + "/about/history/")
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.className") == "skip-link"
        assert page.evaluate("getComputedStyle(document.activeElement).outlineStyle") != "none"
        page.keyboard.press("Enter")
        assert page.evaluate("document.activeElement.id") == "main"
    page.close()
