# SPDX-License-Identifier: AGPL-3.0-or-later
"""The website's staff screens: the menus (a snippet, D-0186) and the footer setting.

With the website off (D-0185), the staff shell hides what is only about pages: the page explorer, page search,
page reports, workflows, the menus, the footer and search engine settings, redirects and the dashboard's page
panels. Hidden, not locked: the screens still answer at their addresses, and what is edited there is not served
until the website is on."""

from django.conf import settings
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.site_summary import PagesSummaryItem
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet

from open_ams.permissions.wagtail import ServicePermissionPolicy
from open_ams.website.models import Menu


class MenuViewSet(SnippetViewSet):
    model = Menu
    icon = "list-ul"
    menu_label = _("Website menus")
    menu_name = "website-menus"
    add_to_admin_menu = True
    menu_order = 210
    list_display = ("__str__",)

    @property
    def permission_policy(self):
        return ServicePermissionPolicy(self.model)


register_snippet(MenuViewSet)

PAGE_REPORTS = {"locked-pages", "workflows", "workflow-tasks", "aging-pages", "page-types-usage"}
PAGE_SETTINGS = {
    "workflows",
    "workflow-tasks",
    "website-footer-settings",
    "website-search-engine-settings",
    "redirects",
}
PAGE_PANELS = {"workflow_objects_to_moderate", "user_objects_in_workflow_moderation", "recent_edits", "locked_pages"}


def _keep(items: list, hidden: set[str], attribute: str = "name") -> None:
    if not settings.WEBSITE:
        items[:] = [item for item in items if getattr(item, attribute, None) not in hidden]


@hooks.register("construct_main_menu")
def hide_explorer(request, menu_items: list) -> None:
    _keep(menu_items, {"explorer", "website-menus", "snippets"})


@hooks.register("construct_reports_menu")
def hide_page_reports(request, menu_items: list) -> None:
    _keep(menu_items, PAGE_REPORTS)


@hooks.register("construct_settings_menu")
def hide_page_settings(request, menu_items: list) -> None:
    _keep(menu_items, PAGE_SETTINGS)


@hooks.register("construct_search")
def hide_page_search(request, search_areas: list) -> None:
    _keep(search_areas, {"pages"})


@hooks.register("construct_homepage_panels")
def hide_page_panels(request, panels: list) -> None:
    _keep(panels, PAGE_PANELS)


@hooks.register("construct_homepage_summary_items")
def hide_page_count(request, summary_items: list) -> None:
    if not settings.WEBSITE:
        summary_items[:] = [item for item in summary_items if not isinstance(item, PagesSummaryItem)]
