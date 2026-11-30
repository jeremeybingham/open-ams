# SPDX-License-Identifier: AGPL-3.0-or-later
"""Uploaded files on S3-compatible storage (D-0185, #132), chosen by ``OPEN_AMS_S3_BUCKET``.

The bucket stays private: nothing in it is ever linked to directly. A file's address is the install's own
``MEDIA_URL`` path, as on the volume, so pages and the Content Security Policy (``img-src 'self'``, D-0143) are the same
whichever storage holds the files. Only image renditions are answered there (``open_ams.website.media``); everything
else (evidence, letters, report results, documents) is read by the views that check who may see it.
"""

from urllib.parse import urljoin

from django.conf import settings
from django.utils.encoding import filepath_to_uri
from storages.backends.s3 import S3Storage


class PrivateS3Storage(S3Storage):
    """django-storages' S3 backend with addresses on this install instead of signed bucket links."""

    def url(self, name, parameters=None, expire=None, http_method=None):
        return urljoin(settings.MEDIA_URL, filepath_to_uri(name))
