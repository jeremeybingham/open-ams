# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo website (D-0137, D-0186): an About section with a content page listing the public board, a news index with
posts, a page with the published membership report, the menus, the footer's contact details, the shipped robots.txt
one redirect from an old address and a members-only page for current members (#130). #135 adds more.

Reads ``groups`` from the groups step; the home page and the empty menus come from migrations.
"""

import datetime

from wagtail.contrib.redirects.models import Redirect
from wagtail.rich_text import RichText

from open_ams.demo import Demo, register
from open_ams.website.models import (
    ContentPage,
    FooterSettings,
    HomePage,
    MembersOnly,
    Menu,
    NewsIndexPage,
    NewsPost,
    SearchEngineSettings,
    SectionPage,
)

NEWS = (
    ("Annual meeting set for the spring", "Members meet to elect the board and hear the year's report."),
    ("New education calendar", "Classes for the coming year are open for registration in the member portal."),
    ("Office closed for the holiday", "The office closes for two days; the member portal stays open."),
    ("Welcome to our new members", "A record number of people joined the association this quarter."),
    ("Board adopts the budget", "The board approved next year's budget at its last meeting."),
)


def _text(*paragraphs: str) -> tuple[str, RichText]:
    return ("rich_text", RichText("".join(f"<p>{p}</p>" for p in paragraphs)))


@register(
    "website",
    fills=[
        "website.ContentPage",
        "website.SectionPage",
        "website.NewsIndexPage",
        "website.NewsPost",
        "website.FooterSettings",
        "website.SearchEngineSettings",
        "website.MembersOnly",
    ],
)
def build(demo: Demo) -> None:
    home = HomePage.objects.first()
    if home is None:  # no page tree (a flushed test database)
        return
    board = next((g for g in demo.made.get("groups", []) if g.name == "Board of Directors"), None)

    about = home.add_child(instance=SectionPage(title="About us", slug="about", intro="Who we are and how we work."))
    home.body = [
        _text("We are the association for example professionals in the Riverbend area."),
        (
            "call_to_action",
            {"heading": "Get to know us", "text": "Membership is open to everyone working in the field.",
             "link": {"label": "About the association", "page": about, "url": ""}},
        ),
    ]  # fmt: skip
    home.save_revision(user=demo.staff.user).publish()

    body = [_text("The association is run by a board elected each year by the members.")]
    if board is not None:
        body.append(("people", {"heading": "Board of Directors", "group": str(board.uuid)}))
    leaders = about.add_child(instance=ContentPage(title="Our leaders", slug="leaders", body=body))
    history = about.add_child(
        instance=ContentPage(
            title="Our history", slug="history", body=[_text("Founded by a handful of members, now hundreds.")]
        )
    )
    numbers = about.add_child(
        instance=ContentPage(
            title="Membership in numbers",
            slug="numbers",
            body=[
                _text("Our members by membership type and status, updated every hour."),
                ("report", {"heading": "Members by type", "publication": "memberships-by-type", "max_rows": 50}),
            ],
        )
    )

    meeting = about.add_child(
        instance=ContentPage(
            title="Board meeting notes",
            slug="meeting-notes",
            body=[_text("Notes from the board's meetings, for members only.")],
        )
    )
    MembersOnly.objects.create(page=meeting)  # any current member (#130)

    news = home.add_child(instance=NewsIndexPage(title="News", slug="news", intro="What the association is doing."))
    for n, (title, summary) in enumerate(NEWS):
        news.add_child(
            instance=NewsPost(
                title=title,
                slug=f"news-{n + 1}",
                date=demo.today - datetime.timedelta(days=12 * n + demo.rng.randint(0, 5)),
                summary=summary,
                body=[_text(summary, "More details follow in the member newsletter.")],
            )
        )

    for location, pages in ((Menu.Location.MAIN, (about, numbers, news)), (Menu.Location.FOOTER, (history, leaders))):
        menu, _ = Menu.objects.get_or_create(location=location)
        menu.items = [("link", {"label": "", "page": page, "url": ""}) for page in pages]
        menu.save()
    FooterSettings.objects.update_or_create(
        defaults={
            "address": "100 Main Street\nRiverbend, EX 00000",
            "phone": "+1 555 0100",
            "email": "info@example.org",
            "note": "Office open Monday to Friday, 9 to 5.",
        }
    )
    SearchEngineSettings.objects.get_or_create()  # the shipped robots.txt
    # An address from the association's old site, as a CSV import of redirects would leave it (#129).
    Redirect.objects.get_or_create(old_path="/about-us.html", defaults={"redirect_page": about})
    demo.count("website pages", 7 + len(NEWS))
