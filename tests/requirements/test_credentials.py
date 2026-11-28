# SPDX-License-Identifier: AGPL-3.0-or-later
"""Credentials (#72, D-0042, D-0165): the record and its validity, the "holds a credential type" eligibility check,
outside checks through adapters, the field policy and scope, the catalogue, the importer, merges and the staff
screens. Names and numbers are invented."""

import datetime
import io
from unittest import mock

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.urls import reverse

from open_ams import history, permissions, reporting
from open_ams.imports import service
from open_ams.imports.models import ImportRun
from open_ams.memberships.models import EligibilityRule, MembershipType
from open_ams.memberships.terms import eligibility
from open_ams.people.merge import merge_people
from open_ams.people.models import ContactType, EmailAddress, Organization, Person
from open_ams.permissions import SYNC_SUBJECT, member, staff
from open_ams.reporting.checks import check_field, problems
from open_ams.requirements import credentials
from open_ams.requirements.credentials import CheckResult, CredentialAdapter
from open_ams.requirements.models import Credential, CredentialSource, CredentialStatus, CredentialType
from tests.memberships.test_memberships import login, make_user

pytestmark = pytest.mark.django_db

D = datetime.date
TODAY = D(2026, 6, 10)


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")


@pytest.fixture
def license_type() -> CredentialType:
    return CredentialType.objects.create(code="re_license", label="Real estate license", kind="license")


@pytest.fixture
def board() -> Organization:
    return Organization.objects.create(name="Example Real Estate Commission", kind=Organization.Kind.OTHER)


def hold(person, kind, **fields) -> Credential:
    fields = {"number": "SL1234", "region": "EX", "issued_on": D(2020, 1, 1), "expires_on": D(2027, 1, 1)} | fields
    return Credential.objects.create(person=person, type=kind, **fields)


# --- the record ---


def test_starter_types_cover_each_kind():
    kinds = dict(
        CredentialType.objects.filter(code__in=("license", "designation", "certification")).values_list("code", "kind")
    )
    assert kinds == {"license": "license", "designation": "designation", "certification": "certification"}


@pytest.mark.parametrize(
    ("fields", "valid"),
    [
        ({}, True),
        ({"expires_on": D(2026, 6, 10)}, True),  # the last day still counts
        ({"expires_on": D(2026, 6, 9)}, False),
        ({"issued_on": D(2026, 6, 11)}, False),
        ({"issued_on": None, "expires_on": None}, True),
        ({"status": CredentialStatus.SUSPENDED}, False),
        ({"status": CredentialStatus.PENDING}, False),
    ],
)
def test_a_credential_is_valid_when_active_issued_and_not_expired(ada, license_type, fields, valid):
    credential = hold(ada, license_type, **fields)
    assert credential.is_valid(TODAY) is valid
    assert Credential.objects.valid(TODAY).filter(pk=credential.pk).exists() is valid


def test_expired_is_worked_out_from_the_date_not_stored(ada, license_type):
    credential = hold(ada, license_type, expires_on=D(2026, 6, 9))
    assert credential.status == CredentialStatus.ACTIVE
    assert credential.is_expired(TODAY) and not credential.is_expired(D(2026, 6, 9))


def test_dates_out_of_order_are_refused_by_the_form_check_and_the_database(ada, license_type):
    credential = Credential(person=ada, type=license_type, issued_on=D(2026, 1, 2), expires_on=D(2026, 1, 1))
    with pytest.raises(ValidationError) as error:
        credential.full_clean()
    assert "expires_on" in error.value.message_dict
    with pytest.raises(IntegrityError), transaction.atomic():
        credential.save()


def test_the_issuer_is_an_organization_or_a_name_not_both(ada, license_type, board):
    credential = Credential(person=ada, type=license_type, issuer=board, issuer_name="Someone else")
    with pytest.raises(ValidationError) as error:
        credential.full_clean()
    assert "issuer_name" in error.value.message_dict
    assert hold(ada, license_type, issuer=board).issuer_label == board.name
    assert hold(ada, license_type, issuer_name="Example Institute").issuer_label == "Example Institute"


def test_changes_are_kept_in_the_history(ada, license_type):
    credential = hold(ada, license_type)
    credential.status = CredentialStatus.SUSPENDED
    credential.save()
    assert [e.pgh_label for e in history.events_for(credential)] == ["update", "insert"]  # newest first


# --- the eligibility check ---


@pytest.fixture
def needs_license(license_type) -> MembershipType:
    mtype = MembershipType.objects.create(code="practitioner", label="Practitioner")
    EligibilityRule.objects.create(membership_type=mtype, check_key="holds_credential", code="re_license")
    return mtype


def test_holds_credential_passes_with_a_valid_credential_of_the_type(ada, license_type, needs_license):
    assert eligibility(needs_license, ada, TODAY) == ["Does not hold a valid Real estate license."]
    other = CredentialType.objects.get(code="designation")
    hold(ada, other)
    hold(ada, license_type, expires_on=D(2026, 1, 1))
    assert eligibility(needs_license, ada, TODAY) == ["Does not hold a valid Real estate license."]
    hold(ada, license_type, number="SL9999")
    assert eligibility(needs_license, ada, TODAY) == []


def test_holds_credential_names_an_unknown_code_and_refuses_organizations(needs_license, board):
    needs_license.eligibility_checks.update(code="no_such_type")
    assert eligibility(needs_license, Person.objects.create(family_name="Oakes"), TODAY) == [
        "There is no credential type with the code no_such_type."
    ]
    rule = EligibilityRule(membership_type=needs_license, check_key="holds_credential")
    with pytest.raises(ValidationError):
        rule.full_clean()


# --- outside checks ---


@pytest.fixture
def adapter():
    results = {"SL1234": CheckResult(found=True, status="suspended", expires_on=D(2028, 1, 1), note="Board: suspended")}
    seen = []

    def look_up(credential):
        seen.append(credential.pk)
        return results.get(credential.number, CheckResult(found=False))

    credentials.register_adapter(
        CredentialAdapter("ex_board", "Example board register", look_up, types=("re_license",))
    )
    yield seen
    credentials.unregister("ex_board")


def test_an_adapter_check_updates_the_credential_and_records_the_check(ada, license_type, adapter):
    clerk = staff(make_user("clerk", "membership"))
    credential = hold(ada, license_type)
    result = credentials.check(credential, "ex_board", by=clerk)
    credential.refresh_from_db()
    assert result.found and adapter == [credential.pk]
    assert credential.status == "suspended" and credential.expires_on == D(2028, 1, 1)
    assert credential.issued_on == D(2020, 1, 1)  # not returned, so left alone
    assert credential.source == CredentialSource.SYNC
    assert credential.checked_against == "Example board register" and credential.check_note == "Board: suspended"
    assert credential.checked_at is not None


def test_a_credential_the_issuer_does_not_have_is_left_alone_but_the_check_is_recorded(ada, license_type, adapter):
    credential = hold(ada, license_type, number="SL0000")
    credentials.check(credential, "ex_board", by=SYNC_SUBJECT)
    credential.refresh_from_db()
    assert credential.status == "active" and credential.source == CredentialSource.STAFF
    assert credential.check_note == "Not found with the issuer." and credential.checked_at is not None


def test_an_adapter_only_checks_its_types_and_needs_the_change_permission(ada, adapter):
    designation = hold(ada, CredentialType.objects.get(code="designation"))
    assert credentials.adapters_for(designation) == []
    with pytest.raises(ValidationError):
        credentials.check(designation, "ex_board", by=SYNC_SUBJECT)
    with pytest.raises(ValidationError):
        credentials.check(designation, "nothing", by=SYNC_SUBJECT)
    reader = staff(make_user("reader", "read_only"))
    with pytest.raises(PermissionDenied):
        credentials.check(designation, "ex_board", by=reader)
    assert adapter == []


def test_an_adapter_is_registered_once():
    item = CredentialAdapter("twice", "Twice", lambda c: CheckResult(found=False))
    credentials.register_adapter(item)
    try:
        with pytest.raises(ValueError, match="twice"):
            credentials.register_adapter(item)
    finally:
        credentials.unregister("twice")


# --- permissions and the catalogue ---


def test_the_catalogue_and_permissions_pass_their_checks():
    assert problems(reporting.catalogue) == []
    from open_ams.permissions.checks import problems as permission_problems

    assert permission_problems(permissions.service) == []


SOURCES = ("credential_types", "credentials")


def every_path():
    return [(key, path) for key in SOURCES for path in reporting.catalogue.paths(key, depth=1)]


@pytest.mark.parametrize(("source", "path"), every_path())
def test_every_credentials_field_filters_groups_sums_and_exports(source, path, ada, license_type, board):
    hold(ada, license_type, issuer=board)
    check_field(reporting.catalogue, source, path)


def test_dated_fields_and_the_relations_from_people_and_issuers(ada, license_type, board):
    hold(ada, license_type, issuer=board)
    dated = {f.key for f in reporting.catalogue.source("credentials").fields if f.dated}
    assert dated == {"issued_on", "expires_on"}
    check_field(reporting.catalogue, "people", "credentials.type")
    check_field(reporting.catalogue, "organizations", "credentials_issued.number")


def test_a_member_sees_their_own_credentials_but_not_how_they_were_checked(ada, license_type):
    user = make_user("ada")
    ada.account = user
    ada.save()
    mine = hold(ada, license_type)
    hold(Person.objects.create(family_name="Oakes"), license_type)
    subject = member(user)
    assert list(permissions.scoped(subject, "credentials", Credential.objects.all())) == [mine]
    assert permissions.can_see(subject, "credentials", "expires_on")
    assert not permissions.can_see(subject, "credentials", "checked_against")
    assert not permissions.can_edit(subject, "credentials", "number")


@pytest.mark.parametrize(
    ("role", "add", "delete_"),
    [("executive", True, True), ("membership", True, True), ("education", True, False), ("read_only", False, False)],
)
def test_starter_roles(role, add, delete_):
    subject = staff(make_user(role, role))
    assert permissions.can(subject, "requirements.view_credential")
    assert permissions.can(subject, "requirements.add_credential") is add
    assert permissions.can(subject, "requirements.delete_credential") is delete_


# --- merge ---


def test_a_merge_moves_the_credentials_to_the_survivor(ada, license_type):
    twin = Person.objects.create(given_name="Ada", family_name="Quill")
    moved = hold(twin, license_type)
    merge_people(ada, twin, by=staff(make_user("boss", "executive")))
    moved.refresh_from_db()
    assert moved.person_id == ada.pk


# --- the importer ---


def run_import(clerk, text: str, columns: dict, match_on: str | None = "number") -> ImportRun:
    run = service.upload(io.BytesIO(text.encode()), "licenses.csv", importer="credentials", by=clerk)
    run = service.set_mapping(run, columns=columns, match_on=match_on, by=clerk)
    service.start_test(run, by=clerk, queue=False)
    service.test_run(run.pk)
    run = ImportRun.objects.get(pk=run.pk)
    service.start_import(run, by=clerk, queue=False)
    service.run_import(run.pk)
    return ImportRun.objects.get(pk=run.pk)


COLUMNS = {
    "Member No": "member_number",
    "Type": "type",
    "License #": "number",
    "State": "region",
    "Expires": "expires_on",
    "Status": "status",
}


def test_the_importer_adds_and_updates_credentials_matched_by_number(ada, license_type):
    clerk = staff(make_user("clerk", "membership"))
    hold(ada, license_type, number="SL1", expires_on=D(2026, 1, 1), source=CredentialSource.STAFF)
    text = (
        "Member No,Type,License #,State,Expires,Status\n"
        "1001,re_license,SL1,EX,2028-01-01,Active\n"
        "1001,designation,D-77,,,\n"
        "9999,re_license,SL2,EX,,\n"
        "1001,no_such,SL3,EX,,\n"
        "1001,re_license,SL4,EX,2028-13-01,\n"
    )
    run = run_import(clerk, text, COLUMNS)
    counts = run.counts
    assert (counts["create"], counts["update"], counts["error"]) == (1, 1, 3)
    updated = Credential.objects.get(number="SL1")
    assert updated.expires_on == D(2028, 1, 1) and updated.source == CredentialSource.IMPORT
    assert Credential.objects.get(number="D-77").type.code == "designation"


def test_the_importer_finds_people_by_email_and_needs_a_person_column(ada, license_type):
    EmailAddress.objects.create(
        person=ada, email="ada@example.org", type=ContactType.objects.get(kind="email", code="home")
    )
    clerk = staff(make_user("clerk", "membership"))
    run_import(
        clerk,
        "Email,Type,Number\nADA@example.org,re_license,SL5\n",
        {"Email": "person_email", "Type": "type", "Number": "number"},
    )
    assert Credential.objects.filter(person=ada, number="SL5").exists()
    run = service.upload(io.BytesIO(b"Type,Number\nre_license,SL6\n"), "x.csv", importer="credentials", by=clerk)
    with pytest.raises(ValidationError, match="finds the person"):
        service.set_mapping(run, columns={"Type": "type", "Number": "number"}, match_on=None, by=clerk)


def test_staff_who_may_not_add_credentials_cannot_import_them():
    reader = staff(make_user("reader", "read_only", "membership"))
    accountant = staff(make_user("acct", "accounting"))
    from open_ams.imports import importer

    assert importer("credentials").check_mapping(reader, ["member_number", "type"]) == []
    assert "You may not add or change credentials." in importer("credentials").check_mapping(
        accountant, ["member_number", "type"]
    )


# --- staff screens ---


def test_the_member_page_lists_credentials_and_links_to_add(client, ada, license_type):
    hold(ada, license_type, number="SL1234")
    hold(ada, license_type, number="SL0001", expires_on=D(2020, 2, 1), issued_on=D(2018, 2, 1))
    login(client, "membership")
    with override_settings(ASSOCIATION_TIME_ZONE="UTC"):
        page = client.get(reverse("open_ams_people:member", args=[ada.pk]))
    assert page.status_code == 200
    body = page.content.decode()
    assert "SL1234" in body and "Expired" in body
    assert reverse("open_ams_requirements:credential_add", args=[ada.pk]) in body


def test_staff_add_a_credential_with_a_manual_check(client, ada, license_type, board):
    login(client, "membership")
    url = reverse("open_ams_requirements:credential_add", args=[ada.pk])
    assert client.get(url).status_code == 200
    data = {
        "type": license_type.pk, "number": "SL42", "region": "EX", "issuer": board.pk, "issued_on": "2024-01-01",
        "expires_on": "2026-01-01", "status": "active", "checked_now": "on", "checked_against": "",
    }  # fmt: skip
    page = client.post(url, data)
    assert page.status_code == 200 and not Credential.objects.exists()  # "checked against" is missing
    page = client.post(url, data | {"checked_against": "Commission website"})
    assert page.status_code == 302
    credential = Credential.objects.get()
    assert credential.person == ada and credential.source == CredentialSource.STAFF
    assert credential.checked_at is not None and credential.checked_against == "Commission website"


def test_staff_change_check_and_remove_a_credential(client, ada, license_type, adapter):
    credential = hold(ada, license_type)
    login(client, "membership")
    url = reverse("open_ams_requirements:credential", args=[credential.pk])
    page = client.get(url)
    assert page.status_code == 200 and b"Check with Example board register" in page.content
    client.post(url, {"check": "ex_board"})
    credential.refresh_from_db()
    assert credential.status == "suspended"
    data = {"type": license_type.pk, "number": "SL1234", "region": "EX", "status": "active", "expires_on": "2029-01-01"}
    assert client.post(url, data).status_code == 302
    credential.refresh_from_db()
    assert credential.status == "active" and credential.expires_on == D(2029, 1, 1)
    assert client.post(url, {"delete": "1"}).status_code == 302
    assert not Credential.objects.exists()


def test_a_failed_outside_check_is_reported_without_details(client, ada, license_type):
    def broken(credential):
        raise ConnectionError("issuer down")

    credentials.register_adapter(CredentialAdapter("broken", "Broken register", broken))
    try:
        credential = hold(ada, license_type)
        login(client, "membership")
        url = reverse("open_ams_requirements:credential", args=[credential.pk])
        with mock.patch.object(credentials.logger, "exception") as logged:
            page = client.post(url, {"check": "broken"}, follow=True)
        assert b"The check could not be made" in page.content and logged.called
        credential.refresh_from_db()
        assert credential.checked_at is None
    finally:
        credentials.unregister("broken")


def test_read_only_staff_cannot_add_change_or_remove(client, ada, license_type):
    credential = hold(ada, license_type)
    login(client, "read_only")
    client.post(reverse("open_ams_requirements:credential_add", args=[ada.pk]), {"type": license_type.pk})
    client.post(reverse("open_ams_requirements:credential", args=[credential.pk]), {"delete": "1"})
    assert list(Credential.objects.all()) == [credential]


def test_education_staff_cannot_remove_a_credential(client, ada, license_type):
    credential = hold(ada, license_type)
    login(client, "education")
    client.post(reverse("open_ams_requirements:credential", args=[credential.pk]), {"delete": "1"})
    assert Credential.objects.filter(pk=credential.pk).exists()
