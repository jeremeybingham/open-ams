# Testing notes

How the test suite is set up and the traps that have bitten before. Commands are in [`commands.md`](commands.md).

## Running tests

- `tools/check.sh` is the whole gate; it takes over ten minutes with the browser tests, so run it in the background
  and read its log with `tail` (piping it through `head` kills it with SIGPIPE mid-run).
- One file: `DATABASE_URL=postgres://open_ams:open_ams@localhost:5432/open_ams SECRET_KEY=x uv run pytest FILE -q`.
  Put the variables inline on the command: they do not carry between shells, and zsh does not word-split `env $VAR cmd`.
- `--reuse-db` after a transaction test can leave starter data missing and fail unrelated tests (imports, demo):
  use `--create-db` when that happens (#183).
- `-W error::DeprecationWarning` on a suite shows new deprecations before CI does.

## Browser tests

Browser tests (marker `browser`; the `browser` fixture is in `tests/conftest.py`) run axe on the portal and login pages
(`tests/portal/test_accessibility.py`, D-0077, D-0142) and fail on any Content Security Policy violation on portal,
login and staff pages (`tests/core/test_csp_browser.py`, D-0143) in Playwright's Chromium. Locally they skip when no Chromium is found; set `OPEN_AMS_CHROMIUM` to a
Chromium binary or run `uv run playwright install chromium`. In CI (`CI` set) a missing browser fails the test.
`uv run pytest -m "not browser"` leaves them out.
A change to what is checked, or a known accessibility limitation fixed or found, updates `ACCESSIBILITY.md`.

- Playwright's Chromium is found in `~/.cache/ms-playwright` even when its build number differs from the one the
  installed Playwright wants, or through `OPEN_AMS_CHROMIUM`.
- New inline scripts or styles, or calls to other sites, fail `tests/core/test_csp_browser.py` (D-0143); add a new
  page to its URL lists.
- Transaction browser tests that create images need the root `Collection` remade after the flush (`_site()` in
  `tests/website/test_accessibility.py`).
- Full-page Playwright screenshots of `/admin/` stop at the window height: scroll an element into view. On staff pages
  the first form is the sidebar search and the logout button: scope clicks to `main`.
- Login and email-confirm codes in the dev Mailpit (`localhost:8025/api/v1/search`) look like `ABCD-EFGH`; `/join/`
  codes are six digits. A second login within 10 s of an unconfirmed one shows "Too many failed login attempts"
  (allauth's confirm-email limit).

## Fixtures and helpers

- Staff tests that open `/admin/` need a second factor: `tests.helpers.with_mfa(user)`. TOTP codes:
  `totp_code(secret)` in `tests/accounts/test_logins.py` (waits out the end of a window; #190).
- `transaction=True` tests (worker tests) run after a flush that removes data-migration rows (starter contact types,
  code lists): call `tests.helpers.starter_code_lists()` when a test needs them. The same flush is why pytest-xdist
  was dropped (#113).
- The Django test client skips CSRF checks: a test of a new staff or portal form uses
  `Client(enforce_csrf_checks=True)` (the #119 bug got past the tests that way).
- Wagtail admin views turn `PermissionDenied` into a 302 redirect: tests of refusals check that nothing changed, not
  the status code.
- Do not mix pytest-django's `settings` fixture with a fixture that yields inside `override_settings` (the `here`
  fixtures): its teardown restores a snapshot holding the override and leaks it into later tests. Use
  `override_settings` in the test body.
- Queued mail: call `notifications.service.deliver(message.pk)` before reading `mail.outbox`.
- Documents tests set `MEDIA_ROOT` to `tmp_path`. WeasyPrint without HarfBuzz-Subset gives a DeprecationWarning
  locally; the image has it.
- JSONB stores dict keys reordered (shorter first): tests must not rely on the order of `run.columns`.
- Sidebar items in tests: `admin_menu.render_component(request)`.

## Website

- Website URLs (`open_ams/website/urls.py`) are a `URLPattern` subclass that matches only `/` while `OPEN_AMS_WEBSITE`
  is off; tests turn it on with `override_settings(WEBSITE=True)` in the test body. A transaction test rebuilds the
  site with `website.0002_home_page.create_home_page(apps, editor)` (see `tests/website/test_accessibility.py`).
- Blocks that call oEmbed are tested with `get_embed` monkeypatched in both `wagtail.embeds.embeds` and
  `open_ams.website.blocks` (see `tests/website/test_pages.py`); tests never reach YouTube or Vimeo.

## Code traps

- `makemigrations` output and empty `__init__.py` files lack the SPDX line: add it, or `reuse lint` fails. `reuse lint`
  misses git-ignored files inside untracked folders: `git add` a new folder before `tools/check.sh`.
- ruff RUF001-003 refuse en dashes in strings, docstrings and comments: write `"\u2013"` (see `years.DASH`).
- Django Ninja deprecates `return (code, body)`: return `ninja.Status(code, body)`; in `api/v1.py` it is imported as
  `NinjaStatus` because `Status` there is the memberships enum (#181).
- Django 6.1 sets email through `MAILERS`, not `EMAIL_*`.
- Wagtail also owns `/admin/groups/`, `/admin/users/` and others: pick a distinct mount for a new admin URL include.
  A Wagtail viewset's URL namespace is the name given to it (`membership_types:index`, not `membershiptype:`). A
  Wagtail setting's menu item name is its slugified verbose name unless `register_setting(name=...)` sets it.
- Staff templates hide screen-reader text with Wagtail's `w-sr-only`; `visually-hidden` exists only in the portal and
  website CSS (a #215 test guards it).
- Searching installed packages: `rg` skips `.venv` (git-ignored), so use `rg -uu` there.
