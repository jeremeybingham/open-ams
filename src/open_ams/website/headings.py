# SPDX-License-Identifier: AGPL-3.0-or-later
"""The heading-order check for website pages (#134, D-0185).

Every page template gives the page's title as its one ``h1``; what editors add below it (headings in rich text, the
headings of call-to-action, people and report blocks) must not skip a level (an ``h2`` before any ``h3``, an ``h3``
before any ``h4``) and must not be empty. ``problems(page)`` lists what breaks that, read from the page's block
fields as they stand (saved or not). The page editor warns on saving a draft and refuses to publish while there are
problems (``open_ams.website.page_forms``). It reads the blocks, not the rendered page: the templates' own headings
are covered by the axe checks in the browser tests.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from html.parser import HTMLParser

from django.utils.translation import gettext as _

STREAM_FIELDS = ("body", "intro")  # the block fields of the page types, shown right after the title
BLOCK_HEADINGS = {"call_to_action": 2, "people": 2, "report": 2}  # the level each block's template gives its heading


@dataclass(frozen=True)
class Heading:
    level: int
    text: str


class _Headings(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.found: list[Heading] = []
        self._open: int | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if len(tag) == 2 and tag[0] == "h" and tag[1] in "123456":
            self._open, self._text = int(tag[1]), []

    def handle_endtag(self, tag):
        if self._open is not None and tag == f"h{self._open}":
            self.found.append(Heading(self._open, " ".join("".join(self._text).split())))
            self._open = None

    def handle_data(self, data):
        if self._open is not None:
            self._text.append(data)


def _in_html(html: str) -> list[Heading]:
    parser = _Headings()
    parser.feed(html)
    parser.close()
    return parser.found


def outline(stream: Iterable) -> Iterator[Heading]:
    """The headings a stream of body blocks puts on the page, in order."""
    for block in stream:
        kind = block.block_type
        if kind == "rich_text":
            yield from _in_html(block.value.source)
        elif kind in BLOCK_HEADINGS:
            text = (block.value.get("heading") or "").strip()
            if text:  # the people and report blocks leave out a heading they were not given
                yield Heading(BLOCK_HEADINGS[kind], text)


def check(headings: Iterable[Heading]) -> list[str]:
    """What is wrong with headings that follow the page's ``h1``, as sentences for the editor."""
    found: list[str] = []
    previous = 1
    for heading in headings:
        label = heading.text or _("(empty)")
        if heading.level == 1:
            found.append(_("The heading “%(text)s” is a second level 1 heading: the title is the only one.")
                         % {"text": label})  # fmt: skip
        elif heading.level > previous + 1:
            found.append(
                _("The heading “%(text)s” (level %(level)s) skips a level: it follows level %(previous)s.")
                % {"text": label, "level": heading.level, "previous": previous}
            )
        if not heading.text:
            found.append(_("A level %(level)s heading is empty.") % {"level": heading.level})
        previous = heading.level
    return found


def problems(page) -> list[str]:
    """The heading problems of a page's block fields (``body``, or a form page's ``intro``)."""
    found: list[str] = []
    for name in STREAM_FIELDS:
        stream = getattr(page, name, None)
        if stream is not None and hasattr(stream, "stream_block"):
            found += check(outline(stream))
    return found
