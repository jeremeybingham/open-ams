# SPDX-License-Identifier: AGPL-3.0-or-later
"""The member directory on the API (D-0172, D-0193): what members see in the portal, for a client with directory
access. It reads as the directory reader, like the portal page, so the client's own scopes do not apply: the
directory's setting and its scopes decide who and what is listed. Off, it answers 404."""

from django.http import HttpRequest
from ninja import Query, Router, Schema
from ninja.errors import HttpError

from open_ams.api import resources

router = Router(tags=["directory"])


class DirectoryField(Schema):
    key: str
    label: str


class DirectoryPage(Schema):
    count: int
    fields: list[DirectoryField]
    results: list[dict[str, str | None]]


class DirectoryQuery(Schema):
    q: str = ""
    type: str = ""
    limit: int = 50
    offset: int = 0


@router.get("", response=DirectoryPage, summary="Search the member directory")
def directory(request: HttpRequest, query: Query[DirectoryQuery]) -> dict:
    """Listed people, by family then given name: ``q`` searches names (and the organization when the directory shows
    it), ``type`` a membership type code. A layer's directory searches are further query parameters by their key.
    ``fields`` lists what each result holds, keyed by catalogue path."""
    from open_ams.api.v1 import MAX_LIMIT
    from open_ams.directory import service

    if not resources.allows(request.auth.access, "directory"):
        raise HttpError(403, "This client has no access to this resource.")
    if not 1 <= query.limit <= MAX_LIMIT or query.offset < 0:
        raise HttpError(422, f"limit must be 1 to {MAX_LIMIT} and offset 0 or more.")
    if not service.is_on():
        raise HttpError(404, "The member directory is off.")
    shown = service.columns(public=False)
    asked = {key: str(value) for key, value in request.GET.items()} | {"q": query.q, "type": query.type}
    people = service.search(asked, public=False, shown=shown)
    found = service.rows(people, shown, slice(query.offset, query.offset + query.limit))
    return {
        "count": people.count(),
        "fields": [{"key": c.path, "label": str(c.label)} for c in shown],
        "results": [{c.path: row["values"].get(c.path) for c in shown} for row in found],
    }
