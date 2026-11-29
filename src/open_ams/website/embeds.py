# SPDX-License-Identifier: AGPL-3.0-or-later
"""Video embeds from the allowed providers only (D-0186).

Wagtail looks the video up by oEmbed when an editor saves the page (only the providers in ``WAGTAILEMBEDS_FINDERS``)
and keeps the answer in its embed table. We do not put the provider's HTML on the page: we take the player address
out of it, check that it is on an allowed host (``WEBSITE_EMBED_FRAMES``), move YouTube to its no-cookie host and
write our own frame, with a title for screen readers. Pages holding an embed widen their Content Security Policy to
those hosts' frames and nothing else.
"""

import html
import re
from urllib.parse import urlsplit, urlunsplit

from django.conf import settings
from django.utils.csp import CSP

_SRC = re.compile(r"""<iframe\b[^>]*?\bsrc\s*=\s*(["'])(.*?)\1""", re.IGNORECASE | re.DOTALL)
_MOVED = {"www.youtube.com": "www.youtube-nocookie.com", "youtube.com": "www.youtube-nocookie.com"}


def player_url(provider_html: str) -> str | None:
    """The player address in a provider's embed HTML, on an allowed host, or ``None``."""
    found = _SRC.search(provider_html or "")
    if found is None:
        return None
    parts = urlsplit(html.unescape(found.group(2)).strip())
    if parts.scheme != "https" or not parts.hostname:
        return None
    host = _MOVED.get(parts.hostname, parts.hostname)
    url = urlunsplit(("https", host, parts.path, parts.query, ""))
    if f"https://{host}" not in settings.WEBSITE_EMBED_FRAMES:
        return None
    return url


def csp_with_frames() -> dict:
    """The site's policy with frames from the embed providers allowed."""
    return {**settings.SECURE_CSP, "frame-src": [CSP.SELF, *settings.WEBSITE_EMBED_FRAMES]}
