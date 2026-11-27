# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fixtures shared by test modules.

``browser``: a Chromium through Playwright for the tests marked ``browser``. Needs ``uv run playwright install
chromium`` (CI does), or OPEN_AMS_CHROMIUM pointing at a Chromium binary. Without one the test is skipped locally and
fails in CI. Leave those tests out with ``-m "not browser"``.
"""

import glob
import os
from pathlib import Path

import pytest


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
