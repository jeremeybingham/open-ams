# SPDX-License-Identifier: AGPL-3.0-or-later
"""The staff shell's look (#156): the association's name, our mark and favicon, and the colour stylesheet."""

import pytest
from django.contrib.staticfiles import finders
from django.test import override_settings
from django.urls import reverse

from open_ams.accounts.models import User
from tests.helpers import with_mfa

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("name", ["wagtailadmin_home", "open_ams_people:list", "wagtailadmin_account"])
def test_staff_pages_carry_our_name_mark_and_colours(client, name):
    client.force_login(with_mfa(User.objects.create_superuser("staff@example.org", password="a long passphrase here")))
    with override_settings(SITE_NAME="Riverbend Association"):
        html = client.get(reverse(name)).content.decode()
    assert "- Riverbend Association</title>" in " ".join(html.split())
    assert '<span class="oams-mark-name">Riverbend Association</span>' in html
    assert '<link rel="icon" type="image/svg+xml" href="/static/branding/mark.svg">' in html
    assert html.index("wagtailadmin/css/core") < html.index("branding/staff-colours.css")
    assert "wagtailadmin/images/favicon" not in html


@pytest.mark.parametrize("name", ["mark.svg", "staff.css", "staff-colours.css"])
def test_the_static_files_exist(name):
    assert finders.find(f"branding/{name}")
