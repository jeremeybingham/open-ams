# SPDX-License-Identifier: AGPL-3.0-or-later
"""Letters and certificates (#76, D-0043, D-0169): good standing and its registry, issuing and same-day reuse,
withdrawal, the public check page, the portal, the staff screens, batches, permissions, the catalogue, merges and
file removal. Names are invented."""

import datetime
import io
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse
from pypdf import PdfReader

from open_ams import history, permissions, reporting
from open_ams.documents import registry, service, tasks
from open_ams.documents.models import BatchState, Document, DocumentBatch, new_check_code, normalize_code
from open_ams.memberships.models import Membership, MembershipType, Status
from open_ams.people.merge import merge_people
from open_ams.people.models import Organization, Person
from open_ams.permissions import can, member, staff
from open_ams.reporting.checks import check_field
from open_ams.requirements.models import CycleKind, RequirementRule, RequirementState, RequirementStatus
from tests.memberships.test_memberships import login, make_user

pytestmark = pytest.mark.django_db

D = datetime.date
TODAY = D(2026, 6, 15)


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    return tmp_path


@pytest.fixture
def here():
    association = Organization.objects.create(name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION)
    with override_settings(ASSOCIATION_UUID=association.uuid):
        yield association


@pytest.fixture
def regular() -> MembershipType:
    return MembershipType.objects.create(code="regular", label="Regular")


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")


def join(mtype, person, association, **fields) -> Membership:
    return Membership.objects.create(
        type=mtype, person=person, association=association, joined_on=D(2020, 3, 5), **fields
    )


def rule(**fields) -> RequirementRule:
    values = {
        "code": "ce_hours", "label": "Continuing education", "rule_type": "credit_hours", "hours": Decimal(12),
        "cycle_kind": CycleKind.FIXED, "cycle_months": 12, "cycle_starts_on": D(2026, 1, 1),
    } | fields  # fmt: skip
    return RequirementRule.objects.create(**values)


LAST_YEAR = D(2025, 1, 1)


def status(person, made_rule, state, start=LAST_YEAR, **fields) -> RequirementStatus:
    end = D(start.year, 12, 31)
    return RequirementStatus.objects.create(
        person=person, rule=made_rule, cycle_start=start, cycle_end=end, deadline=end, state=state, **fields
    )


def text_of(document: Document) -> str:
    with document.file.open("rb") as f:
        return " ".join(page.extract_text() for page in PdfReader(io.BytesIO(f.read())).pages)


# --- good standing ---


def test_good_standing_needs_an_active_membership_with_this_association(here, regular, ada):
    assert registry.standing_reasons(ada, TODAY) == ["There is no active membership with the association."]
    elsewhere = Organization.objects.create(name="Example State Association", kind=Organization.Kind.ASSOCIATION)
    join(regular, ada, elsewhere)
    assert not registry.in_good_standing(ada, TODAY)
    join(regular, ada, here, status=Status.LAPSED)
    assert not registry.in_good_standing(ada, TODAY)
    join(regular, ada, here)
    assert registry.in_good_standing(ada, TODAY)


def test_an_overdue_requirement_breaks_good_standing(here, regular, ada):
    join(regular, ada, here)
    made = status(ada, rule(), RequirementState.OVERDUE)
    assert registry.standing_reasons(ada, TODAY) == ["A requirement is overdue."]
    made.state = RequirementState.MET
    made.save()
    assert registry.in_good_standing(ada, TODAY)


def test_other_modules_add_standing_checks(here, regular, ada):
    join(regular, ada, here)
    check = registry.StandingCheck("no_debt", "No overdue balance", lambda person, on: "A balance is overdue.")
    registry.register_standing_check(check)
    try:
        assert registry.standing_reasons(ada, TODAY) == ["A balance is overdue."]
        assert registry.get_kind("good_standing").offers(ada, TODAY) == []
    finally:
        registry._CHECKS.pop("no_debt")


def test_a_kind_key_is_registered_once():
    with pytest.raises(ValueError):
        registry.register_kind(registry.get_kind("good_standing"))
    keys = [k.key for k in registry.kinds()][:3]
    assert keys == ["good_standing", "membership_certificate", "requirement_certificate"]


# --- issuing ---


def test_a_letter_of_good_standing_is_a_pdf_with_its_check_code(here, regular, ada):
    join(regular, ada, here)
    clerk = make_user("clerk", "membership")
    letter = service.issue("good_standing", ada, by=clerk, on=TODAY, base_url="https://ams.example.org/")
    assert letter.name == "Ada Quill" and letter.issued_by == clerk and letter.valid
    assert letter.file.name.startswith("issued/") and letter.file.name.endswith(".pdf")
    text = text_of(letter)
    assert "Ada Quill" in text and "Riverbend Area Association" in text and "good standing" in text
    assert letter.code_display in text and "https://ams.example.org/check/" in text
    assert history.events_for(letter).count() == 1


def test_the_same_document_on_the_same_day_is_given_back(here, regular, ada):
    join(regular, ada, here)
    first = service.issue("good_standing", ada, on=TODAY)
    assert service.issue("good_standing", ada, on=TODAY) == first
    assert service.issue("good_standing", ada, on=TODAY + datetime.timedelta(days=1)) != first
    service.withdraw(first, "Wrong date", by=make_user("boss", "executive"))
    again = service.issue("good_standing", ada, on=TODAY)
    assert again != first and Document.objects.count() == 3


def test_nothing_is_issued_that_is_not_offered(here, regular, ada):
    with pytest.raises(ValidationError) as refused:
        service.issue("good_standing", ada, on=TODAY)
    assert refused.value.code == "not_offered"
    with pytest.raises(ValidationError) as unknown:
        service.issue("no_such_kind", ada, on=TODAY)
    assert unknown.value.code == "unknown_kind"
    with pytest.raises(ValidationError):
        service.issue("membership_certificate", ada, "membership:not-a-uuid", on=TODAY)
    assert not Document.objects.exists()


def test_membership_and_requirement_certificates(here, regular, ada):
    membership = join(regular, ada, here)
    offers = registry.get_kind("membership_certificate").offers(ada, TODAY)
    assert [o.key for o in offers] == [f"membership:{membership.uuid}"]
    certificate = service.issue("membership_certificate", ada, offers[0].key, on=TODAY)
    assert "Regular" in text_of(certificate)
    made = rule()
    old = status(ada, made, RequirementState.MET, start=D(2024, 1, 1), met_on=D(2024, 5, 1), progress=Decimal(12))
    new = status(ada, made, RequirementState.MET, met_on=D(2025, 6, 1), progress=Decimal(14))
    offers = registry.get_kind("requirement_certificate").offers(ada, TODAY)
    assert [(o.key, o.current) for o in offers] == [(f"requirement:{new.pk}", True), (f"requirement:{old.pk}", False)]
    completed = service.issue("requirement_certificate", ada, offers[0].key, on=TODAY)
    assert "Continuing education" in text_of(completed)


def test_check_codes():
    code = new_check_code()
    assert len(code) == 12 and not set(code) & set("01ILO")
    assert normalize_code(" abcd-efgh-2345 ") == "ABCDEFGH2345"
    assert normalize_code("<abc>") == "ABC" and normalize_code("<>") == ""


def test_paper_size_setting(here, regular, ada, settings):
    join(regular, ada, here)
    settings.PAPER_SIZE = "a4"
    letter = service.issue("good_standing", ada, on=TODAY)
    with letter.file.open("rb") as f:
        box = PdfReader(io.BytesIO(f.read())).pages[0].mediabox
    assert round(float(box.width)) == 595  # A4 in points


def test_withdrawing_keeps_the_record(here, regular, ada):
    join(regular, ada, here)
    letter = service.issue("good_standing", ada, on=TODAY)
    boss = make_user("boss", "executive")
    service.withdraw(letter, "Issued with the wrong date", by=boss)
    letter.refresh_from_db()
    assert not letter.valid and letter.withdrawn_by == boss and letter.withdrawn_reason == "Issued with the wrong date"
    service.withdraw(letter, "Again", by=boss)  # a second time changes nothing
    letter.refresh_from_db()
    assert letter.withdrawn_reason == "Issued with the wrong date"


# --- the public check page ---


def test_the_check_page_shows_only_name_kind_date_and_validity(client, here, regular, ada):
    join(regular, ada, here)
    letter = service.issue("good_standing", ada, on=TODAY)
    page = client.get(reverse("documents_check:code", args=[letter.code_display.lower()]))
    assert page.status_code == 200 and page["X-Robots-Tag"] == "noindex, nofollow"
    assert "This document is valid." in page.text and "Ada Quill" in page.text
    assert "Letter of good standing" in page.text and "1001" not in page.text
    service.withdraw(letter, "A private reason", by=make_user("boss", "executive"))
    page = client.get(reverse("documents_check:code", args=[letter.check_code]))
    assert "withdrawn" in page.text and "A private reason" not in page.text


def test_the_check_form_and_unknown_codes(client):
    form = client.get(reverse("documents_check:form"))
    assert form.status_code == 200 and "Enter a check code" in form.text
    sent = client.get(reverse("documents_check:form"), {"code": "abcd-efgh-2345"})
    assert sent.status_code == 302 and sent["Location"] == reverse("documents_check:code", args=["ABCDEFGH2345"])
    page = client.get(reverse("documents_check:code", args=["ABCDEFGH2345"]))
    assert "No document has this code." in page.text


# --- the portal ---


def portal_member(client, person) -> None:
    person.account = make_user("ada")
    person.save()
    client.force_login(person.account)


def test_a_member_gets_a_letter_in_the_portal(client, here, regular, ada):
    join(regular, ada, here)
    portal_member(client, ada)
    page = client.get(reverse("documents_portal:list"))
    assert page.status_code == 200 and "Letter of good standing" in page.text
    got = client.post(reverse("documents_portal:get"), {"kind": "good_standing", "offer": ""})
    letter = Document.objects.get()
    assert got.status_code == 302 and got["Location"] == reverse("documents_portal:file", args=[letter.uuid])
    pdf = client.get(got["Location"])
    assert pdf["Content-Type"] == "application/pdf" and pdf["X-Content-Type-Options"] == "nosniff"
    assert b"".join(pdf.streaming_content).startswith(b"%PDF")
    assert letter.issued_by == ada.account
    assert reverse("documents_portal:list") in client.get(reverse("portal:home")).text


def test_the_portal_says_why_there_is_no_letter(client, here, regular, ada):
    join(regular, ada, here)
    status(ada, rule(), RequirementState.OVERDUE)
    portal_member(client, ada)
    page = client.get(reverse("documents_portal:list"))
    assert "A requirement is overdue." in page.text
    refused = client.post(reverse("documents_portal:get"), {"kind": "good_standing", "offer": ""})
    assert refused.status_code == 302 and not Document.objects.exists()


def test_a_member_downloads_only_their_own_documents(client, here, regular, ada):
    other = Person.objects.create(given_name="Bo", family_name="Lark")
    join(regular, other, here)
    theirs = service.issue("good_standing", other, on=TODAY)
    portal_member(client, ada)
    assert client.get(reverse("documents_portal:file", args=[theirs.uuid])).status_code == 404
    page = client.get(reverse("documents_portal:list"))
    assert theirs.code_display not in page.text


def test_the_portal_page_without_a_member_record(client):
    client.force_login(make_user("nobody"))
    page = client.get(reverse("documents_portal:list"))
    assert page.status_code == 200 and "Letter of good standing" not in page.text


# --- staff screens ---


def test_staff_issue_from_the_member_page_and_withdraw(client, here, regular, ada):
    join(regular, ada, here)
    login(client, "membership")
    page = client.get(reverse("open_ams_people:member", args=[ada.pk]))
    assert "Letters and certificates" in page.text and "Issue: Letter of good standing" in page.text
    made = client.post(reverse("open_ams_documents:issue", args=[ada.pk]), {"kind": "good_standing", "offer": ""})
    letter = Document.objects.get()
    assert made["Location"] == reverse("open_ams_documents:document", args=[letter.pk])
    detail = client.get(made["Location"])
    assert detail.status_code == 200 and letter.code_display in detail.text and "Withdraw" in detail.text
    pdf = client.get(reverse("open_ams_documents:document_file", args=[letter.pk]))
    assert pdf["Content-Type"] == "application/pdf"
    assert client.post(made["Location"], {"reason": ""}).status_code == 200
    client.post(made["Location"], {"reason": "Wrong name"})
    letter.refresh_from_db()
    assert not letter.valid and letter.withdrawn_reason == "Wrong name"


def test_the_issue_button_on_the_member_page_carries_its_csrf_token(here, regular, ada):
    # Regression (#109): member panels were included with ``only``, which dropped the CSRF token, so every Issue
    # button on a real server got a 403. The default test client skips CSRF checks; this one does not.
    from django.test import Client

    client = Client(enforce_csrf_checks=True)
    join(regular, ada, here)
    login(client, "membership")
    page = client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    form = page[page.index(reverse("open_ams_documents:issue", args=[ada.pk])) :]
    token = form.split('name="csrfmiddlewaretoken" value="', 1)[1].split('"', 1)[0]
    data = {"csrfmiddlewaretoken": token, "kind": "good_standing", "offer": ""}
    made = client.post(reverse("open_ams_documents:issue", args=[ada.pk]), data)
    assert made.status_code == 302 and Document.objects.count() == 1


def test_education_staff_may_issue_but_not_withdraw(client, here, regular, ada):
    join(regular, ada, here)
    letter = service.issue("good_standing", ada, on=TODAY)
    login(client, "education")
    page = client.get(reverse("open_ams_documents:document", args=[letter.pk]))
    assert page.status_code == 200 and "Withdraw it" not in page.text
    client.post(reverse("open_ams_documents:document", args=[letter.pk]), {"reason": "No"})
    letter.refresh_from_db()
    assert letter.valid


def test_read_only_staff_may_not_issue(client, here, regular, ada):
    join(regular, ada, here)
    login(client, "read_only")
    page = client.get(reverse("open_ams_people:member", args=[ada.pk]))
    assert "Letters and certificates" in page.text and "Issue:" not in page.text
    client.post(reverse("open_ams_documents:issue", args=[ada.pk]), {"kind": "good_standing", "offer": ""})
    assert not Document.objects.exists()


def test_roles():
    for role, may_withdraw in (("executive", True), ("membership", True), ("education", False)):
        subject = staff(make_user(role, role))
        assert can(subject, "documents.add_document") and can(subject, "documents.add_documentbatch")
        assert can(subject, "documents.withdraw_document") is may_withdraw
    for role in ("accounting", "read_only"):
        subject = staff(make_user(role, role))
        assert can(subject, "documents.view_document") and not can(subject, "documents.add_document")


# --- batches ---


def test_a_batch_issues_to_active_members_of_its_types_and_combines_them(here, regular, ada):
    student = MembershipType.objects.create(code="student", label="Student")
    join(regular, ada, here)
    bo = Person.objects.create(given_name="Bo", family_name="Lark")
    join(regular, bo, here)
    status(bo, rule(), RequirementState.OVERDUE)
    cy = Person.objects.create(given_name="Cy", family_name="Wren")
    join(student, cy, here)
    clerk = make_user("clerk", "membership")
    batch = DocumentBatch.objects.create(kind="good_standing", title="Awards", created_by=clerk)
    batch.membership_types.set([regular])
    service.run_batch(batch, on=TODAY)
    batch.refresh_from_db()
    assert (batch.state, batch.issued, batch.skipped) == (BatchState.DONE, 1, 1)
    assert list(Document.objects.values_list("person", flat=True)) == [ada.pk]
    with batch.file.open("rb") as f:
        assert len(PdfReader(io.BytesIO(f.read())).pages) == 1


def test_the_batch_screens_queue_a_job(client, here, regular, ada, django_capture_on_commit_callbacks):
    join(regular, ada, here)
    login(client, "membership")
    assert client.get(reverse("open_ams_documents:batches")).status_code == 200
    assert client.get(reverse("open_ams_documents:batch_new")).status_code == 200
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        made = client.post(
            reverse("open_ams_documents:batch_new"),
            {"kind": "good_standing", "title": "Awards", "types": [regular.pk]},
        )
    batch = DocumentBatch.objects.get()
    assert made["Location"] == reverse("open_ams_documents:batch", args=[batch.pk]) and len(callbacks) == 1
    tasks.run_batch(batch_id=batch.pk)
    page = client.get(made["Location"])
    assert "Download all as one PDF" in page.text
    pdf = client.get(reverse("open_ams_documents:batch_file", args=[batch.pk]))
    assert pdf["Content-Type"] == "application/pdf"
    tasks.run_batch(batch_id=batch.pk)  # only queued batches run
    assert Document.objects.count() == 1


def test_a_batch_covers_only_the_requesters_people(here, regular, ada):
    join(regular, ada, here)
    batch = DocumentBatch.objects.create(kind="good_standing", title="Awards", created_by=None)
    batch.membership_types.set([regular])
    assert list(service.batch_people(batch)) == []


def test_a_failed_batch_is_marked(here, regular, ada, monkeypatch):
    join(regular, ada, here)
    batch = DocumentBatch.objects.create(
        kind="good_standing", title="Awards", created_by=make_user("clerk", "membership")
    )
    batch.membership_types.set([regular])

    def broken(*args, **kwargs):
        raise RuntimeError("no fonts")

    monkeypatch.setattr(service, "render_pdf", broken)
    with pytest.raises(RuntimeError):
        service.run_batch(batch, on=TODAY)
    batch.refresh_from_db()
    assert batch.state == BatchState.FAILED


# --- catalogue, merges, files ---


@pytest.mark.parametrize(
    ("source", "path"),
    [(s, p) for s in ("documents", "document_batches") for p in reporting.catalogue.paths(s, depth=1)],
)
def test_catalogue_fields(source, path, here, regular, ada):
    join(regular, ada, here)
    service.issue("good_standing", ada, on=TODAY)
    check_field(reporting.catalogue, source, path)


def test_the_catalogue_and_permissions_pass_their_checks():
    from open_ams.permissions.checks import problems as permission_problems
    from open_ams.reporting.checks import problems

    assert problems(reporting.catalogue) == []
    assert permission_problems(permissions.service) == []


def test_members_see_their_documents_through_the_scope(here, regular, ada):
    join(regular, ada, here)
    service.issue("good_standing", ada, on=TODAY)
    ada.account = make_user("ada")
    ada.save()
    assert permissions.scoped(member(ada.account), "documents").count() == 1
    assert permissions.scoped(member(make_user("other")), "documents").count() == 0


def test_a_merge_moves_documents(here, regular, ada):
    twin = Person.objects.create(given_name="Ada", family_name="Quill")
    join(regular, twin, here)
    letter = service.issue("good_standing", twin, on=TODAY)
    merge_people(ada, twin, by=staff(make_user("boss", "executive")))
    letter.refresh_from_db()
    assert letter.person_id == ada.pk


def test_deleting_a_document_removes_its_file(here, regular, ada, media, django_capture_on_commit_callbacks):
    join(regular, ada, here)
    letter = service.issue("good_standing", ada, on=TODAY)
    path = media / letter.file.name
    assert path.exists()
    with django_capture_on_commit_callbacks(execute=True):
        letter.delete()
    assert not path.exists()
