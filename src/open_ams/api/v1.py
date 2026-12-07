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
from collections.abc import Callable, Iterable
from typing import Any
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models
from django.http import HttpRequest, HttpResponse
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from ninja import Field, NinjaAPI, Query, Schema
from ninja import Status as NinjaStatus
from ninja.errors import HttpError
from ninja.security import HttpBearer

from open_ams.accounts import invitations
from open_ams.api import resources, service
from open_ams.api.models import ApiClient
from open_ams.core.codes import valid_codes
from open_ams.groups import edit as edit_groups
from open_ams.groups.models import Group, GroupMembership, GroupType, Position
from open_ams.memberships import applications
from open_ams.memberships import edit as membership_edit
from open_ams.memberships.models import Membership, MembershipTerm, MembershipType, Status
from open_ams.people import edit
from open_ams.people.models import Address, EmailAddress, Organization, Person, PersonMerge, Phone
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
    description=str(
        _(
            "Read people, organizations, memberships and groups; add and change people, organizations and their "
            "contact points, memberships and terms, groups and their members. Fields the client may not see are left "
            "out of each record."
        )
    ),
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
    uuid: UUID | None = None
    email: str | None = None
    type: str | None = None
    is_preferred: bool | None = None


class PhoneOut(Schema):
    uuid: UUID | None = None
    number: str | None = None
    extension: str | None = None
    type: str | None = None
    is_preferred: bool | None = None
    no_calls: bool | None = None
    no_texts: bool | None = None


class AddressOut(Schema):
    uuid: UUID | None = None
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
_CONTACT = {"uuid": "uuid", "type": "type_code", "is_preferred": "is_preferred"}
CONTACT_FIELDS = {
    "email_addresses": {"email": "email"} | _CONTACT,
    "phones": {f: f for f in ("number", "extension", "no_calls", "no_texts")} | _CONTACT,
    "addresses": {f: f for f in ("line1", "line2", "line3", "locality", "region", "postal_code", "country")}
    | {"no_mail": "no_mail", **_CONTACT},
}


def _with_contacts(subject: Subject, rows: list[dict], owner: str) -> list[dict]:
    """Add each row's contact points by kind (``owner`` is "person" or "organization"), as the subject may see them."""
    ids = [row["_pk"] for row in rows]
    for source, fields in CONTACT_FIELDS.items():
        if not any(can_see(subject, source, path) for path in fields.values()):
            continue
        found = scoped(subject, source).filter(**{f"{owner}_id__in": ids}).order_by("-is_preferred", "pk")
        owners = dict(found.values_list("pk", f"{owner}_id"))
        grouped: dict[int, list[dict]] = defaultdict(list)
        for item in _read(subject, source, found, fields):
            grouped[owners[item["_pk"]]].append(item)
        for row in rows:
            row[source] = _strip(grouped.get(row["_pk"], []))
    return _strip(rows)


def _people(subject: Subject, queryset: models.QuerySet, window: slice | None = None) -> list[dict]:
    return _with_contacts(subject, _read(subject, "people", queryset, PERSON_FIELDS, window), "person")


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


# --- organizations ---


class OrganizationOut(Schema):
    uuid: UUID | None = None
    name: str | None = None
    kind: str | None = None
    parent: UUID | None = None
    website: str | None = None
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None
    email_addresses: list[EmailOut] | None = None
    phones: list[PhoneOut] | None = None
    addresses: list[AddressOut] | None = None


class OrganizationPage(Schema):
    count: int
    results: list[OrganizationOut]


ORGANIZATION_FIELDS = {
    **{f: f for f in ("uuid", "name", "kind", "website")},
    "parent": "parent.uuid",
    "created_at": "created_at",
    "updated_at": "updated_at",
}


def _organizations(subject: Subject, queryset: models.QuerySet, window: slice | None = None) -> list[dict]:
    rows = _read(subject, "organizations", queryset, ORGANIZATION_FIELDS, window)
    return _with_contacts(subject, rows, "organization")


@api.get(
    "/organizations/",
    response=OrganizationPage,
    exclude_unset=True,
    summary="List organizations",
    tags=["organizations"],
)
def list_organizations(request: HttpRequest, paging: Query[Paging]) -> dict:
    """Organizations, oldest record first. ``updated_since`` finds those whose own record changed since then."""
    window = paging.window()
    subject = _subject(request, "people")
    queryset = scoped(subject, "organizations")
    if paging.updated_since is not None:
        queryset = queryset.filter(updated_at__gte=paging.updated_since)
    return {"count": queryset.count(), "results": _organizations(subject, queryset, window)}


@api.get(
    "/organizations/{uuid:organization}/",
    response={200: OrganizationOut},
    exclude_unset=True,
    summary="One organization",
    tags=["organizations"],
)
def get_organization(request: HttpRequest, organization: UUID) -> dict:
    subject = _subject(request, "people")
    rows = _organizations(subject, scoped(subject, "organizations").filter(uuid=organization))
    if not rows:
        raise HttpError(404, "Not found.")
    return rows[0]


# --- writing people, organizations and contact points (#181, D-0172) ---
#
# Writes need the "people" resource at the write level. They go through ``open_ams.people.edit`` as the client: its
# permissions, record scopes and the field policy (D-0106). PATCH changes only the fields sent; a field the client may
# not change is refused with 403 and its name. Custom fields and relationships are not written through the API yet.


class Refused(Schema):
    detail: str
    fields: list[str] | None = None


class Invalid(Schema):
    detail: dict[str, list[str]]


WRITE_ERRORS = {403: Refused, 404: Refused, 422: Invalid}


class PersonIn(Schema):
    member_number: str | None = None
    prefix: str | None = None
    given_name: str | None = None
    middle_name: str | None = None
    family_name: str | None = None
    suffix: str | None = None
    preferred_name: str | None = None
    birth_date: datetime.date | None = None


class OrganizationIn(Schema):
    name: str | None = None
    kind: str | None = None
    parent: UUID | None = Field(None, description="The UUID of the organization this one is part of.")
    website: str | None = Field(None, description="The organization's website address, starting with https://.")


class EmailIn(Schema):
    email: str | None = None
    type: str | None = Field(
        None, description="A contact type code for email addresses. A wrong code is answered with the valid ones."
    )
    is_preferred: bool | None = None


class PhoneIn(Schema):
    number: str | None = None
    extension: str | None = None
    type: str | None = Field(
        None, description="A contact type code for phones. A wrong code is answered with the valid ones."
    )
    is_preferred: bool | None = None
    no_calls: bool | None = None
    no_texts: bool | None = None


class AddressIn(Schema):
    line1: str | None = None
    line2: str | None = None
    line3: str | None = None
    locality: str | None = None
    region: str | None = None
    postal_code: str | None = None
    country: str | None = None
    type: str | None = Field(
        None, description="A contact type code for addresses. A wrong code is answered with the valid ones."
    )
    is_preferred: bool | None = None
    no_mail: bool | None = None


CONTACT_MODELS = {"email_addresses": EmailAddress, "phones": Phone, "addresses": Address}
CONTACT_INPUTS = {"email_addresses": EmailIn, "phones": PhoneIn, "addresses": AddressIn}
CONTACT_OUTPUTS = {"email_addresses": EmailOut, "phones": PhoneOut, "addresses": AddressOut}


def _writer(request: HttpRequest, resource: str = "people") -> Subject:
    client: ApiClient = request.auth
    if not resources.allows(client.access, resource, resources.WRITE):
        raise HttpError(403, "This client may not write to this resource.")
    return service.subject(client)


def _write(change: Callable[[], Any]) -> Any:
    """Run a change through the edit service; its refusals become 403 or 422 answers."""
    try:
        return change()
    except membership_edit.NotEligible as error:
        reasons = [str(reason) for reason in error.reasons]
        raise _Answer(
            422, {"detail": {"eligibility": reasons, "note": ["Send a note saying why, to add it anyway."]}}
        ) from None
    except edit.FieldNotEditable as error:
        raise _Answer(
            403, {"detail": "These fields may not be changed by this client.", "fields": error.fields}
        ) from None
    except PermissionDenied:
        raise _Answer(403, {"detail": "This client may not make this change."}) from None
    except ValidationError as error:
        detail = error.message_dict if hasattr(error, "error_dict") else {"__all__": error.messages}
        raise _Answer(422, {"detail": detail}) from None


class _Answer(Exception):
    def __init__(self, status: int, body: dict) -> None:
        self.status, self.body = status, body


@api.exception_handler(_Answer)
def answer(request: HttpRequest, exc: _Answer) -> HttpResponse:
    return api.create_response(request, exc.body, status=exc.status)


def _find(subject: Subject, source: str, model: type[models.Model], uuid: UUID) -> Any:
    found = scoped(subject, source, model.objects.all()).filter(uuid=uuid).first()
    if found is None:
        raise HttpError(404, "Not found.")
    return found


def _organization_values(subject: Subject, payload: OrganizationIn) -> dict:
    values = payload.dict(exclude_unset=True)
    if values.get("parent") is not None:
        parent = scoped(subject, "organizations", Organization.objects.all()).filter(uuid=values["parent"]).first()
        if parent is None:
            raise _Answer(422, {"detail": {"parent": ["There is no organization with this UUID."]}})
        values["parent"] = parent
    return values


@api.post(
    "/people/", response={201: PersonOut, **WRITE_ERRORS}, exclude_unset=True, summary="Add a person", tags=["people"]
)
def create_person(request: HttpRequest, payload: PersonIn) -> tuple[int, dict]:
    """Add a person. A likely duplicate of someone already there is flagged for staff, never refused (D-0030)."""
    subject = _writer(request)
    person = _write(lambda: edit.create_person(by=subject, values=payload.dict(exclude_unset=True)))
    return NinjaStatus(201, _people(subject, Person.objects.filter(pk=person.pk))[0])


@api.patch(
    "/people/{uuid:person}/",
    response={200: PersonOut, **WRITE_ERRORS},
    exclude_unset=True,
    summary="Change a person",
    tags=["people"],
)
def update_person(request: HttpRequest, person: UUID, payload: PersonIn) -> dict:
    subject = _writer(request)
    record = _find(subject, "people", Person, person)
    _write(lambda: edit.update_person(record, by=subject, values=payload.dict(exclude_unset=True)))
    return _people(subject, Person.objects.filter(pk=record.pk))[0]


@api.post(
    "/organizations/",
    response={201: OrganizationOut, **WRITE_ERRORS},
    exclude_unset=True,
    summary="Add an organization",
    tags=["organizations"],
)
def create_organization(request: HttpRequest, payload: OrganizationIn) -> tuple[int, dict]:
    subject = _writer(request)
    values = _organization_values(subject, payload)
    organization = _write(lambda: edit.create_organization(by=subject, values=values))
    return NinjaStatus(201, _organizations(subject, Organization.objects.filter(pk=organization.pk))[0])


@api.patch(
    "/organizations/{uuid:organization}/",
    response={200: OrganizationOut, **WRITE_ERRORS},
    exclude_unset=True,
    summary="Change an organization",
    tags=["organizations"],
)
def update_organization(request: HttpRequest, organization: UUID, payload: OrganizationIn) -> dict:
    subject = _writer(request)
    record = _find(subject, "organizations", Organization, organization)
    values = _organization_values(subject, payload)
    _write(lambda: edit.update_organization(record, by=subject, values=values))
    return _organizations(subject, Organization.objects.filter(pk=record.pk))[0]


def _contact_out(subject: Subject, kind: str, row: Any) -> dict:
    found = scoped(subject, kind, CONTACT_MODELS[kind].objects.filter(pk=row.pk))
    rows = _strip(_read(subject, kind, found, CONTACT_FIELDS[kind]))
    return rows[0] if rows else {}


def _contact_routes(owners: str, owner_model: type[models.Model], tag: str) -> None:
    """POST, PATCH and DELETE of each kind of contact point under ``/<owners>/{uuid}/<kind>/``."""
    for kind, schema in CONTACT_INPUTS.items():
        _contact_kind_routes(owners, owner_model, tag, kind, schema)


def _contact_kind_routes(owners: str, owner_model: type[models.Model], tag: str, kind: str, schema: type) -> None:
    model = CONTACT_MODELS[kind]
    label = str(model._meta.verbose_name)
    name = f"{owners}_{kind}"

    @api.post(
        f"/{owners}/{{uuid:owner}}/{kind}/",
        response={201: CONTACT_OUTPUTS[kind], **WRITE_ERRORS},
        exclude_unset=True,
        summary=f"Add an {label}" if label[0] in "aeiou" else f"Add a {label}",
        tags=[tag],
        url_name=f"add_{name}",
        operation_id=f"add_{name}",
    )
    def add(request: HttpRequest, owner: UUID, payload: schema) -> tuple[int, dict]:  # type: ignore[valid-type]
        subject = _writer(request)
        record = _find(subject, owners, owner_model, owner)
        row = _write(lambda: edit.add_contact(record, model, by=subject, values=payload.dict(exclude_unset=True)))
        return NinjaStatus(201, _contact_out(subject, kind, row))

    def _row(subject: Subject, owner: UUID, uuid: UUID) -> Any:
        record = _find(subject, owners, owner_model, owner)
        found = scoped(subject, kind, model.objects.filter(**{owner_model._meta.model_name: record}, uuid=uuid)).first()
        if found is None:
            raise HttpError(404, "Not found.")
        return found

    @api.patch(
        f"/{owners}/{{uuid:owner}}/{kind}/{{uuid:row}}/",
        response={200: CONTACT_OUTPUTS[kind], **WRITE_ERRORS},
        exclude_unset=True,
        summary=f"Change {label}",
        tags=[tag],
        url_name=f"change_{name}",
        operation_id=f"change_{name}",
    )
    def change(request: HttpRequest, owner: UUID, row: UUID, payload: schema) -> dict:  # type: ignore[valid-type]
        subject = _writer(request)
        found = _row(subject, owner, row)
        _write(lambda: edit.update_contact(found, by=subject, values=payload.dict(exclude_unset=True)))
        return _contact_out(subject, kind, found)

    @api.delete(
        f"/{owners}/{{uuid:owner}}/{kind}/{{uuid:row}}/",
        response={204: None, **WRITE_ERRORS},
        summary=f"Remove {label}",
        tags=[tag],
        url_name=f"remove_{name}",
        operation_id=f"remove_{name}",
    )
    def remove(request: HttpRequest, owner: UUID, row: UUID) -> tuple[int, None]:
        subject = _writer(request)
        found = _row(subject, owner, row)
        _write(lambda: edit.remove_contact(found, by=subject))
        return NinjaStatus(204, None)


_contact_routes("people", Person, "people")
_contact_routes("organizations", Organization, "organizations")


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


class MembershipIn(Schema):
    person: UUID | None = Field(None, description="The UUID of the person who holds it; or give organization.")
    organization: UUID | None = Field(None, description="The UUID of the organization that holds it.")
    type: str = Field(description="A membership type code. A wrong code is answered with the valid ones.")
    association: UUID | None = Field(None, description="The association's UUID; empty for this association.")
    status: str = Field("active", description="The starting status: applied, provisional or active.")
    joined_on: datetime.date
    term_end: datetime.date | None = Field(
        None, description="The end of the first term; empty for the end the type's term rule gives."
    )
    first_term: bool = Field(True, description="Add the first term (not for an applied membership).")
    note: str = Field("", description="Why it is entered by hand; needed when an eligibility check fails.")


class TermIn(Schema):
    granted: str = Field("renewal", description="How it was granted: join, renewal, reinstatement or staff.")
    start_date: datetime.date | None = Field(None, description="Empty: the day after the latest term ends.")
    end_date: datetime.date | None = Field(None, description="Empty: the end the type's term rule gives.")
    note: str = Field("", description="Why it is entered by hand; needed when an eligibility check fails.")


class TermOut(Schema):
    start_date: datetime.date | None = None
    end_date: datetime.date | None = None
    granted: str | None = None
    note: str | None = None
    created_at: datetime.datetime | None = None


TERM_FIELDS = {f: f for f in ("start_date", "end_date", "granted", "note", "created_at")}


def _membership_out(subject: Subject, membership: Membership) -> dict:
    found = scoped(subject, "memberships").filter(pk=membership.pk)
    return _strip(_read(subject, "memberships", found, MEMBERSHIP_FIELDS))[0]


def _invalid(field: str, message: str) -> _Answer:
    return _Answer(422, {"detail": {field: [message]}})


def _unknown_code(field: str, message: Any, model: type[models.Model]) -> _Answer:
    """A code that names no row: the answer lists the codes in use (code lists are staff's to change, #213)."""
    return _invalid(field, f"{message} {valid_codes(model.objects.all())}")


# Writes need the "memberships" resource at the write level and go through ``open_ams.memberships.edit`` (#182,
# D-0200). A failed eligibility check answers 422 with the reasons under ``eligibility``; sent again with a note, the
# membership or term is added and the note kept on the term. Status moves are not written through the API (D-0036).


@api.post(
    "/memberships/",
    response={201: MembershipOut, **WRITE_ERRORS},
    exclude_unset=True,
    summary="Add a membership",
    tags=["memberships"],
)
def create_membership(request: HttpRequest, payload: MembershipIn) -> NinjaStatus:
    """Add a membership in a starting status, with its first term from the join date unless it is applied for."""
    subject = _writer(request, "memberships")
    if (payload.person is None) == (payload.organization is None):
        raise _invalid("person", "Give the person or the organization that holds the membership.")
    if payload.person is not None:
        holder = _find(subject, "people", Person, payload.person)
    else:
        holder = _find(subject, "organizations", Organization, payload.organization)
    membership_type = MembershipType.objects.filter(code=payload.type).first()
    if membership_type is None:
        raise _unknown_code("type", _("There is no membership type with this code."), MembershipType)
    association = None
    if payload.association is not None:
        association = (
            scoped(subject, "organizations", Organization.objects.filter(kind=Organization.Kind.ASSOCIATION))
            .filter(uuid=payload.association)
            .first()
        )
        if association is None:
            raise _invalid("association", "There is no association with this UUID.")
    membership = _write(
        lambda: membership_edit.create_membership(
            holder,
            membership_type,
            by=subject,
            joined_on=payload.joined_on,
            status=payload.status,
            association=association,
            first_term=payload.first_term,
            term_end=payload.term_end,
            note=payload.note,
        )
    )
    return NinjaStatus(201, _membership_out(subject, membership))


class InvitationOut(Schema):
    sent_to: str
    expires_at: datetime.datetime


class ApplicationIn(Schema):
    person: UUID = Field(description="The UUID of the person the application is for.")
    type: str = Field(description="A membership type code. A wrong code is answered with the valid ones.")
    answers: dict[str, Any] = Field(default_factory=dict, description="Answers to the type's questions, by key.")
    custom: dict[str, Any] = Field(default_factory=dict, description="Answers to the custom fields, by key.")
    submit: bool = Field(
        False, description="Submit it for the person now; otherwise start it and invite the person to finish it."
    )


class ApplicationOut(Schema):
    state: str = Field(description="started (the person was told) or submitted (the application exists).")
    membership: UUID | None = Field(None, description="The membership, in applied, once submitted.")


@api.post(
    "/people/{uuid:person}/invitation/",
    response={201: InvitationOut, **WRITE_ERRORS},
    summary="Invite a person to the portal",
    tags=["people"],
)
def invite_person(request: HttpRequest, person: UUID) -> NinjaStatus:
    """Send the person an emailed invitation to set a password or use a code (a new one replaces the old).
    Needs write access to people and the invitation permission; refused when the person already has a login."""
    subject = _writer(request)
    record = _find(subject, "people", Person, person)
    invitation = _write(lambda: invitations.invite(record, by=subject, base_url=invitations.base_url_for()))
    return NinjaStatus(201, {"sent_to": invitations.address_of(record), "expires_at": invitation.expires_at})


@api.post(
    "/applications/",
    response={201: ApplicationOut, **WRITE_ERRORS},
    summary="Start or submit an application for a person",
    tags=["memberships"],
)
def create_application(request: HttpRequest, payload: ApplicationIn) -> NinjaStatus:
    """Start an application (the person is invited, or told, to finish it) or, with ``submit``, submit it on the
    person's behalf. The same checks and checklist steps apply as for an application the person sends."""
    subject = _writer(request, "memberships")
    person = _find(subject, "people", Person, payload.person)
    membership_type = MembershipType.objects.filter(code=payload.type).first()
    if membership_type is None:
        raise _unknown_code("type", _("There is no membership type with this code."), MembershipType)
    if payload.submit:
        application = _write(
            lambda: applications.submit_for(
                person, membership_type, by=subject, answers=payload.answers, custom=payload.custom
            )
        )
        return NinjaStatus(201, {"state": "submitted", "membership": application.membership.uuid})
    _write(
        lambda: applications.start(
            person,
            membership_type,
            by=subject,
            base_url=invitations.base_url_for(),
            answers=payload.answers,
            custom=payload.custom,
        )
    )
    return NinjaStatus(201, {"state": "started", "membership": None})


@api.get(
    "/memberships/{uuid:membership}/terms/",
    response={200: list[TermOut]},
    exclude_unset=True,
    summary="A membership's terms",
    tags=["memberships"],
)
def list_terms(request: HttpRequest, membership: UUID) -> list[dict]:
    """The membership's terms, earliest first."""
    subject = _subject(request, "memberships")
    record = _find(subject, "memberships", Membership, membership)
    terms = scoped(subject, "membership_terms", MembershipTerm.objects.filter(membership=record))
    rows = sorted(_read(subject, "membership_terms", terms, TERM_FIELDS), key=lambda r: r.get("start_date") or r["_pk"])
    return _strip(rows)


@api.post(
    "/memberships/{uuid:membership}/terms/",
    response={201: TermOut, **WRITE_ERRORS},
    exclude_unset=True,
    summary="Add a term",
    tags=["memberships"],
)
def add_term(request: HttpRequest, membership: UUID, payload: TermIn) -> NinjaStatus:
    """Add a term (a renewal by default): the next one unless ``start_date`` is given. Dues come with billing."""
    subject = _writer(request, "memberships")
    record = _find(subject, "memberships", Membership, membership)
    term = _write(
        lambda: membership_edit.add_term(
            record,
            by=subject,
            granted=payload.granted,
            start=payload.start_date,
            end=payload.end_date,
            note=payload.note,
        )
    )
    found = scoped(subject, "membership_terms", MembershipTerm.objects.filter(pk=term.pk))
    return NinjaStatus(201, _strip(_read(subject, "membership_terms", found, TERM_FIELDS))[0])


# --- groups (#186, D-0204) ---


class GroupOut(Schema):
    uuid: UUID | None = None
    name: str | None = None
    type: str | None = None
    type_code: str | None = None
    parent: UUID | None = None
    description: str | None = None
    start_date: datetime.date | None = None
    end_date: datetime.date | None = None
    visibility: str | None = None
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None


class GroupPage(Schema):
    count: int
    results: list[GroupOut]


GROUP_FIELDS = {
    **{f: f for f in ("uuid", "name", "type", "type_code", "description", "start_date", "end_date", "visibility")},
    "parent": "parent.uuid",
    "created_at": "created_at",
    "updated_at": "updated_at",
}


class GroupFilter(Paging):
    type: str | None = Field(None, description="A group type code.")
    active: bool | None = Field(None, description="True: not ended yet. False: ended.")


class GroupIn(Schema):
    name: str | None = None
    type: str | None = Field(None, description="A group type code. A wrong code is answered with the valid ones.")
    parent: UUID | None = Field(None, description="The UUID of the group this one is part of.")
    description: str | None = None
    start_date: datetime.date | None = None
    end_date: datetime.date | None = Field(None, description="When the group was dissolved; empty while active.")
    visibility: str | None = Field(None, description="staff, members or public.")


class GroupTermOut(Schema):
    id: int
    person: UUID | None = None
    position: str | None = None
    position_code: str | None = None
    start_date: datetime.date | None = None
    end_date: datetime.date | None = None


class GroupTermIn(Schema):
    person: UUID | None = Field(None, description="The UUID of the person (needed to add a term).")
    position: str | None = Field(None, description="A position code. A wrong code is answered with the valid ones.")
    start_date: datetime.date | None = Field(None, description="Empty when adding: today.")
    end_date: datetime.date | None = Field(
        None, description="The last day. Sent as null in a change, the term is open-ended again."
    )


TERM_OUT_FIELDS = {
    "person": "person.uuid",
    "position": "position",
    "position_code": "position_code",
    "start_date": "start_date",
    "end_date": "end_date",
}


def _group_values(subject: Subject, payload: GroupIn) -> dict:
    values = payload.dict(exclude_unset=True)
    if "type" in values:
        found = GroupType.objects.filter(code=values["type"]).first()
        if found is None:
            raise _unknown_code("type", _("There is no group type with this code."), GroupType)
        values["type"] = found
    if values.get("parent") is not None:
        parent = scoped(subject, "groups", Group.objects.all()).filter(uuid=values["parent"]).first()
        if parent is None:
            raise _invalid("parent", "There is no group with this UUID.")
        values["parent"] = parent
    return values


def _group_out(subject: Subject, group: Group) -> dict:
    return _strip(_read(subject, "groups", scoped(subject, "groups", Group.objects.filter(pk=group.pk)), GROUP_FIELDS))[
        0
    ]


def _term_rows(subject: Subject, terms: models.QuerySet) -> list[dict]:
    rows = _read(subject, "group_memberships", scoped(subject, "group_memberships", terms), TERM_OUT_FIELDS)
    return [{"id": row["_pk"], **{k: v for k, v in row.items() if k != "_pk"}} for row in rows]


@api.get("/groups/", response=GroupPage, exclude_unset=True, summary="List groups", tags=["groups"])
def list_groups(request: HttpRequest, query: Query[GroupFilter]) -> dict:
    """Groups, oldest record first; filter by type code, by whether they are still active or by time of change."""
    window = query.window()
    subject = _subject(request, "groups")
    queryset = scoped(subject, "groups")
    if query.type is not None:
        queryset = queryset.filter(type__code=query.type)
    if query.active is not None:
        ended = models.Q(end_date__lt=edit_groups.today())
        queryset = queryset.exclude(ended) if query.active else queryset.filter(ended)
    if query.updated_since is not None:
        queryset = queryset.filter(updated_at__gte=query.updated_since)
    return {"count": queryset.count(), "results": _strip(_read(subject, "groups", queryset, GROUP_FIELDS, window))}


@api.get("/groups/{uuid:group}/", response={200: GroupOut}, exclude_unset=True, summary="One group", tags=["groups"])
def get_group(request: HttpRequest, group: UUID) -> dict:
    subject = _subject(request, "groups")
    found = _find(subject, "groups", Group, group)
    return _group_out(subject, found)


@api.post(
    "/groups/", response={201: GroupOut, **WRITE_ERRORS}, exclude_unset=True, summary="Add a group", tags=["groups"]
)
def create_group(request: HttpRequest, payload: GroupIn) -> NinjaStatus:
    subject = _writer(request, "groups")
    values = _group_values(subject, payload)
    if values.get("type") is None:
        raise _unknown_code("type", _("Give the group's type code."), GroupType)
    group = _write(lambda: edit_groups.create_group(by=subject, values=values))
    return NinjaStatus(201, _group_out(subject, group))


@api.patch(
    "/groups/{uuid:group}/",
    response={200: GroupOut, **WRITE_ERRORS},
    exclude_unset=True,
    summary="Change a group",
    tags=["groups"],
)
def update_group(request: HttpRequest, group: UUID, payload: GroupIn) -> dict:
    subject = _writer(request, "groups")
    record = _find(subject, "groups", Group, group)
    values = _group_values(subject, payload)
    _write(lambda: edit_groups.change_group(record, by=subject, values=values))
    return _group_out(subject, record)


class TermsFilter(Schema):
    on: datetime.date | None = Field(None, description="The roster on this date; empty: today.")
    all: bool = Field(False, description="Every term, past and future, instead of one date's roster.")


@api.get(
    "/groups/{uuid:group}/members/",
    response={200: list[GroupTermOut]},
    exclude_unset=True,
    summary="A group's roster",
    tags=["groups"],
)
def list_group_members(request: HttpRequest, group: UUID, query: Query[TermsFilter]) -> list[dict]:
    """The terms in force on a date (today unless ``on`` is given), or all of the group's terms with ``all``."""
    subject = _subject(request, "groups")
    record = _find(subject, "groups", Group, group)
    terms = GroupMembership.objects.filter(group=record)
    if not query.all:
        terms = terms.current(query.on or edit_groups.today())
    return _term_rows(subject, terms)


def _find_person(subject: Subject, person: UUID | None) -> Person:
    if person is None:
        raise _invalid("person", "Give the UUID of the person.")
    return _find(subject, "people", Person, person)


def _find_position(code: str | None) -> Position:
    found = Position.objects.filter(code=code).first() if code else None
    if found is None:
        raise _unknown_code("position", _("There is no position with this code."), Position)
    return found


@api.post(
    "/groups/{uuid:group}/members/",
    response={201: GroupTermOut, **WRITE_ERRORS},
    exclude_unset=True,
    summary="Add a person to a group",
    tags=["groups"],
)
def add_group_member(request: HttpRequest, group: UUID, payload: GroupTermIn) -> NinjaStatus:
    """A new term: the person in a position from ``start_date`` (today when empty). Another position for someone
    already in the group is the same call."""
    subject = _writer(request, "groups")
    record = _find(subject, "groups", Group, group)
    person, position = _find_person(subject, payload.person), _find_position(payload.position)
    term = _write(
        lambda: edit_groups.add_member(
            record, person, position, by=subject, start_date=payload.start_date, end_date=payload.end_date
        )
    )
    return NinjaStatus(201, _term_rows(subject, GroupMembership.objects.filter(pk=term.pk))[0])


@api.patch(
    "/groups/{uuid:group}/members/{int:term}/",
    response={200: GroupTermOut, **WRITE_ERRORS},
    exclude_unset=True,
    summary="Change or end a term",
    tags=["groups"],
)
def change_group_term(request: HttpRequest, group: UUID, term: int, payload: GroupTermIn) -> dict:
    """Correct a term's position or dates; ``end_date`` ends it (the person leaves that position), and null reopens
    it. Terms are never deleted: past terms stay (D-0028)."""
    subject = _writer(request, "groups")
    record = _find(subject, "groups", Group, group)
    found = scoped(subject, "group_memberships", GroupMembership.objects.filter(group=record, pk=term)).first()
    if found is None:
        raise HttpError(404, "Not found.")
    sent = payload.dict(exclude_unset=True)
    position = _find_position(payload.position) if "position" in sent else None
    _write(
        lambda: edit_groups.change_term(
            found,
            by=subject,
            position=position,
            start_date=sent.get("start_date"),
            end_date=sent.get("end_date"),
            clear_end="end_date" in sent and sent["end_date"] is None,
        )
    )
    return _term_rows(subject, GroupMembership.objects.filter(pk=found.pk))[0]


# --- published reports (D-0081, D-0173) ---

from open_ams.api.reports import router as reports_router  # noqa: E402 (after the API object it is added to)

api.add_router("/reports/", reports_router)

# --- the member directory (D-0193) ---

from open_ams.api.directory import router as directory_router  # noqa: E402 (after the API object it is added to)

api.add_router("/directory/", directory_router)
