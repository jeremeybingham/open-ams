# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import include, path
from django.views.generic import RedirectView
from wagtail.admin import urls as wagtailadmin_urls

from open_ams.api.v1 import api as api_v1
from open_ams.website import media

urlpatterns: list = [
    # One login page for everyone (D-0078): Wagtail's own would skip the second factor.
    path("admin/login/", RedirectView.as_view(pattern_name="account_login", query_string=True)),
    # The staff shell (D-0017): Wagtail admin, with each module's own screens inside it (their wagtail_hooks.py).
    path("admin/", include(wagtailadmin_urls)),
    path("accounts/", include("allauth.urls")),
    # The first-run setup screen (#198, D-0206).
    path("setup/", include("open_ams.setup.urls")),
    # An invitation to the member portal (#183, D-0201).
    path("invite/", include("open_ams.accounts.urls")),
    # Joining online by application (#183, D-0201): the only way to get a login without staff.
    path("join/", include("open_ams.memberships.urls_join")),
    # The member portal (D-0075, D-0142).
    path("portal/memberships/", include("open_ams.memberships.urls_portal")),
    path("portal/requirements/", include("open_ams.requirements.urls_portal")),
    path("portal/documents/", include("open_ams.documents.urls_portal")),
    path("portal/directory/", include("open_ams.directory.urls_portal")),
    # The member directory's snippet for other sites (D-0193).
    path("directory/", include("open_ams.directory.urls_public")),
    path("check/", include("open_ams.documents.urls_public")),
    path("portal/", include("open_ams.portal.urls")),
    # The theme of the portal and the website (D-0187): its stylesheet and font files.
    path("theme/", include("open_ams.portal.urls_theme")),
    # Image renditions from the file storage, the volume or a private bucket (#132); the Compose proxy answers those
    # on the volume itself.
    path("media/images/<path:name>", media.rendition, name="media_rendition"),
    # The REST API for API clients (D-0018, D-0107, D-0172).
    path("api/v1/", api_v1.urls),
    # The website (D-0185): Wagtail pages at /, or a redirect to the portal while OPEN_AMS_WEBSITE is off. It matches
    # every remaining path, so it stays last.
    path("", include("open_ams.website.urls")),
]
