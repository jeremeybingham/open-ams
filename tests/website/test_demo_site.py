# SPDX-License-Identifier: AGPL-3.0-or-later
"""The demo site (#135, D-0137): with the website on, every demo page answers a visitor (the members-only page sends
them to log in), passes the editor's heading-order check (D-0194) and gives every picture alt text or the decorative
mark; the theme and its logo are in place and the directory is on."""

import datetime

import pytest
from django.core.cache import cache
from django.test import Client, override_settings
from wagtail.models import Page

from open_ams import demo
from open_ams.directory.models import DirectorySettings
from open_ams.portal.models import ThemeSettings
from open_ams.website import headings
from open_ams.website.models import ContentPage, HomePage, MembersOnly, NewsPost

pytestmark = pytest.mark.django_db

TODAY = datetime.date(2026, 6, 15)


@pytest.fixture(autouse=True)
def built(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)  # the pictures and the documents step's PDFs
    cache.clear()
    return demo.build(members=40, seed=5, today=TODAY)


def test_every_demo_page_answers_a_visitor():
    restricted = set(MembersOnly.objects.values_list("page_id", flat=True))
    pages = Page.objects.live().filter(depth__gt=1).specific()
    assert pages.count() >= 15
    client = Client()
    with override_settings(WEBSITE=True):
        for page in pages:
            response = client.get(page.url)
            if page.pk in restricted:
                assert response.status_code == 302 and "login" in response["Location"], page.url
            else:
                assert response.status_code == 200, page.url
        assert client.get("/news/feed/").status_code == 200
        assert client.get("/sitemap.xml").status_code == 200


def test_every_demo_page_passes_the_heading_check_and_has_headings_to_check():
    pages = Page.objects.live().filter(depth__gt=1).specific()
    assert {page.url: headings.problems(page) for page in pages if headings.problems(page)} == {}
    join = ContentPage.objects.get(slug="join")
    assert [h.level for h in headings.outline(join.body)] == [2, 3, 3, 2, 2]


def test_pictures_have_alt_text_or_are_decorative():
    home = HomePage.objects.get()
    first = home.body[0]
    assert first.block_type == "image" and first.value["decorative"] and first.value["alt"] == ""
    history = ContentPage.objects.get(slug="history")
    image = next(b.value for b in history.body if b.block_type == "image")
    assert image["alt"] and not image["decorative"]
    with_images = NewsPost.objects.exclude(image=None)
    assert with_images.count() == 3 and all(post.image_alt for post in with_images)
    assert home.share_image == NewsPost.objects.order_by("-date").first().image
    with override_settings(WEBSITE=True):
        html = Client().get("/").content.decode()
    assert html.count('alt=""') == 2  # the logo (the name is beside it) and the decorative picture


def test_the_theme_and_the_directory_are_on():
    theme = ThemeSettings.load()
    assert theme.brand == "#0b5d4b" and theme.logo is not None and theme.favicon == theme.logo
    theme.full_clean()  # passes the contrast checks
    with override_settings(WEBSITE=True):
        html = Client().get("/").content.decode()
    assert 'class="site-logo"' in html
    assert DirectorySettings.load().enabled
