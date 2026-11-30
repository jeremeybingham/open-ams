# SPDX-License-Identifier: AGPL-3.0-or-later
"""Image renditions at ``MEDIA_URL`` from whichever storage holds them (#132).

On the Compose install the proxy answers ``/media/images/`` straight from the volume and passes on only what is not
there; with files in an S3-compatible bucket (``OPEN_AMS_S3_BUCKET``) every rendition comes through here, so the bucket
stays private and pages keep ``img-src 'self'`` (D-0143). Renditions only: original uploads, documents and every other
file are never answered at ``MEDIA_URL``. Renditions are public: Wagtail does not restrict images, and pages that are
not public may show them (D-0189 restricts pages, not images).
"""

import mimetypes

from django.http import FileResponse, Http404, HttpRequest
from django.utils.cache import patch_cache_control
from django.views.decorators.http import require_safe
from wagtail.images.models import get_rendition_storage

TYPES = frozenset({"image/jpeg", "image/png", "image/gif", "image/webp", "image/avif"})
MAX_AGE = 24 * 60 * 60  # as the proxy says for the volume (deploy/compose/Caddyfile)


@require_safe
def rendition(request: HttpRequest, name: str) -> FileResponse:
    parts = name.split("/")
    content_type, _ = mimetypes.guess_type(name)
    if "" in parts or ".." in parts or "." in parts or content_type not in TYPES:
        raise Http404
    storage = get_rendition_storage()
    path = f"images/{name}"
    if not storage.exists(path):
        raise Http404
    response = FileResponse(storage.open(path, "rb"), content_type=content_type)
    patch_cache_control(response, public=True, max_age=MAX_AGE)
    return response
