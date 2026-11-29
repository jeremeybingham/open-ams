# SPDX-License-Identifier: AGPL-3.0-or-later
"""Website pages in a real browser (D-0077, D-0143, D-0185): the axe check and no Content Security Policy violation.
Uses the ``browser`` fixture from ``tests/conftest.py``. Each page type adds its page here (#127, #134)."""

import importlib

import pytest
from django.apps import apps
from django.db import connection
from django.test import override_settings
from wagtail.models import Locale, Page

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

WCAG = {"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]}}


def _site() -> None:
    # A transaction test's flush removes the page tree and Site the migrations made: make them again.
    if not Page.objects.exists():
        Page.add_root(instance=Page(title="Root", locale=Locale.objects.get_or_create(language_code="en")[0]))
    with connection.schema_editor() as editor:
        importlib.import_module("open_ams.website.migrations.0002_home_page").create_home_page(apps, editor)


def test_home_page_passes_axe_without_csp_violations(browser, live_server):
    from axe_playwright_python.sync_playwright import Axe

    _site()
    page = browser.new_page()
    csp_errors: list[str] = []
    page.on("console", lambda m: csp_errors.append(m.text) if "Content Security Policy" in m.text else 0)
    with override_settings(WEBSITE=True):
        response = page.goto(live_server.url + "/")
        assert response is not None and response.status == 200
        page.wait_for_load_state("networkidle")
        results = Axe().run(page, options=WCAG)
    violations = [f"{v['id']}: {node['target']}" for v in results.response["violations"] for node in v["nodes"]]
    page.close()
    assert not violations and not csp_errors, (violations, csp_errors)
