# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo website (D-0137, D-0186): an About section with a content page listing the public board, a news index with
posts, a page with the published membership report, the menus, the footer's contact details, the shipped robots.txt,
one redirect from an old address, the member directory page (#133), a members-only page for current members (#130),
a contact form with three invented submissions (#131) and, for #135, a "Join us" page with section headings and a
link to the portal's applications, and invented pictures: one on the home page (decorative), one in the history page
with alt text and a caption, and on the first news posts, the newest also the home page's image for sharing. Every
page passes the editor's heading-order check (D-0194).

Reads ``groups`` from the groups step; the home page and the empty menus come from migrations. The site shows at
``/`` only with ``OPEN_AMS_WEBSITE`` set (D-0185).
"""

import datetime

from django.utils import timezone
from wagtail.contrib.forms.models import FormSubmission
from wagtail.contrib.redirects.models import Redirect
from wagtail.rich_text import RichText

from open_ams.demo import Demo, register
from open_ams.demo.pictures import scene_png, wagtail_image
from open_ams.website.models import (
    ContentPage,
    DirectoryPage,
    FooterSettings,
    FormField,
    FormPage,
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


PALETTES = (("#6fa8dc", "#0b5d4b"), ("#e6a57e", "#5b3a29"), ("#9fc5a8", "#274e13"), ("#b4a7d6", "#351c75"))

JOIN = (
    "<h2>Who can join</h2>"
    "<p>Anyone who works in the field in the Riverbend area, and students preparing to.</p>"
    "<h3>Members</h3><p>For people working in the field, with every benefit and a vote.</p>"
    "<h3>Students</h3><p>For people in training, at a lower rate and without a vote.</p>"
    "<h2>How to apply</h2>"
    '<p>Log in to the <a href="/portal/memberships/apply/">member portal</a> and choose a membership. The office '
    "checks each application within a week.</p>"
)


def _text(*paragraphs: str) -> tuple[str, RichText]:
    return ("rich_text", RichText("".join(f"<p>{p}</p>" for p in paragraphs)))


def _picture(demo: Demo, title: str, description: str):
    return wagtail_image(title, scene_png(demo.rng, demo.rng.choice(PALETTES)), description=description)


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
        "website.FormPage",
        "website.FormField",
        "website.DirectoryPage",
    ],
)
def build(demo: Demo) -> None:
    home = HomePage.objects.first()
    if home is None:  # no page tree (a flushed test database)
        return
    board = next((g for g in demo.made.get("groups", []) if g.name == "Board of Directors"), None)

    about = home.add_child(instance=SectionPage(title="About us", slug="about", intro="Who we are and how we work."))
    hills = _picture(demo, "Hills at dawn", "Rolling hills under a morning sun")
    home.body = [
        ("image", {"image": hills, "alt": "", "decorative": True, "caption": ""}),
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
            title="Our history",
            slug="history",
            body=[
                _text("Founded by a handful of members, now hundreds."),
                (
                    "image",
                    {
                        "image": _picture(demo, "The valley", "The river valley where the association began"),
                        "alt": "Green hills in the river valley where the first members met",
                        "decorative": False,
                        "caption": "The valley where the first members met.",
                    },
                ),
            ],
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
        image = _picture(demo, f"News picture {n + 1}", title) if n < 3 else None
        post = news.add_child(
            instance=NewsPost(
                title=title,
                slug=f"news-{n + 1}",
                date=demo.today - datetime.timedelta(days=12 * n + demo.rng.randint(0, 5)),
                summary=summary,
                image=image,
                image_alt=f"Hills under a wide sky, for \u201c{title}\u201d" if image else "",
                body=[_text(summary, "More details follow in the member newsletter.")],
            )
        )
        if n == 0:
            home.share_image = post.image
            home.save_revision(user=demo.staff.user).publish()

    contact = home.add_child(
        instance=FormPage(
            title="Contact us",
            slug="contact",
            intro=[_text("Questions about membership or events? Write to the office.")],
            thank_you_text="Thank you. The office answers within two working days.",
            notify="office@example.org",
        )
    )
    for n, (label, field_type, required) in enumerate(
        (("Your name", "singleline", True), ("Email", "email", True), ("Message", "multiline", True))
    ):
        FormField.objects.create(page=contact, sort_order=n, label=label, field_type=field_type, required=required)
    for n, (name, message) in enumerate(
        (
            ("Sam Example", "When is the next education class?"),
            ("Alex Sample", "Can I pay my dues by bank transfer?"),
            ("Jo Placeholder", "Please update my office address."),
        )
    ):
        submission = FormSubmission.objects.create(
            page=contact,
            form_data={"your_name": name, "email": f"person{n + 1}@example.org", "message": message},
        )
        submitted = timezone.now() - datetime.timedelta(days=n * 3 + 1)
        FormSubmission.objects.filter(pk=submission.pk).update(submit_time=submitted)

    join = about.add_child(
        instance=ContentPage(
            title="Join us",
            slug="join",
            body=[
                ("rich_text", RichText(JOIN)),
                (
                    "call_to_action",
                    {"heading": "Questions first?", "text": "The office is glad to help you choose.",
                     "link": {"label": "Contact the office", "page": contact, "url": ""}},
                ),
            ],
        )
    )  # fmt: skip

    directory = about.add_child(
        instance=DirectoryPage(
            title="Member directory",
            slug="directory",
            body=[_text("Find a member by name, firm or town. Members see more in the member portal.")],
        )
    )
    directory.save_revision(user=demo.staff.user).publish()

    for location, pages in (
        (Menu.Location.MAIN, (about, numbers, directory, join, news, contact)),
        (Menu.Location.FOOTER, (history, leaders)),
    ):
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
    demo.count("website pages", home.get_descendants(inclusive=True).count())
