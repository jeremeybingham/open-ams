<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Accessibility

open-ams is used by association staff, by members in the portal and by the public on an association's website. Some
of them use a keyboard only, a screen reader, magnification or voice control, and we want all of them to be able to
use it. This file says what we aim for, what we check, what we know is missing and how to tell us about a barrier.

## Our target

We aim for **WCAG 2.2 level AA** in the parts of open-ams we build: the member portal, the login pages, the public
website and directory, and the staff views we add (decision D-0077 in [`docs/decisions.md`](docs/decisions.md)).

This is a target, not a claim of conformance. No one has yet made a full evaluation of open-ams against WCAG 2.2.

The staff shell is Wagtail's admin, a separate project that also aims for WCAG 2.2 AA. Barriers in Wagtail's own
screens are best reported to [Wagtail](https://github.com/wagtail/wagtail); tell us too, so we can track them.

An association that installs open-ams can change its theme and override templates (see
[`docs/theming.md`](docs/theming.md)). The theme settings refuse colour pairs with too little contrast, but we cannot
check templates an association writes itself.

## What we check

- **Automated, on every pull request:** the browser tests run [axe](https://github.com/dequelabs/axe-core) (WCAG 2.0
  to 2.2, A and AA rules) in Chromium on the portal and login pages, every website page type, website forms and
  their thank-you page, search, the members-only refusal page, the directory pages and the editor's user bar. A
  keyboard test checks that the skip link comes first and moves focus.
- **In the editor (website):** images need alt text unless the editor marks them decorative; headings below the page
  title must not skip a level or be empty (a warning on saving a draft, and publishing is refused); editors get
  Wagtail's accessibility checker on public pages (D-0194).
- **By hand, before each release:** a keyboard-only and screen reader pass (NVDA on Windows or VoiceOver on macOS)
  and a check at 200% zoom and a 320-pixel-wide window. The steps are in
  [`docs/plan/09-experience-and-reporting.md`](docs/plan/09-experience-and-reporting.md) (section 7.11).

## Supported environments

- **Browsers:** current versions of Chrome, Edge, Firefox and Safari, on desktop and mobile. The automated tests
  run in Chromium only.
- **Input:** keyboard and pointer (mouse, touch).
- **Assistive technology:** NVDA with Firefox or Chrome on Windows, VoiceOver with Safari on macOS and iOS. Others
  should work; tell us if they do not.

## Known limitations

- The manual keyboard and screen reader pass has not yet been done on the website templates.
- The staff views we build on top of Wagtail's admin are not yet covered by the axe tests (only by the Content
  Security Policy tests).
- The website's heading check reads the blocks editors fill in, not the finished page, and is applied in the page
  editor only: a page approved through a workflow from the dashboard is not checked again.
- Videos embedded from YouTube or Vimeo use those sites' players; captions are up to whoever published the video.

Barriers we know about are tracked as issues with the
[`accessibility` label](https://github.com/jeremeybingham/open-ams/labels/accessibility).

## Reporting a barrier

If something in open-ams is hard or impossible for you to use, please
[open an issue](https://github.com/jeremeybingham/open-ams/issues/new?labels=accessibility) with the
`accessibility` label. Tell us:

- the page or screen (an address or a description is fine),
- what you were trying to do and what got in the way,
- if you like, the browser, device and assistive technology you use.

You do not need to tell us about any disability, and you do not need to send screenshots or recordings. Use invented
data, never real member data. If you use open-ams through your association, you can also report it to them; they
can pass it on to us.

## What happens next

- We acknowledge a report within **7 days**.
- We triage it: confirm the barrier, give it a severity (a barrier that blocks a task comes first) and keep the
  issue as the place to follow it.
- We say on the issue when we expect a fix, and close it when the fix is released, naming the release in
  [`CHANGELOG.md`](CHANGELOG.md).

## For contributors

The rules are in [`AGENTS.md`](AGENTS.md); they apply to people and to coding agents alike. In short:

- Use semantic HTML: real buttons and links, labels tied to form fields, landmarks, one `h1` per page and headings in
  order. Add ARIA only when HTML has no element for the job.
- Everything works with a keyboard, focus is always visible, and nothing traps it.
- Colours come from the theme's custom properties so the contrast checks apply.
- A new page or template gets an axe check in the browser tests (`tests/portal/test_accessibility.py` or
  `tests/website/test_accessibility.py`), like it gets a Content Security Policy check.
- Say in the pull request how you checked the change with a keyboard, and with a screen reader if it changes how a
  page reads.

## Ownership and feedback

The maintainer, [@jeremeybingham](https://github.com/jeremeybingham), owns this statement and reviews it at each
release. Suggestions about this statement or how we work on accessibility are welcome as an issue with the
`accessibility` label.

Last reviewed: 2026-11-30.
