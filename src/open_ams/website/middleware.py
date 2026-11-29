# SPDX-License-Identifier: AGPL-3.0-or-later
"""Website redirects (D-0185, #129): Wagtail's redirect middleware, only while the website is on.

With the website off its addresses answer 404 and the redirects screen is hidden, so a redirect would send visitors
to pages that are not served.
"""

from django.conf import settings
from wagtail.contrib.redirects.middleware import RedirectMiddleware


class Redirects(RedirectMiddleware):
    def process_response(self, request, response):
        if not settings.WEBSITE:
            return response
        return super().process_response(request, response)
