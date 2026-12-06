# SPDX-License-Identifier: AGPL-3.0-or-later
"""The website module's switch, site setup and page serving (#126, D-0185)."""

import importlib

import pytest
from django.apps import apps
from django.db import connection
from django.test import override_settings
from django.urls import Resolver404, resolve, reverse
from wagtail.models import Page, PageViewRestriction, Site

from open_ams.accounts.models import User
from open_ams.website.models import HomePage
from tests.helpers import with_mfa

pytestmark = pytest.mark.django_db

home_migration = importlib.import_module("open_ams.website.migrations.0002_home_page")


@pytest.fixture
def staff_client(client):
    user = User.objects.create_superuser("staff@example.org", password="a long passphrase here")
    client.force_login(with_mfa(user))
    return client


def test_migration_makes_the_home_page_and_points_the_default_site_at_it():
    home = HomePage.objects.get()
    site = Site.objects.get(is_default_site=True)
    assert site.root_page_id == home.pk
    assert home.title == "Home" and home.live and home.depth == 2
    assert not Page.objects.filter(title="Welcome to your new Wagtail site!").exists()


def test_migration_adds_a_home_page_beside_other_pages_when_the_placeholder_is_gone():
    root = Page.objects.get(depth=1)
    HomePage.objects.get().delete()  # its Site goes with it
    root.refresh_from_db()
    root.add_child(instance=Page(title="Old site", slug="home"))
    with connection.schema_editor() as editor:
        home_migration.create_home_page(apps, editor)
    home = HomePage.objects.get()
    assert home.slug == "website-home" and home.get_parent().pk == root.pk
    assert Site.objects.get(is_default_site=True).root_page_id == home.pk
    assert Page.objects.get(depth=1).numchild == 2
    with connection.schema_editor() as editor:  # a second run changes nothing
        home_migration.create_home_page(apps, editor)
    assert HomePage.objects.count() == 1


def test_next_child_path_counts_in_base_36():
    class Root:
        path, depth = "0001", 1

    class Pages:
        def __init__(self, last):
            self.last = last

        def filter(self, **kwargs):
            return self

        def order_by(self, *args):
            return self

        def first(self):
            return self.last

    class Last:
        path = "00010009"

    assert home_migration._next_child_path(type("P", (), {"objects": Pages(None)}), Root) == "00010001"
    assert home_migration._next_child_path(type("P", (), {"objects": Pages(Last)}), Root) == "0001000A"


def test_off_root_redirects_to_the_portal_and_pages_answer_404(client):
    response = client.get("/")
    assert response.status_code == 302 and response["Location"] == reverse("portal:home")
    assert client.get("/home/").status_code == 404
    assert client.get("/no-such-page/").status_code == 404


def test_on_the_home_page_is_served_at_the_root(client):
    with override_settings(WEBSITE=True):
        response = client.get("/")
        assert response.status_code == 200
        assert "website/base.html" in [t.name for t in response.templates]
        assert "<h1>Home</h1>" in response.content.decode()
        assert client.get("/no-such-page/").status_code == 404


def test_on_members_only_pages_send_visitors_to_the_one_login_page(client):
    PageViewRestriction.objects.create(page=HomePage.objects.get(), restriction_type=PageViewRestriction.LOGIN)
    with override_settings(WEBSITE=True):
        response = client.get("/")
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("account_login") + "?next=/")


def test_the_website_comes_after_the_apps_own_paths():
    for url, name in [
        ("/portal/", "portal:home"),
        ("/check/", "documents_check:form"),
        ("/accounts/login/", "account_login"),
    ]:
        assert resolve(url).view_name == name, url
    assert resolve("/").url_name == "wagtail_serve"
    with override_settings(WEBSITE=True):
        assert resolve("/about/").url_name == "wagtail_serve"


def test_off_other_addresses_resolve_as_if_the_website_were_not_there(client):
    with pytest.raises(Resolver404):
        resolve("/about/")
    # No trailing-slash redirect to a page address that does not exist (the API's own paths included).
    assert client.get("/api/v1/docs").status_code == 404
    assert client.get("/about").status_code == 404


@pytest.mark.parametrize(
    ("website", "shown"),
    [(False, False), (True, True)],
)
def test_page_menus_follow_the_switch(staff_client, website, shown):
    with override_settings(WEBSITE=website):
        home = staff_client.get(reverse("wagtailadmin_home")).content.decode()
    names = ("explorer", "locked-pages", "aging-pages", "workflows", "workflow-tasks", "website-menus")
    for name in (*names, "website-footer-settings", "website-search-engine-settings", "redirects", "sites"):
        assert (f'"name": "{name}"' in home) is shown, name
    assert '"name": "collections"' in home and '"name": "site-history"' in home  # not only about pages: kept


@pytest.mark.parametrize("website", [False, True])
def test_the_page_explorer_root_and_page_usage_load(staff_client, website):
    # Both link to the Sites screens, which need wagtail.sites installed (#155).
    usage = reverse("wagtailadmin_pages:type_use", args=("website", "homepage"))
    with override_settings(WEBSITE=website):
        for url in (reverse("wagtailadmin_explore_root"), usage):
            assert staff_client.get(url).status_code == 200, url


@pytest.mark.parametrize(("website", "kept"), [(False, ["dashboard"]), (True, ["recent_edits", "dashboard"])])
def test_dashboard_page_panels_follow_the_switch(website, kept):
    from wagtail.admin.site_summary import PagesSummaryItem

    from open_ams.website import wagtail_hooks

    panels = [type("Panel", (), {"name": name})() for name in ("recent_edits", "dashboard")]
    summary = [PagesSummaryItem(None), object()]
    with override_settings(WEBSITE=website):
        wagtail_hooks.hide_page_panels(None, panels)
        wagtail_hooks.hide_page_count(None, summary)
    assert [panel.name for panel in panels] == kept
    assert len(summary) == (2 if website else 1)
