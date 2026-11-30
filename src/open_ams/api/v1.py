# SPDX-License-Identifier: AGPL-3.0-or-later
"""Version 1 of the REST API at ``/api/v1/`` (D-0018, D-0107, D-0172), on Django Ninja.

Every call carries ``Authorization: Bearer <token>``. A token acts as its API client, never as a staff user: the
client's access per resource gives permissions, and what it reads goes through the permission service, so a field
it may not see is left out of the answer (not sent as null) and only the rows of its record scopes are found.
Records leave by UUID. The OpenAPI document is at ``/api/v1/openapi.json``; there is no docs page (it would load
scripts the Content Security Policy blocks).
"""

import datetime
from collections import defaultdict
from collections.abc import Iterable
from uuid import UUID

from django.db import models
from django.http import HttpRequest, HttpResponse
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from ninja import NinjaAPI, Query, Schema
from ninja.errors import HttpError
from ninja.security import HttpBearer

from open_ams.api import resources, service
from open_ams.api.models import ApiClient
from open_ams.memberships.models import Status
from open_ams.people.models import PersonMerge
from open_ams.permissions import Subject, can_see, scoped
from open_ams.reporting import catalogue

MAX_LIMIT = 200


class RateLimited(Exception):
    pass


class TokenAuth(HttpBearer):
    def authenticate(self, request: HttpRequest, token: str) -> ApiClient | None:
        client = service.authenticate(token)
        if client is None:
            return None
        request.api_client = client  # for the call log (middleware.py)
        if service.over_limit(client):
            raise RateLimited
        return client


api = NinjaAPI(
    title="open-ams",
    version="1",
    description=str(_("Read people and memberships. Fields the client may not see are left out of each record.")),
    auth=TokenAuth(),
    urls_namespace="api-v1",
    docs_url=None,
)


@api.exception_handler(RateLimited)
def rate_limited(request: HttpRequest, exc: RateLimited) -> HttpResponse:
    response = api.create_response(request, {"detail": "Too many calls; try again in a minute."}, status=429)
    response["Retry-After"] = "60"
    return response


# --- reading through the permission service ---


def _subject(request: HttpRequest, resource: str) -> Subject:
    client: ApiClient = request.auth
    if not resources.allows(client.access, resource):
        raise HttpError(403, "This client has no access to this resource.")
    return service.subject(client)


def _read(
    subject: Subject, source: str, queryset: models.QuerySet, fields: dict[str, str], window: slice | None = None
) -> list[dict]:
    """Rows as dicts with the fields the subject may see; ``fields`` maps output names to catalogue paths. Each row
    also carries its primary key as ``_pk``. ``window`` pages the rows (in primary key order)."""
    shown = {name: path for name, path in fields.items() if can_see(subject, source, path)}
    names = {f"_f{i}": catalogue.resolve(source, path).expression() for i, path in enumerate(shown.values())}
    rows = queryset.annotate(**names).values("pk", *names).order_by("pk")
    if window is not None:
        rows = rows[window]
    return [{"_pk": row["pk"], **{name: row[f"_f{i}"] for i, name in enumerate(shown)}} for row in rows]


def _strip(rows: Iterable[dict]) -> list[dict]:
    return [{k: v for k, v in row.items() if k != "_pk"} for row in rows]


class Paging(Schema):
    limit: int = 50
    offset: int = 0
    updated_since: datetime.datetime | None = None

    def window(self) -> slice:
        if not 1 <= self.limit <= MAX_LIMIT or self.offset < 0:
            raise HttpError(422, f"limit must be 1 to {MAX_LIMIT} and offset 0 or more.")
        return slice(self.offset, self.offset + self.limit)


# --- people ---


class EmailOut(Schema):
    email: str | None = None
    type: str | None = None
    is_preferred: bool | None = None


class PhoneOut(Schema):
    number: str | None = None
    extension: str | None = None
    type: str | None = None
    is_preferred: bool | None = None
    no_calls: bool | None = None
    no_texts: bool | None = None


class AddressOut(Schema):
    line1: str | None = None
    line2: str | None = None
    line3: str | None = None
    locality: str | None = None
    region: str | None = None
    postal_code: str | None = None
    country: str | None = None
    type: str | None = None
    is_preferred: bool | None = None
    no_mail: bool | None = None


class PersonOut(Schema):
    uuid: UUID | None = None
    member_number: str | None = None
    name: str | None = None
    prefix: str | None = None
    given_name: str | None = None
    middle_name: str | None = None
    family_name: str | None = None
    suffix: str | None = None
    preferred_name: str | None = None
    birth_date: datetime.date | None = None
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None
    email_addresses: list[EmailOut] | None = None
    phones: list[PhoneOut] | None = None
    addresses: list[AddressOut] | None = None


class PeoplePage(Schema):
    count: int
    results: list[PersonOut]


PERSON_FIELDS = {
    name: name
    for name in (
        "uuid", "member_number", "name", "prefix", "given_name", "middle_name", "family_name", "suffix",
        "preferred_name", "birth_date", "created_at", "updated_at",
    )
}  # fmt: skip
_CONTACT = {"type": "type_code", "is_preferred": "is_preferred"}
CONTACT_FIELDS = {
    "email_addresses": {"email": "email", **_CONTACT},
    "phones": {f: f for f in ("number", "extension", "no_calls", "no_texts")} | _CONTACT,
    "addresses": {f: f for f in ("line1", "line2", "line3", "locality", "region", "postal_code", "country")}
    | {"no_mail": "no_mail", **_CONTACT},
}


def _people(subject: Subject, queryset: models.QuerySet, window: slice | None = None) -> list[dict]:
    rows = _read(subject, "people", queryset, PERSON_FIELDS, window)
    ids = [row["_pk"] for row in rows]
    for source, fields in CONTACT_FIELDS.items():
        if not any(can_see(subject, source, path) for path in fields.values()):
            continue
        found = scoped(subject, source).filter(person_id__in=ids).order_by("-is_preferred", "pk")
        owners = dict(found.values_list("pk", "person_id"))
        grouped: dict[int, list[dict]] = defaultdict(list)
        for item in _read(subject, source, found, fields):
            grouped[owners[item["_pk"]]].append(item)
        for row in rows:
            row[source] = _strip(grouped.get(row["_pk"], []))
    return _strip(rows)


@api.get("/people/", response=PeoplePage, exclude_unset=True, summary="List people", tags=["people"])
def list_people(request: HttpRequest, paging: Query[Paging]) -> dict:
    """People, oldest record first. ``updated_since`` finds people whose own record changed since then."""
    window = paging.window()
    subject = _subject(request, "people")
    queryset = scoped(subject, "people")
    if paging.updated_since is not None:
        queryset = queryset.filter(updated_at__gte=paging.updated_since)
    return {"count": queryset.count(), "results": _people(subject, queryset, window)}


@api.get("/people/{uuid:person}/", response={200: PersonOut}, exclude_unset=True, summary="One person", tags=["people"])
def get_person(request: HttpRequest, person: UUID) -> dict | HttpResponse:
    """One person by UUID. A UUID of a person merged into another redirects (301) to the one kept."""
    subject = _subject(request, "people")
    queryset = scoped(subject, "people").filter(uuid=person)
    rows = _people(subject, queryset)
    if rows:
        return rows[0]
    merge = PersonMerge.objects.filter(merged_uuid=person).select_related("survivor").first()
    if merge is not None and scoped(subject, "people").filter(pk=merge.survivor_id).exists():
        response = HttpResponse(status=301)
        response["Location"] = reverse("api-v1:get_person", kwargs={"person": merge.survivor.uuid})
        return response
    raise HttpError(404, "Not found.")


# --- memberships ---


class MembershipOut(Schema):
    uuid: UUID | None = None
    type: str | None = None
    type_code: str | None = None
    status: str | None = None
    joined_on: datetime.date | None = None
    ended_on: datetime.date | None = None
    term_end: datetime.date | None = None
    person: UUID | None = None
    organization: UUID | None = None
    association: UUID | None = None
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None


class MembershipPage(Schema):
    count: int
    results: list[MembershipOut]


MEMBERSHIP_FIELDS = {
    **{f: f for f in ("uuid", "type", "type_code", "status", "joined_on", "ended_on", "term_end")},
    "person": "person.uuid",
    "organization": "organization.uuid",
    "association": "association.uuid",
    "created_at": "created_at",
    "updated_at": "updated_at",
}


class MembershipFilter(Paging):
    person: UUID | None = None
    status: Status | None = None


@api.get("/memberships/", response=MembershipPage, exclude_unset=True, summary="List memberships", tags=["memberships"])
def list_memberships(request: HttpRequest, query: Query[MembershipFilter]) -> dict:
    """Memberships, oldest record first; filter by the person's UUID, the status or the time of the last change."""
    window = query.window()
    subject = _subject(request, "memberships")
    queryset = scoped(subject, "memberships")
    if query.person is not None:
        queryset = queryset.filter(person__uuid=query.person)
    if query.status is not None:
        queryset = queryset.filter(status=query.status)
    if query.updated_since is not None:
        queryset = queryset.filter(updated_at__gte=query.updated_since)
    rows = _read(subject, "memberships", queryset, MEMBERSHIP_FIELDS, window)
    return {"count": queryset.count(), "results": _strip(rows)}


@api.get(
    "/memberships/{uuid:membership}/",
    response={200: MembershipOut},
    exclude_unset=True,
    summary="One membership",
    tags=["memberships"],
)
def get_membership(request: HttpRequest, membership: UUID) -> dict:
    subject = _subject(request, "memberships")
    rows = _read(subject, "memberships", scoped(subject, "memberships").filter(uuid=membership), MEMBERSHIP_FIELDS)
    if not rows:
        raise HttpError(404, "Not found.")
    return _strip(rows)[0]


# --- published reports (D-0081, D-0173) ---

from open_ams.api.reports import router as reports_router  # noqa: E402 (after the API object it is added to)

api.add_router("/reports/", reports_router)

# --- the member directory (D-0193) ---

from open_ams.api.directory import router as directory_router  # noqa: E402 (after the API object it is added to)

api.add_router("/directory/", directory_router)
