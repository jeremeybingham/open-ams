# SPDX-License-Identifier: AGPL-3.0-or-later
"""The news feed (Atom) of a news index page (D-0186)."""

import datetime

from django.contrib.syndication.views import Feed
from django.utils import timezone
from django.utils.feedgenerator import Atom1Feed


class NewsFeed(Feed):
    feed_type = Atom1Feed

    def __init__(self, index) -> None:
        super().__init__()
        self.index = index
        self.request = None

    def __call__(self, request, *args, **kwargs):
        self.request = request
        return super().__call__(request, *args, **kwargs)

    def title(self) -> str:
        return self.index.title

    def link(self) -> str:
        return self.index.get_url(self.request)

    def subtitle(self) -> str:
        return self.index.intro

    def items(self):
        from open_ams.website.models import FEED_ITEMS

        return self.index.posts()[:FEED_ITEMS]

    def item_title(self, item) -> str:
        return item.title

    def item_description(self, item) -> str:
        return item.summary

    def item_link(self, item) -> str:
        return item.get_url(self.request)

    def item_pubdate(self, item) -> datetime.datetime:
        return datetime.datetime.combine(item.date, datetime.time(), tzinfo=timezone.get_current_timezone())

    def item_updateddate(self, item) -> datetime.datetime | None:
        return item.last_published_at
