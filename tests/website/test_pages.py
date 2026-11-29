# SPDX-License-Identifier: AGPL-3.0-or-later
# ruff: noqa: F811  (the fixtures imported from the reports and memberships tests)
"""Page types, body blocks, menus and the footer (#127, D-0186): serving each page type, the news index's pages and
feed, alt text, links, video embeds and their policy, the people list read as a website visitor and the published
report block. Names are invented."""

import datetime
from types import SimpleNamespace

import pytest
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import override_settings
from wagtail import blocks as wagtail_blocks
from wagtail.embeds.exceptions import EmbedNotFoundException
from wagtail.images.models import Image
from wagtail.images.tests.utils import get_test_image_file

from open_ams.groups.models import Group, GroupMembership, GroupType, Position
from open_ams.people.models import Person
from open_ams.permissions import Actor, scoped, visible_paths, visitor
from open_ams.reports import publishing
from open_ams.reports.models import PublishedRun, RunState
from open_ams.website import blocks, embeds
from open_ams.website.models import (
    ContentPage,
    FooterSettings,
    HomePage,
    Menu,
    NewsIndexPage,
    NewsPost,
    SectionPage,
)
from tests.memberships.test_memberships import here, make_user  # noqa: F401 (here is a fixture)
from tests.reports.test_reports import by_type_and_status, clerk, folk, make_report, members_list  # noqa: F401

pytestmark = pytest.mark.django_db

YOUTUBE = (
    '<iframe width="200" height="113" src="https://www.youtube.com/embed/abc123?feature=oembed" '
    'frameborder="0" allowfullscreen title="A talk"></iframe>'
)


@pytest.fixture
def home() -> HomePage:
    return HomePage.objects.get()


@pytest.fixture(autouse=True)
def no_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def videos(monkeypatch):
    """oEmbed answers without the network: a YouTube video, and everything else unknown."""

    def get_embed(url, *args, **kwargs):
        if "youtube" in url:
            return SimpleNamespace(html=YOUTUBE, url=url)
        if "evil" in url:
            return SimpleNamespace(html='<iframe src="https://evil.example.com/player/1"></iframe>', url=url)
        raise EmbedNotFoundException

    monkeypatch.setattr("wagtail.embeds.embeds.get_embed", get_embed)
    monkeypatch.setattr("open_ams.website.blocks.get_embed", get_embed)


def get(client, path: str):
    with override_settings(WEBSITE=True):
        return client.get(path)


def rich(text: str) -> tuple:
    from wagtail.rich_text import RichText

    return ("rich_text", RichText(f"<p>{text}</p>"))


# --- page types ---


def test_each_page_type_is_served_inside_the_site_layout(client, home):
    section = home.add_child(instance=SectionPage(title="About us", slug="about", intro="Who we are."))
    section.add_child(instance=ContentPage(title="Our history", slug="history", body=[rich("Founded long ago.")]))
    hidden = section.add_child(instance=ContentPage(title="Draft page", slug="draft", live=False))
    news = home.add_child(instance=NewsIndexPage(title="News", slug="news"))
    news.add_child(instance=NewsPost(title="Spring meeting", slug="spring", summary="We meet in May."))

    page = get(client, "/about/")
    assert page.status_code == 200
    html = page.content.decode()
    assert "Who we are." in html and 'href="/about/history/"' in html and hidden.title not in html
    assert "Founded long ago." in get(client, "/about/history/").content.decode()
    post = get(client, "/news/spring/").content.decode()
    assert "Spring meeting" in post and "We meet in May." in post
    assert get(client, "/about/draft/").status_code == 404


def test_page_types_sit_only_where_they_belong():
    assert NewsPost.parent_page_types == ["website.NewsIndexPage"]
    assert not NewsPost.subpage_types and HomePage.parent_page_types == ["wagtailcore.Page"]
    assert "website.NewsPost" not in SectionPage.subpage_types


def test_the_news_index_shows_ten_posts_a_page_newest_first(client, home):
    news = home.add_child(instance=NewsIndexPage(title="News", slug="news"))
    day = datetime.date(2026, 1, 1)
    for n in range(12):
        news.add_child(
            instance=NewsPost(
                title=f"Item {n:02}", slug=f"item-{n}", date=day + datetime.timedelta(days=n), summary=f"Summary {n}"
            )
        )
    first = get(client, "/news/").content.decode()
    assert first.index("Item 11") < first.index("Item 10") and "Item 01" not in first
    assert 'href="?page=2"' in first and 'type="application/atom+xml"' in first
    second = get(client, "/news/?page=2").content.decode()
    assert "Item 01" in second and "Item 00" in second and "Item 11" not in second


def test_the_news_feed_is_atom_with_the_posts(client, home):
    news = home.add_child(instance=NewsIndexPage(title="News", slug="news", intro="What we do."))
    news.add_child(instance=NewsPost(title="Spring meeting", slug="spring", summary="We meet in May."))
    news.add_child(instance=NewsPost(title="Unpublished", slug="draft", summary="Not yet.", live=False))
    feed = get(client, "/news/feed/")
    assert feed.status_code == 200 and feed["Content-Type"].startswith("application/atom+xml")
    body = feed.content.decode()
    assert "<title>Spring meeting</title>" in body and "We meet in May." in body
    assert "/news/spring/" in body and "Unpublished" not in body


def test_a_news_image_needs_its_alt_text(home, tmp_path):
    with override_settings(MEDIA_ROOT=tmp_path):
        image = Image.objects.create(title="Meeting", file=get_test_image_file())
        post = NewsPost(title="With a picture", slug="pic", summary="See it.", image=image)
        with pytest.raises(ValidationError) as error:
            post.clean()
        assert "image_alt" in error.value.message_dict
        post.image_alt = "Members at the spring meeting"
        post.clean()


def test_an_image_block_needs_its_alt_text():
    with pytest.raises(ValidationError):
        blocks.ImageBlock().child_blocks["alt"].clean("")


# --- links and menus ---


def test_a_link_is_a_page_or_an_address_with_its_text(home):
    link = blocks.LinkBlock()
    with pytest.raises(wagtail_blocks.StructBlockValidationError):
        link.clean(link.to_python({"label": "", "page": None, "url": ""}))
    with pytest.raises(wagtail_blocks.StructBlockValidationError):
        link.clean(link.to_python({"label": "x", "page": home.pk, "url": "https://example.org/"}))
    with pytest.raises(wagtail_blocks.StructBlockValidationError):
        link.clean(link.to_python({"label": "", "page": None, "url": "https://example.org/"}))
    value = link.clean(link.to_python({"label": "", "page": home.pk, "url": ""}))
    assert (value.href, value.text) == ("/", "Home")


def test_menus_and_footer_contact_show_on_every_page(client, home):
    about = home.add_child(instance=ContentPage(title="About us", slug="about", show_in_menus=True))
    assert set(Menu.objects.values_list("location", flat=True)) == {"main", "footer"}  # made by the migration
    html = get(client, "/").content.decode()
    assert 'href="/about/"' in html  # an empty main menu falls back to the pages marked "show in menus"

    main = Menu.objects.get(location="main")
    main.items = [("link", {"label": "Contact", "page": None, "url": "https://example.org/contact"})]
    main.save()
    footer = Menu.objects.get(location="footer")
    footer.items = [("link", {"label": "", "page": about, "url": ""})]
    footer.save()
    FooterSettings.objects.update_or_create(defaults={"phone": "+1 555 0100", "email": "info@example.org"})

    html = get(client, "/").content.decode()
    assert 'href="https://example.org/contact"' in html and "+1 555 0100" in html
    assert 'href="mailto:info@example.org"' in html
    assert html.count('href="/about/"') == 1  # in the footer menu only, not the main menu any more


# --- video embeds ---


def test_a_player_address_comes_only_from_an_allowed_host():
    assert embeds.player_url(YOUTUBE) == "https://www.youtube-nocookie.com/embed/abc123?feature=oembed"
    vimeo = '<iframe src="https://player.vimeo.com/video/42?h=1&amp;app_id=2"></iframe>'
    assert embeds.player_url(vimeo) == "https://player.vimeo.com/video/42?h=1&app_id=2"
    assert embeds.player_url('<iframe src="https://evil.example.com/x"></iframe>') is None
    assert embeds.player_url('<iframe src="http://player.vimeo.com/video/42"></iframe>') is None
    assert embeds.player_url("<script>alert(1)</script>") is None
    assert embeds.player_url("") is None


def test_only_youtube_and_vimeo_are_oembed_providers(settings):
    (finder,) = settings.WAGTAILEMBEDS_FINDERS
    endpoints = {p["endpoint"] for p in finder["providers"]}
    assert endpoints == {"https://www.youtube.com/oembed", "https://www.vimeo.com/api/oembed.{format}"}


def test_a_video_block_refuses_other_players(videos):
    video = blocks.VideoBlock()
    good = video.to_python({"video": "https://www.youtube.com/watch?v=abc123", "title": "A talk"})
    assert video.clean(good)
    with pytest.raises(wagtail_blocks.StructBlockValidationError):
        video.clean(video.to_python({"video": "https://evil.example.com/watch/1", "title": "A talk"}))


def test_only_a_page_with_a_video_lets_the_players_frame_in(client, home, videos):
    plain = home.add_child(instance=ContentPage(title="Plain", slug="plain", body=[rich("Text only.")]))
    talk = home.add_child(
        instance=ContentPage(
            title="Talk",
            slug="talk",
            body=[("video", {"video": "https://www.youtube.com/watch?v=abc123", "title": "Our spring talk"})],
        )
    )
    shown = get(client, talk.url)
    html = shown.content.decode()
    assert 'src="https://www.youtube-nocookie.com/embed/abc123?feature=oembed"' in html
    assert 'title="Our spring talk"' in html and "youtube.com/embed" not in html.replace("nocookie.com", "")
    policy = shown["Content-Security-Policy"]
    assert "frame-src 'self' https://www.youtube-nocookie.com https://player.vimeo.com" in policy
    assert "frame-src" not in get(client, plain.url)["Content-Security-Policy"]


# --- the website visitor ---


def _group(name: str, visibility: str, **fields) -> Group:
    return Group.objects.create(name=name, type=GroupType.objects.get(code="board"), visibility=visibility, **fields)


def _seat(group: Group, person: Person, code: str, start=None, end=None) -> GroupMembership:
    return GroupMembership.objects.create(
        group=group, person=person, position=Position.objects.get(code=code), start_date=start, end_date=end
    )


@pytest.fixture
def board():
    ada = Person.objects.create(given_name="Ada", family_name="Quill", birth_date=datetime.date(1980, 6, 15))
    ben = Person.objects.create(given_name="Ben", family_name="Rook")
    cal = Person.objects.create(given_name="Cal", family_name="Stone")
    group = _group("Board of Directors", Group.Visibility.PUBLIC)
    _seat(group, ada, "chair")
    _seat(group, ben, "member")
    _seat(group, cal, "member", end=datetime.date(2001, 12, 31))  # ended
    return group


def test_a_visitor_holds_no_permissions_even_when_staff_are_signed_in():
    boss = make_user("boss", "executive")
    subject = visitor(boss)
    assert subject.actor == Actor.VISITOR and not subject.has_perm("groups.view_group")


def test_a_visitor_sees_public_groups_and_names_and_positions_only(board):
    _group("Finance Committee", Group.Visibility.MEMBERS)
    _group("Old Task Force", Group.Visibility.PUBLIC, end_date=datetime.date(2001, 1, 1))
    subject = visitor()
    assert list(scoped(subject, "groups").values_list("name", flat=True)) == ["Board of Directors"]
    assert scoped(subject, "group_memberships").count() == 2  # the ended term is left out
    asked = ["person.name", "person.birth_date", "person.given_name", "position", "start_date"]
    assert visible_paths(subject, "group_memberships", asked) == ["person.name", "position"]
    assert visible_paths(subject, "people", ["name", "given_name", "birth_date"]) == ["name"]


def test_the_people_block_lists_current_names_and_positions_of_a_public_group(client, home, board):
    assert blocks.public_groups() == [(str(board.uuid), "Board of Directors")]
    page = home.add_child(
        instance=ContentPage(
            title="Leaders", slug="leaders", body=[("people", {"heading": "Board", "group": board.uuid})]
        )
    )
    html = get(client, page.url).content.decode()
    assert html.index("Ada Quill") < html.index("Ben Rook")  # by position: the chair first
    assert "Cal Stone" not in html and "1980" not in html

    board.visibility = Group.Visibility.MEMBERS
    board.save()
    html = get(client, page.url).content.decode()
    assert "Ada Quill" not in html and 'class="people"' not in html
    assert blocks.roster(str(board.uuid)) is None


# --- the published report block ---


def by_type(clerk):
    return make_report(clerk, by_type_and_status(groups=[{"field": "type"}]))


def test_only_reports_without_personal_fields_can_be_chosen_or_shown(folk, clerk):
    plain = publishing.publish(clerk, key="by-type", report=by_type(clerk))
    personal = publishing.publish(clerk, key="people", report=make_report(clerk, members_list()))
    assert [key for key, _label in blocks.public_reports()] == [plain.key]
    assert blocks.report_table(personal.key, 50) is None
    assert not PublishedRun.objects.filter(publication=personal).exists()  # not even run


def test_the_report_block_never_runs_while_the_page_waits(client, home, folk, clerk):
    pub = publishing.publish(clerk, key="by-type", report=by_type(clerk))
    page = home.add_child(
        instance=ContentPage(
            title="Numbers", slug="numbers", body=[("report", {"heading": "By type", "publication": pub.key})]
        )
    )
    first = get(client, page.url).content.decode()
    assert "By type" not in first  # nothing yet: a background run is queued instead
    run = PublishedRun.objects.get(publication=pub)
    assert run.state == RunState.QUEUED
    get(client, page.url)
    assert PublishedRun.objects.filter(publication=pub).count() == 1  # the same run, not a second

    publishing.run_in_background(run.pk)
    html = get(client, page.url).content.decode()
    assert "By type" in html and "<table>" in html and "Regular" in html and "Memberships" in html
    assert "Ada" not in html

    publishing.stop(pub, "The publisher left.")
    assert "<table>" not in get(client, page.url).content.decode()  # a stopped publication shows nothing


def test_the_rendered_report_is_kept_per_run_and_row_limit(folk, clerk, django_assert_max_num_queries):
    pub = publishing.publish(clerk, key="by-type", report=by_type(clerk))
    publishing.run_in_background(publishing.request_run(pub, {}).pk)
    table = blocks.report_table(pub.key, 2)
    assert len(table["rows"]) == 2 and table["more"]
    with django_assert_max_num_queries(4):  # the publication and the newest run; the rows come from the cache
        assert blocks.report_table(pub.key, 2) == table
