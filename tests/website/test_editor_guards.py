# SPDX-License-Identifier: AGPL-3.0-or-later
"""Editor guards for accessibility (#134, D-0185): alt text or a decorative mark on every image, and the heading-order
check that warns on saving a draft and refuses publishing."""

import pytest
from django.contrib.messages import get_messages
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse
from wagtail import blocks as wagtail_blocks
from wagtail.images.models import Image
from wagtail.images.tests.utils import get_test_image_file
from wagtail.rich_text import RichText
from wagtail.test.utils.form_data import nested_form_data, rich_text, streamfield

from open_ams.website import blocks, headings
from open_ams.website.models import ContentPage, HomePage, NewsIndexPage, NewsPost
from tests.website.test_members_only import staff_client

pytestmark = pytest.mark.django_db


@pytest.fixture
def home() -> HomePage:
    return HomePage.objects.get()


@pytest.fixture
def photo(tmp_path):
    with override_settings(MEDIA_ROOT=tmp_path):
        yield Image.objects.create(title="Lamp", file=get_test_image_file())


def body(*items) -> wagtail_blocks.StreamValue:
    return blocks.BodyBlock().to_python([{"type": kind, "value": value} for kind, value in items])


def text(html: str) -> tuple:
    return ("rich_text", RichText(html).source)


# --- images ---


def test_an_image_needs_alt_text_unless_marked_decorative(photo):
    block = blocks.ImageBlock()
    with pytest.raises(ValidationError):
        block.clean(block.to_python({"image": photo.pk, "alt": " ", "decorative": False}))
    kept = block.clean(block.to_python({"image": photo.pk, "alt": "A lamp", "decorative": False}))
    assert kept["alt"] == "A lamp"
    plain = block.clean(block.to_python({"image": photo.pk, "alt": "ignored", "decorative": True}))
    assert plain["alt"] == ""
    with override_settings(MEDIA_ROOT=photo.file.storage.location):
        assert 'alt=""' in block.render(plain) and 'alt="A lamp"' in block.render(kept)


def test_a_news_image_marked_decorative_needs_no_alt_text(home, photo):
    index = home.add_child(instance=NewsIndexPage(title="News", slug="news"))
    post = NewsPost(title="Pic", slug="pic", summary="See it.", image=photo, image_decorative=True, image_alt="x")
    post.clean()
    assert post.image_alt == ""
    index.add_child(instance=post)
    with override_settings(MEDIA_ROOT=photo.file.storage.location):
        assert post.sharing() == (photo, "")  # no og:image:alt for a decorative image


# --- the heading-order check ---


def test_headings_may_not_skip_a_level_or_be_empty():
    good = body(text("<h2>About</h2><h3>History</h3><h4>Early</h4><h2>Join</h2>"), text("<h3>Fees</h3>"))
    assert headings.problems(ContentPage(body=good)) == []
    skipped = body(text("<h3>History</h3>"))
    assert "skips a level" in headings.problems(ContentPage(body=skipped))[0]
    deep = body(text("<h2>About</h2><h4>Early</h4>"))
    assert len(headings.problems(ContentPage(body=deep))) == 1
    empty = body(text("<h2> </h2>"))
    assert "empty" in headings.problems(ContentPage(body=empty))[0]


def test_block_headings_count_as_level_two():
    cta = {"heading": "Join us", "text": "", "link": {"label": "Go", "page": None, "url": "https://example.org"}}
    after_cta = body(("call_to_action", cta), text("<h3>Fees</h3>"))
    assert headings.problems(ContentPage(body=after_cta)) == []
    # a people block without a heading adds none, so the h3 after it follows the h1
    nameless = body(("people", {"heading": "", "group": ""}), text("<h3>Fees</h3>"))
    assert len(headings.problems(ContentPage(body=nameless))) == 1


# --- the page editor ---


def _edit(client, page: ContentPage, html: str, action: str):
    data = nested_form_data(
        {"title": page.title, "slug": page.slug, "body": streamfield([("rich_text", rich_text(html))])}
    )
    data[action] = "1"
    client.get(reverse("wagtailadmin_pages:edit", args=[page.pk]))
    data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
    return client.post(reverse("wagtailadmin_pages:edit", args=[page.pk]), data)


def test_publishing_is_refused_while_headings_skip_a_level_and_a_draft_saves_with_a_warning(home):
    page = home.add_child(instance=ContentPage(title="History", slug="history"))
    client, _user = staff_client("website_editor")
    refused = _edit(client, page, "<h4>Early days</h4>", "action-publish")
    assert refused.status_code == 200 and "Fix the headings before publishing" in refused.content.decode()
    page.refresh_from_db()
    assert not page.body and not page.has_unpublished_changes

    saved = _edit(client, page, "<h4>Early days</h4>", "action-draft")
    assert saved.status_code == 302
    warnings = [str(m) for m in get_messages(saved.wsgi_request)]
    assert any("Check the headings before publishing" in m and "skips a level" in m for m in warnings)
    page.refresh_from_db()
    assert page.has_unpublished_changes and not page.body  # the draft holds the change, the live page does not

    published = _edit(client, page, "<h2>Early days</h2>", "action-publish")
    assert published.status_code == 302
    page.refresh_from_db()
    assert "Early days" in page.body[0].value.source
