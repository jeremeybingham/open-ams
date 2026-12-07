# SPDX-License-Identifier: AGPL-3.0-or-later
"""The setup screen (D-0206) in a real browser: no axe violations (D-0077) and no Content Security Policy violations
(D-0143), both on the form and on the refusal page."""

import pytest
from django.urls import reverse

from open_ams.setup import service

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]

WCAG = {"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]}}


def test_the_setup_screen_passes_axe_and_the_csp(browser, live_server):
    from axe_playwright_python.sync_playwright import Axe

    token = service.new_token()
    page = browser.new_page()
    csp: list[str] = []
    page.on("console", lambda m: csp.append(m.text) if "Content Security Policy" in m.text else 0)
    found = {}
    for url, status in (
        (f"{reverse('setup:start')}?token=wrong", 403),
        (f"{reverse('setup:start')}?token={token}", 200),
    ):
        response = page.goto(live_server.url + url)
        assert response is not None and response.status == status, url
        page.wait_for_load_state("networkidle")
        results = Axe().run(page, options=WCAG)
        found[url] = [f"{v['id']}: {n['target']}" for v in results.response["violations"] for n in v["nodes"]]
    assert page.locator("input[name=name]").count() == 1
    page.close()
    assert csp == [] and found == {url: [] for url in found}
