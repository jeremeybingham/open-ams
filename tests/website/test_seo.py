# SPDX-License-Identifier: AGPL-3.0-or-later
"""Redirects, sitemap, robots.txt, the head's sharing tags and page search (#129). Names are invented."""

import re

import pytest
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings
from django.urls import reverse
from wagtail.contrib.redirects.models import Redirect
from wagtail.images.models import Image
from wagtail.images.tests.utils import get_test_image_file
from wagtail.models import PageViewRestriction
from wagtail.rich_text import RichText

from open_ams.accounts.models import User
from open_ams.portal.models import ThemeSettings
from open_ams.website.models import (
    ROBOTS_TXT,
    ContentPage,
    HomePage,
    NewsIndexPage,
    NewsPost,
    SearchEngineSettings,
    SectionPage,
)
from tests.helpers import with_mfa

pytestmark = pytest.mark.django_db

BASE = "https://www.example.org"


@pytest.fixture
def home() -> HomePage:
    return HomePage.objects.get()


@pytest.fixture
def site(home):
    """A small site: a public section with a page, a members-only section, and the news."""
    text = ("rich_text", RichText("<p>The annual conference on harbour lighthouses.</p>"))
    about = home.add_child(instance=SectionPage(title="About us", slug="about", intro="Who we are."))
    about.add_child(instance=ContentPage(title="Lighthouses", slug="lighthouses", body=[text]))
    members = home.add_child(instance=SectionPage(title="Members area", slug="members", intro="Lighthouse rota."))
    members.add_child(instance=ContentPage(title="Rota", slug="rota", body=[text]))
    PageViewRestriction.objects.create(page=members, restriction_type=PageViewRestriction.LOGIN)
    news = home.add_child(instance=NewsIndexPage(title="News", slug="news"))
    news.add_child(instance=NewsPost(title="Lighthouse tour", slug="tour", summary="A lighthouse tour in May."))
    home.add_child(instance=ContentPage(title="Draft lighthouse", slug="draft", live=False, body=[text]))
    return home


def on(client, path: str, **extra):
    with override_settings(WEBSITE=True, WAGTAILADMIN_BASE_URL=BASE):
        return client.get(path, **extra)


def executive_client() -> Client:
    user = User.objects.create_user("exec@example.org", password="a long passphrase here", is_staff=True)
    user.groups.add(Group.objects.get(role__starter="executive"))
    client = Client(enforce_csrf_checks=False)
    client.force_login(with_mfa(user))
    return client


# --- redirects ---


def test_a_redirect_answers_only_while_the_website_is_on(client, site):
    Redirect.objects.create(old_path="/about-us.html", redirect_page=site.get_children().get(slug="about"))
    with override_settings(WEBSITE=True):
        response = client.get("/about-us.html")
    assert response.status_code == 301 and response["Location"] == "/about/"
    assert client.get("/about-us.html").status_code == 404


def test_moving_a_page_leaves_a_redirect_from_its_old_address(client, site, django_capture_on_commit_callbacks):
    page = ContentPage.objects.get(slug="lighthouses")
    page.slug = "our-lighthouses"
    with django_capture_on_commit_callbacks(execute=True):  # Wagtail makes the redirect once the change commits
        page.save_revision().publish()
    assert on(client, "/about/lighthouses/")["Location"] == "/about/our-lighthouses/"


def test_executives_import_redirects_from_a_csv_of_old_and_new_addresses(client, site):
    staff = executive_client()
    rows = (
        "old,new\n"
        "https://old.example.org/about-us.html,https://www.example.org/about/\n"
        "/news.php?id=4,https://www.example.org/news/tour/\n"
        "/broken.html,not an address\n"
    )
    upload = SimpleUploadedFile("redirects.csv", rows.encode(), content_type="text/csv")
    with override_settings(WEBSITE=True):
        confirm = staff.post(reverse("wagtailredirects:start_import"), {"import_file": upload})
        assert confirm.status_code == 200
        hidden = dict(re.findall(r'name="(import_file_name|input_format)" value="([^"]+)"', confirm.content.decode()))
        done = staff.post(
            reverse("wagtailredirects:process_import"),
            {**hidden, "from_index": 0, "to_index": 1, "permanent": "on"},
        )
    assert done.status_code == 200 and "broken.html" in done.content.decode()  # the row that failed is listed
    assert set(Redirect.objects.values_list("old_path", flat=True)) == {"/about-us.html", "/news.php?id=4"}
    assert on(client, "/about-us.html")["Location"] == "https://www.example.org/about/"


def test_redirect_and_robots_rights_belong_to_the_executive_role():
    codenames = set(Group.objects.get(role__starter="executive").permissions.values_list("codename", flat=True))
    assert {"add_redirect", "change_redirect", "delete_redirect", "change_searchenginesettings"} <= codenames


# --- sitemap and robots.txt ---


def test_the_sitemap_lists_live_public_pages_with_the_base_address(client, site):
    response = on(client, "/sitemap.xml")
    assert response.status_code == 200
    locations = re.findall(r"<loc>([^<]+)</loc>", response.content.decode())
    assert locations == [
        f"{BASE}/",
        f"{BASE}/about/",
        f"{BASE}/about/lighthouses/",
        f"{BASE}/news/",
        f"{BASE}/news/tour/",
    ]


def test_the_sitemap_uses_the_request_address_without_a_base_address(client, site):
    with override_settings(WEBSITE=True, WAGTAILADMIN_BASE_URL="", ALLOWED_HOSTS=["assoc.example.net"]):
        body = client.get("/sitemap.xml", HTTP_HOST="assoc.example.net").content.decode()
    assert "<loc>http://assoc.example.net/about/</loc>" in body and "localhost" not in body


def test_robots_txt_comes_from_the_setting_with_the_sitemap_added(client):
    first = on(client, "/robots.txt")
    assert first["Content-Type"].startswith("text/plain")
    assert first.content.decode() == f"{ROBOTS_TXT.strip()}\n\nSitemap: {BASE}/sitemap.xml\n"
    SearchEngineSettings.objects.update_or_create(defaults={"robots_txt": "User-agent: *\nDisallow: /"})
    assert on(client, "/robots.txt").content.decode().startswith("User-agent: *\nDisallow: /\n\nSitemap: ")


def test_sitemap_and_robots_answer_404_while_the_website_is_off(client):
    assert client.get("/sitemap.xml").status_code == 404
    assert client.get("/robots.txt").status_code == 404
    assert client.get("/search/?q=x").status_code == 404


# --- the head of a page ---


def test_a_page_head_has_its_canonical_address_and_sharing_tags(client, site):
    page = ContentPage.objects.get(slug="lighthouses")
    page.seo_title = "Harbour lighthouses"
    page.search_description = "Where they stand."
    page.save_revision().publish()
    html = on(client, "/about/lighthouses/?utm_source=x").content.decode()
    assert f'<link rel="canonical" href="{BASE}/about/lighthouses/">' in html
    assert '<meta property="og:title" content="Harbour lighthouses">' in html
    assert '<meta property="og:description" content="Where they stand.">' in html
    assert '<meta property="og:type" content="website">' in html
    assert '<meta name="twitter:card" content="summary">' in html and "og:image" not in html
    assert '<meta property="og:type" content="article">' in on(client, "/news/tour/").content.decode()


def test_the_share_image_is_the_page_s_own_then_the_news_image_then_the_theme_logo(client, site, tmp_path):
    with override_settings(MEDIA_ROOT=tmp_path):
        logo = Image.objects.create(title="Logo", file=get_test_image_file())
        photo = Image.objects.create(title="Tower", description="A white tower", file=get_test_image_file())
        ThemeSettings.objects.update_or_create(defaults={"logo": logo})
        about = on(client, "/about/").content.decode()
        assert re.search(rf'og:image" content="{BASE}/media/images/[^"]+"', about)
        assert "summary_large_image" not in about and "og:image:alt" not in about

        post = NewsPost.objects.get()
        post.image, post.image_alt = photo, "The lighthouse at dusk"
        post.save_revision().publish()
        news = on(client, "/news/tour/").content.decode()
        assert '<meta property="og:image:alt" content="The lighthouse at dusk">' in news
        assert '<meta name="twitter:card" content="summary_large_image">' in news

        section = SectionPage.objects.get(slug="about")
        section.share_image = photo
        section.save_revision().publish()
        assert '<meta property="og:image:alt" content="A white tower">' in on(client, "/about/").content.decode()


def test_a_page_not_yet_saved_has_no_canonical_address(rf, home):
    from open_ams.website import seo

    meta = seo.page_meta(rf.get("/"), ContentPage(title="New"))
    assert meta["canonical"] == "" and meta["title"] == "New"


# --- page search ---


def titles(response) -> list[str]:
    return re.findall(r'<h2><a href="[^"]+">([^<]+)</a></h2>', response.content.decode())


def test_search_finds_live_public_pages_by_their_text(client, site):
    response = on(client, "/search/?q=lighthouse")
    assert response.status_code == 200 and response["X-Robots-Tag"] == "noindex"
    found = titles(response)
    assert "Lighthouses" in found and "Lighthouse tour" in found
    assert "Rota" not in found and "Members area" not in found and "Draft lighthouse" not in found


def test_members_only_pages_appear_to_those_who_may_see_them(client, site):
    user = User.objects.create_user("member@example.org", password="a long passphrase here")
    client.force_login(user)
    found = titles(on(client, "/search/?q=lighthouse"))
    assert "Rota" in found and "Members area" in found


def test_search_without_a_query_shows_only_the_form(client, site):
    html = on(client, "/search/").content.decode()
    assert 'role="search"' in html and "found" not in html and 'content="noindex"' in html


def test_search_pages_its_results(client, site, home):
    news = NewsIndexPage.objects.get()
    for n in range(12):
        news.add_child(instance=NewsPost(title=f"Beacon {n}", slug=f"beacon-{n}", summary="A beacon story."))
    first = on(client, "/search/?q=beacon")
    assert len(titles(first)) == 10 and "12 pages found." in first.content.decode()
    assert 'href="?q=beacon&amp;page=2"' in first.content.decode()
    assert len(titles(on(client, "/search/?q=beacon&page=2"))) == 2


def test_no_match_says_so(client, site):
    assert "No pages match" in on(client, "/search/?q=zeppelin").content.decode()
