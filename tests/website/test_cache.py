# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page cache and cache headers of public pages (#132): what is kept, who is answered from it, what empties it.
Names are invented."""

import pytest
from django.conf import settings
from django.core.cache import caches
from django.test import Client, override_settings
from wagtail.contrib.redirects.models import Redirect
from wagtail.images.models import Image
from wagtail.images.tests.utils import get_test_image_file
from wagtail.models import Page, PageViewRestriction
from wagtail.rich_text import RichText

from open_ams.accounts.models import User
from open_ams.groups.models import Group, GroupType
from open_ams.portal.models import ThemeSettings
from open_ams.website.models import ContentPage, FooterSettings, FormField, FormPage, HomePage, Menu
from tests.website.test_pages import videos  # noqa: F401 (videos is a fixture)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def empty():
    caches["pages"].clear()
    yield
    caches["pages"].clear()


@pytest.fixture
def page() -> ContentPage:
    home = HomePage.objects.get()
    return home.add_child(
        instance=ContentPage(
            title="Visiting the light", slug="visiting", body=[("rich_text", RichText("<p>Open daily.</p>"))]
        )
    )


def get(client, path: str, **extra):
    with override_settings(WEBSITE=True):
        return client.get(path, **extra)


def retitle_quietly(page, title: str) -> None:
    """Change the stored page without any signal, as if another process had: only the cache can hide it."""
    Page.objects.filter(pk=page.pk).update(title=title)


def test_a_public_page_is_kept_and_served_to_the_next_visitor(client, page):
    first = get(client, "/visiting/")
    assert first.status_code == 200
    assert "public" in first["Cache-Control"] and f"max-age={settings.WEBSITE_MAX_AGE}" in first["Cache-Control"]
    assert "Cookie" in first["Vary"]
    retitle_quietly(page, "Changed behind the cache")
    again = get(Client(), "/visiting/")
    assert again.status_code == 200 and "Visiting the light" in again.content.decode()
    assert "public" in again["Cache-Control"]


def test_publishing_empties_the_cache(client, page):
    get(client, "/visiting/")
    page.title = "Visiting hours"
    page.save_revision().publish()
    assert "Visiting hours" in get(client, "/visiting/").content.decode()


def test_unpublishing_empties_the_cache(client, page):
    get(client, "/visiting/")
    page.unpublish()
    assert get(client, "/visiting/").status_code == 404


@pytest.mark.parametrize(
    "change",
    [
        lambda: Menu.objects.get(location=Menu.Location.MAIN).save(),
        lambda: FooterSettings.load().save(),
        lambda: ThemeSettings.load().save(),
        lambda: Redirect.objects.create(old_path="/old", redirect_link="/visiting/"),
        lambda: Group.objects.create(name="Lamp Board", type=GroupType.objects.get(code="board"), visibility="public"),
    ],
    ids=["menu", "footer", "theme", "redirect", "group"],
)
def test_what_pages_show_empties_the_cache_when_it_changes(client, page, change):
    get(client, "/visiting/")
    retitle_quietly(page, "Seen after the change")
    change()
    assert "Seen after the change" in get(client, "/visiting/").content.decode()


def test_an_image_change_empties_the_cache(client, page, tmp_path):
    get(client, "/visiting/")
    retitle_quietly(page, "Seen after the image")
    with override_settings(MEDIA_ROOT=tmp_path):
        Image.objects.create(title="Lamp", file=get_test_image_file())
    assert "Seen after the image" in get(client, "/visiting/").content.decode()


def test_a_page_made_members_only_leaves_the_cache_at_once(client, page):
    get(client, "/visiting/")
    PageViewRestriction.objects.create(page=page, restriction_type=PageViewRestriction.LOGIN)
    response = get(client, "/visiting/")
    assert response.status_code == 302 and "private" in response["Cache-Control"]


def test_a_restricted_page_is_never_kept(page):
    PageViewRestriction.objects.create(page=page, restriction_type=PageViewRestriction.LOGIN)
    user = User.objects.create_user("ada@example.org", password="a long passphrase here")
    member = Client()
    member.force_login(user)
    seen = get(member, "/visiting/")
    assert seen.status_code == 200 and "private" in seen["Cache-Control"]
    assert get(Client(), "/visiting/").status_code == 302


def test_a_signed_in_visitor_is_neither_answered_from_nor_stored_in_the_cache(page):
    get(Client(), "/visiting/")  # kept for visitors without a session
    retitle_quietly(page, "Fresh for the member")
    user = User.objects.create_user("bea@example.org", password="a long passphrase here")
    member = Client()
    member.force_login(user)
    seen = get(member, "/visiting/")
    assert "Fresh for the member" in seen.content.decode() and "private" in seen["Cache-Control"]
    assert "public" not in seen["Cache-Control"]
    assert "Visiting the light" in get(Client(), "/visiting/").content.decode()  # the kept copy is untouched


def test_a_signed_in_answer_never_reaches_anonymous_visitors(page):
    user = User.objects.create_user("cy@example.org", password="a long passphrase here")
    member = Client()
    member.force_login(user)
    get(member, "/visiting/")
    retitle_quietly(page, "Fresh for the visitor")
    assert "Fresh for the visitor" in get(Client(), "/visiting/").content.decode()


def test_a_query_string_is_never_kept(client, page):
    get(client, "/visiting/?utm_source=x")
    retitle_quietly(page, "Fresh again")
    assert "Fresh again" in get(client, "/visiting/").content.decode()
    assert "private" in get(client, "/visiting/?a=1")["Cache-Control"]


def test_a_form_page_is_never_kept(client):
    home = HomePage.objects.get()
    form = home.add_child(instance=FormPage(title="Write to us", slug="write", notify="desk@example.org"))
    FormField.objects.create(page=form, label="Your message", field_type="multiline", required=True)
    first = get(client, "/write/")
    assert first.status_code == 200 and "csrfmiddlewaretoken" in first.content.decode()
    assert "private" in first["Cache-Control"]
    retitle_quietly(form, "Write to the keepers")
    assert "Write to the keepers" in get(Client(), "/write/").content.decode()


def test_a_kept_page_keeps_its_video_frames_in_the_policy(client, videos):  # noqa: F811
    video = {"video": "https://www.youtube.com/watch?v=abc123", "title": "Our spring talk"}
    HomePage.objects.get().add_child(instance=ContentPage(title="Watch", slug="watch", body=[("video", video)]))
    first = get(client, "/watch/")
    again = get(Client(), "/watch/")
    for response in (first, again):
        assert "youtube-nocookie.com" in response["Content-Security-Policy"]


@override_settings(WEBSITE_PAGE_CACHE_SECONDS=0)
def test_with_the_cache_off_pages_are_built_each_time_but_still_public(client, page):
    get(client, "/visiting/")
    retitle_quietly(page, "Built again")
    response = get(client, "/visiting/")
    assert "Built again" in response.content.decode() and "public" in response["Cache-Control"]


def test_turning_the_website_off_hides_kept_pages(client, page):
    get(client, "/visiting/")
    with override_settings(WEBSITE=False):
        assert client.get("/visiting/").status_code == 404  # the switch is read before the cache
