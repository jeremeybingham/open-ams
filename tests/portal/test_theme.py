# SPDX-License-Identifier: AGPL-3.0-or-later
"""The theme of the portal and the website (#128, D-0187): contrast checks, the stylesheet and font files, the logo
and favicon, the staff screen and the templates documented as safe to override."""

import pathlib
import re

import pytest
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.template.loader import get_template
from django.test import override_settings
from django.urls import reverse
from wagtail.images.models import Image
from wagtail.images.tests.utils import get_test_image_file

from open_ams.portal import theme
from open_ams.portal.models import ThemeSettings
from tests.helpers import with_mfa
from tests.memberships.test_memberships import make_user

pytestmark = pytest.mark.django_db

ROOT = pathlib.Path(__file__).resolve().parents[2]
WOFF2 = b"wOF2" + b"\0" * 60


@pytest.fixture
def media(tmp_path):
    with override_settings(MEDIA_ROOT=tmp_path):
        yield tmp_path


# --- contrast ---


def test_contrast_ratios_follow_wcag():
    assert round(theme.contrast("#000000", "#ffffff"), 2) == 21.0
    assert theme.contrast("#1d4e89", "#1d4e89") == 1.0
    assert round(theme.contrast("#767676", "#ffffff"), 2) == 4.54  # the lightest grey that passes on white
    assert theme.contrast("#ffffff", "#777777") < theme.TEXT


def test_the_default_colours_pass_and_match_both_stylesheets():
    theme.check_contrast(theme.DEFAULT_COLOURS, {k: k for k in theme.DEFAULT_COLOURS})
    for prefix, path in (("portal", "src/open_ams/portal/static/portal/portal.css"),
                         ("site", "src/open_ams/website/static/website/website.css")):  # fmt: skip
        declared = dict(re.findall(rf"--{prefix}-([a-z-]+): (#[0-9a-f]{{6}});", (ROOT / path).read_text()))
        assert declared, path
        names = {"background": "surface"} if prefix == "site" else {}
        for name, value in declared.items():
            key = names.get(name, name.replace("-", "_"))
            assert theme.DEFAULT_COLOURS[key] == value, (path, name)


def test_a_failing_pair_is_refused_on_save_with_its_ratio():
    settings = ThemeSettings.load()
    settings.brand = "#7FA7D9"  # light blue: white header text on it is about 2.5:1
    with pytest.raises(ValidationError) as refused:
        settings.full_clean()
    errors = refused.value.message_dict
    assert set(errors) == {"brand_text", "brand"}  # white text on it, and it as links on white
    message = " ".join(m for messages in errors.values() for m in messages)
    assert "2.49:1" in message and "4.5:1" in message
    assert settings.brand == "#7fa7d9"  # kept in lower case


def test_a_ratio_just_under_the_minimum_is_never_shown_as_the_minimum():
    labels = {k: k for k in theme.DEFAULT_COLOURS}
    with pytest.raises(ValidationError) as refused:
        theme.check_contrast({"text": "#777777", "surface": "#ffffff"}, labels)  # 4.478:1
    assert "4.47:1" in str(refused.value)


def test_the_focus_outline_needs_three_to_one_only():
    labels = {k: k for k in theme.DEFAULT_COLOURS}
    theme.check_contrast({"focus": "#949494", "surface": "#ffffff"}, labels)  # 3.03:1
    with pytest.raises(ValidationError):
        theme.check_contrast({"focus": "#999999", "surface": "#ffffff"}, labels)


# --- the stylesheet and fonts ---


def test_the_stylesheet_answers_with_the_website_off_and_needs_no_login(client):
    settings = ThemeSettings.load()
    settings.brand = "#123456"
    settings.save()
    response = client.get(reverse("theme:css"))
    assert response.status_code == 200 and response["Content-Type"].startswith("text/css")
    css = response.content.decode()
    assert "--portal-brand: #123456;" in css and "--site-brand: #123456;" in css
    assert "--site-background: #ffffff;" in css  # website pages sit on the panel colour
    assert "no-cache" in response["Cache-Control"]
    current = client.get(reverse("theme:css"), {"v": ThemeSettings.load().version})
    assert "immutable" in current["Cache-Control"] and "max-age=31536000" in current["Cache-Control"]


def test_portal_and_website_pages_link_the_theme_after_their_own_stylesheet(client):
    html = client.get(reverse("account_login")).content.decode()
    assert html.index("portal/portal.css") < html.index("/theme/theme.css?v=")
    assert '<link rel="icon" type="image/svg+xml" href="/static/branding/mark.svg">' in html
    with override_settings(WEBSITE=True):
        html = client.get("/").content.decode()
    assert html.index("website/website.css") < html.index("/theme/theme.css?v=")


def test_a_system_font_stack_needs_no_font_file(client):
    settings = ThemeSettings.load()
    settings.body_font, settings.heading_font = "transitional", "geometric"
    settings.save()
    css = client.get(reverse("theme:css")).content.decode()
    assert f"--portal-font: {theme.FONT_STACKS['transitional'][1]};" in css
    assert f"--site-heading-font: {theme.FONT_STACKS['geometric'][1]};" in css
    assert "@font-face" not in css and "url(" not in css


def test_an_uploaded_font_is_served_from_the_install(client, media):
    settings = ThemeSettings.load()
    settings.heading_font_file.save("brand.woff2", ContentFile(WOFF2))
    css = client.get(reverse("theme:css")).content.decode()
    assert '"open-ams heading", system-ui' in css
    url = re.search(r'url\("([^"]+)"\) format\("woff2"\)', css).group(1)
    assert url.startswith("/theme/fonts/heading?v=")
    response = client.get(url)
    assert response.status_code == 200 and response["Content-Type"] == "font/woff2"
    assert b"".join(response.streaming_content) == WOFF2
    assert client.get(reverse("theme:font", args=["body"])).status_code == 404  # none uploaded
    assert client.get(reverse("theme:font", args=["logo"])).status_code == 404


@pytest.mark.parametrize(
    ("name", "content", "code"),
    [
        ("font.woff2", b"<svg onload=alert(1)>", "font_format"),  # a font's name, not a font
        ("font.woff2", b"wOF2" + b"\0" * (2 * 1024 * 1024), "font_size"),
    ],
)
def test_only_small_woff_files_are_accepted_as_fonts(name, content, code):
    with pytest.raises(ValidationError) as refused:
        theme.validate_font_file(SimpleUploadedFile(name, content))
    assert refused.value.code == code
    theme.validate_font_file(SimpleUploadedFile("ok.woff", b"wOFF" + b"\0" * 10))


# --- logo and favicon ---


def test_the_logo_and_favicon_show_on_portal_and_website(client, media):
    settings = ThemeSettings.load()
    settings.logo = Image.objects.create(title="Logo", file=get_test_image_file())
    settings.favicon = Image.objects.create(title="Icon", file=get_test_image_file())
    settings.save()
    html = client.get(reverse("account_login")).content.decode()
    assert re.search(r'<img [^>]*alt=""[^>]*class="site-logo"|<img [^>]*class="site-logo"[^>]*alt=""', html)
    assert re.search(r'<link rel="icon" type="image/png" href="/media/images/[^"]+\.png">', html)
    assert 'class="visually-hidden"' not in html.split("</header>")[0]  # the name shows beside the logo
    settings.show_name = False
    settings.save()
    with override_settings(WEBSITE=True):
        html = client.get("/").content.decode()
    header = html.split("</header>")[0]
    assert '<a class="site-brand" href="/">' in header and '<span class="visually-hidden">Open AMS</span>' in header


# --- the staff screen ---


def _form(**changes) -> dict:
    data = {key: value for key, value in theme.DEFAULT_COLOURS.items()}
    data |= {"show_name": "on", "body_font": "system", "heading_font": "system"}
    return data | changes


def _edit_url() -> str:
    return reverse("wagtailsettings:edit", args=["portal", "themesettings", ThemeSettings.load().pk])


def test_the_executive_role_changes_the_theme_and_sees_failing_pairs_refused(client):
    client.force_login(with_mfa(make_user("boss", "executive")))
    url = _edit_url()
    response = client.post(url, _form(brand="#7fa7d9"))
    assert response.status_code == 200 and "2.49:1" in response.content.decode()
    assert ThemeSettings.load().brand == theme.DEFAULT_COLOURS["brand"]
    response = client.post(url, _form(brand="#0b3d2e"))
    assert response.status_code == 302 and ThemeSettings.load().brand == "#0b3d2e"


def test_roles_without_the_right_cannot_change_the_theme(client):
    client.force_login(with_mfa(make_user("clerk", "membership")))
    client.post(_edit_url(), _form(brand="#0b3d2e"))
    assert ThemeSettings.load().brand == theme.DEFAULT_COLOURS["brand"]


# --- template overrides ---


def test_every_template_documented_as_safe_to_override_exists():
    doc = (ROOT / "docs/theming.md").read_text()
    section = doc.split("## Templates safe to override")[1].split("\n## ")[0]
    names = re.findall(r"^\| `([a-z_/]+\.html)` \|", section, re.M)
    assert len(names) >= 10
    for name in names:
        get_template(name)


def test_a_template_in_the_templates_dir_replaces_ours(client, tmp_path):
    from django.conf import settings

    (tmp_path / "portal" / "includes").mkdir(parents=True)
    (tmp_path / "portal" / "includes" / "brand.html").write_text("<span>Our own brand</span>")
    templates = [{**settings.TEMPLATES[0], "DIRS": [str(tmp_path)]}]
    with override_settings(TEMPLATES=templates):
        html = client.get(reverse("account_login")).content.decode()
    assert "Our own brand" in html


def test_the_theme_screen_shows_each_colour_as_a_picker_beside_its_hex_value(client):
    user = make_user("theme-editor")
    user.is_superuser = user.is_staff = True
    user.save()
    with_mfa(user)
    client.force_login(user)
    page = client.get(reverse("wagtailsettings:edit", args=["portal", "themesettings", ThemeSettings.load().pk]))
    html = page.content.decode()
    assert 'type="text" name="brand"' in html and 'value="#1d4e89"' in html.replace("\n", " ")
    assert html.count('class="oams-colour"') == len(theme.DEFAULT_COLOURS)
    assert "portal/colour-field.js" in html
