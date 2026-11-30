# SPDX-License-Identifier: AGPL-3.0-or-later
"""The load test (#31, D-0104; public pages #136): members logging in to the portal, staff working in the staff shell
and visitors reading the public website.

Run by ``tools/load-test.sh``, which starts the install, fills it and passes the settings below. By hand:
``uv run --no-project --with locust==2.47.0 locust -f loadtest/locustfile.py --host https://localhost:8443``.

Environment: ``LOADTEST_DATA`` (the JSON file ``loadtest/prepare.py`` printed), ``LOADTEST_PASSWORD``,
``LOADTEST_JOURNEY_SECONDS`` (each member user starts one portal visit this often, default 60; with N member users
that is N * 3600 / this visits an hour). Each member visit: the login page, logging in, the portal home, the profile,
one visit in five opens the details form and saves it unchanged, one in three opens the members-only page and searches
the portal's member directory, then logs out. Each staff user logs in once with a
password and an authenticator code, then opens a page every 5 to 15 seconds: the people list (a page of it), a
search by part of a name, or a member page.

Each visitor (``LOADTEST_VISITOR_USERS``, also one visit every ``LOADTEST_JOURNEY_SECONDS``) opens the home page and
three more public pages with their images, a few seconds apart. One page in four carries a campaign query string
(``?utm_source=...``), which the page cache never answers, so it is built each time; the rest are answered from the
cache once a visitor without a session has seen them. One visit in five searches the site, one in five searches the
directory page, and one in twenty sends the contact form (it waits out the form's minimum fill time first).

Every visit sends its own invented client address in ``X-Forwarded-For`` (from the benchmarking range, RFC 2544).
In the box Caddy trusts Locust and passes the header on, and the app trusts two proxies
(OPEN_AMS_TRUSTED_PROXY_COUNT=2), so the per-address login limits count members, as on a real install.
"""

import base64
import hashlib
import hmac
import json
import os
import random
import re
import struct
import time
from html.parser import HTMLParser
from pathlib import Path

from locust import HttpUser, between, task

DATA = json.loads(Path(os.environ["LOADTEST_DATA"]).read_text())
PASSWORD = os.environ["LOADTEST_PASSWORD"]
JOURNEY_SECONDS = float(os.environ.get("LOADTEST_JOURNEY_SECONDS") or 60)
_staff_logins = list(DATA["staff"])
SITE = DATA["website"]
IMAGES = re.compile(r'<img[^>]+src="(/media/images/[^"]+)"')
CAMPAIGNS = ("newsletter", "facebook", "linkedin", "partner")


class FormFields(HTMLParser):
    """The fields of the forms on a page, by form action: inputs, selected options and text areas."""

    def __init__(self) -> None:
        super().__init__()
        self.forms: list[dict] = []
        self._select: str | None = None
        self._textarea: str | None = None

    def handle_starttag(self, tag: str, attrs: list) -> None:
        a = dict(attrs)
        if tag == "form":
            self.forms.append({"action": a.get("action") or "", "fields": {}})
        elif not self.forms:
            return
        fields = self.forms[-1]["fields"] if self.forms else {}
        name = a.get("name")
        if tag == "input" and name and a.get("type") not in {"submit", "button", "file"}:
            if a.get("type") in {"checkbox", "radio"} and "checked" not in a:
                return
            fields[name] = a.get("value", "on" if a.get("type") == "checkbox" else "")
        elif tag == "select" and name:
            self._select = name
            fields.setdefault(name, "")
        elif tag == "option" and self._select and "selected" in a:
            fields[self._select] = a.get("value", "")
        elif tag == "textarea" and name:
            self._textarea = name
            fields[name] = ""

    def handle_endtag(self, tag: str) -> None:
        if tag == "select":
            self._select = None
        elif tag == "textarea":
            self._textarea = None

    def handle_data(self, data: str) -> None:
        if self._textarea and self.forms:
            self.forms[-1]["fields"][self._textarea] += data


def form_fields(html: str) -> dict:
    """The fields of the page's last form with a CSRF token (the main form; the logout form comes first)."""
    parser = FormFields()
    parser.feed(html)
    forms = [form for form in parser.forms if "csrfmiddlewaretoken" in form["fields"]]
    return dict(forms[-1]["fields"]) if forms else {}


def totp(secret: str) -> str:
    """The current authenticator code (RFC 6238: SHA-1, 6 digits, 30 seconds), as allauth checks it."""
    key = base64.b32decode(secret, casefold=True)
    digest = hmac.new(key, struct.pack(">Q", int(time.time()) // 30), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    return f"{(struct.unpack('>I', digest[offset : offset + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def client_address() -> str:
    return f"198.{random.choice((18, 19))}.{random.randrange(256)}.{random.randrange(1, 255)}"  # RFC 2544 range


def csrf_token(user: HttpUser) -> str:
    return user.client.cookies.get("csrftoken", "")


def stagger(user: HttpUser) -> None:
    """Start the first visit at a random point of the first journey, then one every LOADTEST_JOURNEY_SECONDS from it.

    Locust's ``constant_pacing`` counts from when the user was made, so users spawned together keep visiting in step
    (a burst once a minute, then a lull) whatever the first visit waits; ``paced`` counts from the user's own start.
    """
    time.sleep(random.uniform(0, JOURNEY_SECONDS))
    user.next_visit = time.monotonic()


def paced(user: HttpUser) -> float:
    """The wait before the next visit: one visit every LOADTEST_JOURNEY_SECONDS, at the user's own phase."""
    user.next_visit += JOURNEY_SECONDS
    return max(0.0, user.next_visit - time.monotonic())


class Member(HttpUser):
    """A member visiting the portal: one visit every LOADTEST_JOURNEY_SECONDS, with a few seconds between pages."""

    fixed_count = int(os.environ.get("LOADTEST_MEMBER_USERS") or 0)
    wait_time = paced

    def on_start(self) -> None:
        self.client.verify = False  # Caddy's local certificate for localhost
        stagger(self)

    @task
    def visit(self) -> None:
        self.client.cookies.clear()
        headers = {"X-Forwarded-For": client_address()}
        login = random.choice(DATA["members"])
        page = self.client.get("/accounts/login/", headers=headers, name="login page")
        fields = form_fields(page.text)
        fields.update(login=login, password=PASSWORD)
        with self.client.post(
            "/accounts/login/",
            data=fields,
            headers=headers | {"Referer": page.url},
            name="log in (member)",
            allow_redirects=False,
            catch_response=True,
        ) as response:
            if response.headers.get("Location") != "/portal/":
                response.failure("login did not send the member to the portal")
                return
        self.client.get("/portal/", headers=headers, name="portal home")
        self.pause()
        self.client.get("/portal/profile/", headers=headers, name="portal profile")
        self.pause()
        if random.random() < 0.2:
            form = self.client.get("/portal/profile/details/", headers=headers, name="portal edit details")
            self.pause()
            with self.client.post(
                "/portal/profile/details/",
                data=form_fields(form.text),
                headers=headers | {"Referer": form.url},
                name="portal save details",
                catch_response=True,
            ) as response:
                if not response.url.rstrip("/").endswith("/portal/profile"):
                    response.failure("the details were not saved")
            self.pause()
        if random.random() < 1 / 3:
            if SITE["members_only"]:
                with self.client.get(
                    SITE["members_only"], headers=headers, name="members-only page", catch_response=True
                ) as response:
                    if response.status_code == 403:  # a lapsed member the rule does not admit: also a full page
                        response.success()
                self.pause()
            self.client.get(
                f"/portal/directory/?q={random.choice(DATA['search'])}", headers=headers, name="portal directory search"
            )
            self.pause()
        self.client.post(
            "/accounts/logout/",
            data={"csrfmiddlewaretoken": csrf_token(self)},
            headers=headers | {"Referer": self.host + "/portal/"},
            name="log out",
        )

    @staticmethod
    def pause() -> None:
        time.sleep(random.uniform(2, 6))


class Staff(HttpUser):
    """A staff member at work: logs in once (password, then authenticator code), then a page every 5 to 15 s."""

    fixed_count = int(os.environ.get("LOADTEST_STAFF_USERS") or 0)
    wait_time = between(5, 15)

    def on_start(self) -> None:
        self.client.verify = False
        self.login = _staff_logins.pop() if _staff_logins else random.choice(DATA["staff"])
        self.headers = {"X-Forwarded-For": client_address()}
        page = self.client.get("/accounts/login/", headers=self.headers, name="login page")
        fields = form_fields(page.text)
        fields.update(login=self.login["email"], password=PASSWORD)
        response = self.client.post(
            "/accounts/login/", data=fields, headers=self.headers | {"Referer": page.url}, name="log in (staff)"
        )
        fields = form_fields(response.text)
        fields["code"] = totp(self.login["totp"])
        with self.client.post(
            "/accounts/2fa/authenticate/",
            data=fields,
            headers=self.headers | {"Referer": response.url},
            name="authenticator code",
            catch_response=True,
        ) as response:
            if "/admin" not in response.url:
                response.failure("staff login did not reach the staff shell")

    @task(3)
    def people_list(self) -> None:
        self.client.get(f"/admin/people/?p={random.randint(1, 200)}", headers=self.headers, name="staff people list")

    @task(3)
    def people_search(self) -> None:
        self.client.get(
            f"/admin/people/results/?q={random.choice(DATA['search'])}",
            headers=self.headers,
            name="staff people search",
        )

    @task(4)
    def member_page(self) -> None:
        self.client.get(
            f"/admin/people/{random.choice(DATA['person_ids'])}/", headers=self.headers, name="staff member page"
        )


class Visitor(HttpUser):
    """Someone reading the public website, signed out: one visit every LOADTEST_JOURNEY_SECONDS."""

    fixed_count = int(os.environ.get("LOADTEST_VISITOR_USERS") or 0)
    wait_time = paced

    def on_start(self) -> None:
        self.client.verify = False
        stagger(self)

    @task
    def visit(self) -> None:
        self.client.cookies.clear()
        headers = {"X-Forwarded-For": client_address()}
        for path in ["/", *random.sample(SITE["pages"], min(3, len(SITE["pages"])))]:
            self.page(path, headers)
            Member.pause()
        if random.random() < 0.2:
            self.client.get(f"/search/?q={random.choice(SITE['search'])}", headers=headers, name="website search")
            Member.pause()
        directory = next((page for page in SITE["pages"] if page.rstrip("/").endswith("/directory")), None)
        if directory and random.random() < 0.2:
            self.client.get(
                f"{directory}?q={random.choice(DATA['search'])}", headers=headers, name="website directory search"
            )
            Member.pause()
        if SITE["form"] and random.random() < 0.05:
            self.contact(headers)

    def page(self, path: str, headers: dict) -> None:
        if random.random() < 0.25:
            response = self.client.get(
                f"{path}?utm_source={random.choice(CAMPAIGNS)}", headers=headers, name="website page (uncached)"
            )
        else:
            response = self.client.get(path, headers=headers, name="website page")
        for image in set(IMAGES.findall(response.text or "")):
            self.client.get(image, headers=headers, name="website image")

    def contact(self, headers: dict) -> None:
        form = self.client.get(SITE["form"], headers=headers, name="contact form")
        fields = form_fields(form.text)
        time.sleep(random.uniform(8, 20))  # writing the message; the form refuses posts sooner than 3 seconds
        fields.update(your_name="Load Visitor", email="visitor@example.org", message="A question from the load test.")
        with self.client.post(
            SITE["form"],
            data=fields,
            headers=headers | {"Referer": form.url},
            name="contact form send",
            catch_response=True,
        ) as response:
            if "Thank you" not in response.text:
                response.failure("the form was not taken")
