# SPDX-License-Identifier: AGPL-3.0-or-later
"""The website's staff screens: the menus (a snippet, D-0186) and the footer setting; who may read form submissions
(#131).

With the website off (D-0185), the staff shell hides what is only about pages: the page explorer, page search,
page reports, workflows, the menus, the footer and search engine settings, redirects and the dashboard's page
panels. Hidden, not locked: the screens still answer at their addresses, and what is edited there is not served
until the website is on."""

from django.conf import settings
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.site_summary import PagesSummaryItem
from wagtail.admin.viewsets.model import ModelViewSet
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet

from open_ams.permissions import can, staff
from open_ams.permissions.wagtail import ServicePermissionPolicy
from open_ams.website import members_only
from open_ams.website.models import MembersOnly, Menu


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


class MembersOnlyViewSet(ModelViewSet):
    """Members-only pages (#130): which pages, and the membership types and groups that may see them."""

    model = MembersOnly
    icon = "lock"
    menu_label = _("Members-only pages")
    name = "website-members-only"
    add_to_settings_menu = True
    list_display = ("__str__",)
    form_fields = ("page", "membership_types", "groups")

    @property
    def permission_policy(self):
        return ServicePermissionPolicy(self.model)


members_only_viewset = MembersOnlyViewSet()


@hooks.register("register_admin_viewset")
def register_members_only():
    return members_only_viewset


@hooks.register("before_serve_page")
def check_members_only(page, request, serve_args, serve_kwargs):
    """Refuse a members-only page to a signed-in person its rules do not admit (#130)."""
    return members_only.refused(page, request)


@hooks.register("filter_form_submissions_for_user")
def form_submissions_need_permission(user, editable_forms):
    """Submissions are personal data (#131): page rights let an editor build a form, not read what was sent."""
    if can(staff(user), "website.view_form_submissions"):
        return editable_forms
    return editable_forms.none()


PAGE_REPORTS = {"locked-pages", "workflows", "workflow-tasks", "aging-pages", "page-types-usage"}
PAGE_SETTINGS = {
    "workflows",
    "workflow-tasks",
    "website-footer-settings",
    "website-search-engine-settings",
    "redirects",
    "website-members-only",
    "sites",
}
PAGE_PANELS = {"workflow_objects_to_moderate", "user_objects_in_workflow_moderation", "recent_edits", "locked_pages"}


def _keep(items: list, hidden: set[str], attribute: str = "name") -> None:
    if not settings.WEBSITE:
        items[:] = [item for item in items if getattr(item, attribute, None) not in hidden]


@hooks.register("construct_main_menu")
def hide_explorer(request, menu_items: list) -> None:
    _keep(menu_items, {"explorer", "website-menus", "snippets", "forms"})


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


def warn_about_headings(request, page):
    """Saving a draft with headings that skip a level goes through with a warning; publishing is refused by the
    page form (#134, ``open_ams.website.page_forms``)."""
    from django.contrib import messages

    from open_ams.website import headings

    if not request.accepts("text/html"):
        return  # an autosave answered in JSON: the editor shows the problems when the page is published
    found = headings.problems(page)
    if found:
        messages.warning(request, " ".join([str(_("Check the headings before publishing:")), *found]))


hooks.register("after_create_page", warn_about_headings)
hooks.register("after_edit_page", warn_about_headings)
