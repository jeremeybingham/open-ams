# SPDX-License-Identifier: AGPL-3.0-or-later
"""Evidence (#73, D-0040, D-0166): the record, the file checks, staff entry, member submission and staff decision,
the work queue, the field policy and scope, the catalogue, the importer, merges and the staff and portal screens.
Names and courses are invented."""

import datetime
import io
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.urls import reverse

from open_ams import attention, history, permissions, reporting
from open_ams.imports import importer, service
from open_ams.imports.models import ImportRun
from open_ams.notifications.models import Message
from open_ams.people.merge import merge_people
from open_ams.people.models import ContactType, EmailAddress, Person
from open_ams.permissions import SYNC_SUBJECT, member, staff
from open_ams.reporting.checks import check_field
from open_ams.requirements import evidence
from open_ams.requirements.models import Evidence, EvidenceKind, EvidenceSource, EvidenceStatus
from tests.memberships.test_memberships import login, make_user

pytestmark = pytest.mark.django_db

D = datetime.date
PDF = b"%PDF-1.7\n% invented test file\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 16


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    return tmp_path


@pytest.fixture
def ada() -> Person:
    person = Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")
    EmailAddress.objects.create(
        person=person, email="ada@example.org", type=ContactType.objects.get(kind="email", code="home")
    )
    return person


@pytest.fixture
def course() -> EvidenceKind:
    return EvidenceKind.objects.get(code="course")


def pdf(name: str = "certificate.pdf", body: bytes = PDF) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, body, content_type="application/pdf")


def entry(person, kind, **fields) -> Evidence:
    values = {"title": "Contract Law Update", "hours": Decimal(3), "completed_on": D(2026, 5, 1)} | fields
    return evidence.record(person, kind=kind, **values)


def kinds_sent(person: Person) -> list[str]:
    return list(Message.objects.filter(person=person).order_by("pk").values_list("kind", flat=True))


# --- the record ---


def test_starter_kinds():
    assert set(EvidenceKind.objects.values_list("code", flat=True)) >= {"course", "continuing_education", "other"}


def test_staff_entry_is_approved_and_counts(ada, course):
    clerk = make_user("clerk", "membership")
    made = entry(ada, course, by=staff(clerk), provider="Example School")
    assert made.status == EvidenceStatus.APPROVED and made.source == EvidenceSource.STAFF
    assert made.entered_by == clerk
    assert list(Evidence.objects.counted()) == [made]
    assert history.events_for(made).count() == 1


def test_hours_may_not_be_negative(ada, course):
    with pytest.raises(ValidationError):
        entry(ada, course, hours=Decimal(-1))
    with pytest.raises(IntegrityError), transaction.atomic():
        Evidence.objects.create(person=ada, kind=course, title="X", hours=Decimal(-1), completed_on=D(2026, 1, 1))


def test_a_member_submission_goes_through_submit(ada, course):
    with pytest.raises(ValueError, match="submit"):
        entry(ada, course, source=EvidenceSource.MEMBER)


# --- files ---


@pytest.mark.parametrize(
    ("name", "body", "accepted"),
    [
        ("certificate.pdf", PDF, True),
        ("photo.PNG", PNG, True),
        ("photo.jpg", b"\xff\xd8\xff\xe0" + b"\0" * 16, True),
        ("certificate.pdf", b"<html>not a pdf</html>", False),  # the name alone is not enough
        ("certificate.html", PDF, False),
        ("certificate", PDF, False),
    ],
)
def test_only_pdf_jpeg_and_png_files_are_accepted(name, body, accepted):
    upload = SimpleUploadedFile(name, body)
    if accepted:
        evidence.check_file(upload)
    else:
        with pytest.raises(ValidationError, match="PDF, JPEG or PNG"):
            evidence.check_file(upload)


def test_files_over_the_limit_are_refused(settings):
    settings.EVIDENCE_MAX_UPLOAD_MB = 1
    with pytest.raises(ValidationError, match="larger than 1 MB"):
        evidence.check_file(pdf(body=PDF + b"\0" * (1024 * 1024)))


def test_a_file_is_stored_under_a_random_name_and_removed_with_its_record(
    ada, course, media, django_capture_on_commit_callbacks
):
    made = entry(ada, course, file=pdf("Ada Quill certificate.pdf"))
    assert made.file_name == "Ada Quill certificate.pdf"
    assert made.file.name.startswith("evidence/") and "Quill" not in made.file.name
    stored = media / made.file.name
    assert stored.read_bytes() == PDF
    with django_capture_on_commit_callbacks(execute=True):
        made.delete()
        assert stored.exists()  # removed only once the delete is committed
    assert not stored.exists()


def test_replacing_a_file_removes_the_old_one(ada, course, media, django_capture_on_commit_callbacks):
    made = entry(ada, course, file=pdf())
    old = media / made.file.name
    with django_capture_on_commit_callbacks(execute=True):
        evidence.replace_file(made, pdf("new.pdf"))
        made.save()
    assert not old.exists() and (media / made.file.name).exists() and made.file_name == "new.pdf"


# --- member submission and staff decision ---


def test_a_submission_waits_for_approval_and_counts_once_approved(ada, course):
    clerk = make_user("clerk", "membership")
    sent = evidence.submit(ada, kind=course, title="Pricing", hours=Decimal("2.5"), completed_on=D(2026, 5, 1),
                           file=pdf())  # fmt: skip
    assert sent.status == EvidenceStatus.PENDING and sent.source == EvidenceSource.MEMBER
    assert not Evidence.objects.counted().exists()
    evidence.approve(sent, by=clerk, note="Certificate seen")
    sent.refresh_from_db()
    assert sent.status == EvidenceStatus.APPROVED and sent.decided_by == clerk and sent.decided_at
    assert list(Evidence.objects.counted()) == [sent]
    assert kinds_sent(ada) == ["requirements.evidence_received", "requirements.evidence_approved"]
    with pytest.raises(ValidationError, match="waiting for approval"):
        evidence.reject(sent, by=clerk)


def test_a_rejected_submission_is_kept_and_never_counts(ada, course):
    sent = evidence.submit(ada, kind=course, title="Pricing", hours=Decimal(2), completed_on=D(2026, 5, 1), file=pdf())
    evidence.reject(sent, by=make_user("clerk", "membership"), note="Not an accredited course")
    sent.refresh_from_db()
    assert sent.status == EvidenceStatus.REJECTED and sent.decision_note == "Not an accredited course"
    assert not Evidence.objects.counted().exists()
    assert kinds_sent(ada)[-1] == "requirements.evidence_rejected"


def test_a_submission_needs_a_file_and_a_decision_needs_a_person(ada, course):
    with pytest.raises(ValidationError):
        evidence.submit(ada, kind=course, title="X", hours=Decimal(1), completed_on=D(2026, 5, 1), file=None)
    sent = evidence.submit(ada, kind=course, title="X", hours=Decimal(1), completed_on=D(2026, 5, 1), file=pdf())
    with pytest.raises(ValidationError):
        evidence.approve(sent, by=None)


def test_pending_submissions_are_in_the_work_queue_without_names(ada, course):
    sent = evidence.submit(ada, kind=course, title="Pricing", hours=Decimal(2), completed_on=D(2026, 5, 1), file=pdf())
    entry(ada, course)  # approved: not in the queue
    rows = [r for r in attention.queue(SYNC_SUBJECT)[0] if r.kind == "pending_evidence"]
    assert [r.item.key for r in rows] == [str(sent.pk)]
    assert "Quill" not in rows[0].item.title and "Pricing" not in rows[0].item.title
    assert "pending_evidence" in {r.kind for r in attention.queue(staff(make_user("teacher", "education")))[0]}
    assert "pending_evidence" not in {r.kind for r in attention.queue(staff(make_user("reader", "read_only")))[0]}


# --- permissions and the catalogue ---


def every_path():
    return [(key, path) for key in ("evidence_kinds", "evidence") for path in reporting.catalogue.paths(key, depth=1)]


@pytest.mark.parametrize(("source", "path"), every_path())
def test_every_evidence_field_filters_groups_sums_and_exports(source, path, ada, course):
    entry(ada, course, file=pdf())
    check_field(reporting.catalogue, source, path)


def test_has_file_and_the_relation_from_people(ada, course):
    entry(ada, course, file=pdf())
    entry(ada, course)
    check_field(reporting.catalogue, "people", "evidence.hours")
    has = reporting.catalogue.resolve("evidence", "has_file").expression()
    found = Evidence.objects.annotate(has=has).order_by("pk").values_list("has", flat=True)
    assert list(found) == [True, False]


def test_a_member_sees_and_submits_their_own_evidence_but_not_the_staff_note(ada, course):
    user = make_user("ada")
    ada.account = user
    ada.save()
    mine = entry(ada, course)
    entry(Person.objects.create(family_name="Oakes"), course)
    subject = member(user)
    assert list(permissions.scoped(subject, "evidence", Evidence.objects.all())) == [mine]
    assert permissions.can_see(subject, "evidence", "hours")
    assert permissions.can_edit(subject, "evidence", "title")
    assert not permissions.can_see(subject, "evidence", "decision_note")
    assert not permissions.can_edit(subject, "evidence", "status")


@pytest.mark.parametrize(
    ("role", "add", "decide"),
    [("executive", True, True), ("membership", True, True), ("education", True, True), ("read_only", False, False)],
)
def test_starter_roles(role, add, decide):
    subject = staff(make_user(role, role))
    assert permissions.can(subject, "requirements.view_evidence")
    assert permissions.can(subject, "requirements.add_evidence") is add
    assert permissions.can(subject, "requirements.decide_evidence") is decide


def test_a_merge_moves_the_evidence_to_the_survivor(ada, course):
    twin = Person.objects.create(given_name="Ada", family_name="Quill")
    moved = entry(twin, course)
    merge_people(ada, twin, by=staff(make_user("boss", "executive")))
    moved.refresh_from_db()
    assert moved.person_id == ada.pk


# --- the importer ---


def run_import(clerk, text: str, columns: dict, match_on: str | None = None) -> ImportRun:
    run = service.upload(io.BytesIO(text.encode()), "courses.csv", importer="evidence", by=clerk)
    run = service.set_mapping(run, columns=columns, match_on=match_on, by=clerk)
    service.start_test(run, by=clerk, queue=False)
    service.test_run(run.pk)
    run = ImportRun.objects.get(pk=run.pk)
    service.start_import(run, by=clerk, queue=False)
    service.run_import(run.pk)
    return ImportRun.objects.get(pk=run.pk)


COLUMNS = {"Member No": "member_number", "Kind": "kind", "Course": "title", "Hours": "hours", "Date": "completed_on"}


def test_the_importer_adds_approved_evidence_linked_to_the_import(ada, course):
    user = make_user("clerk", "membership")
    clerk = staff(user)
    text = (
        "Member No,Kind,Course,Hours,Date\n"
        "1001,course,Contract Law Update,3,2026-04-01\n"
        "1001,course,Contract Law Update,3,2026-04-01\n"  # taken twice: not unique
        "1001,no_such,Pricing,2,2026-04-01\n"
        "1001,course,Pricing,two,2026-04-01\n"
        "9999,course,Pricing,2,2026-04-01\n"
    )
    run = run_import(clerk, text, COLUMNS)
    assert (run.counts["create"], run.counts["error"]) == (2, 3)
    made = Evidence.objects.filter(person=ada)
    assert made.count() == 2
    first = made.first()
    assert first.status == EvidenceStatus.APPROVED and first.source == EvidenceSource.IMPORT
    assert first.entered_by == user and first.origin == run


def test_the_importer_updates_by_uuid_and_needs_the_permission(ada, course):
    made = entry(ada, course)
    clerk = staff(make_user("clerk", "membership"))
    run_import(clerk, f"UUID,Member No,Hours\n{made.uuid},1001,4.5\n", {"UUID": "uuid", "Member No": "member_number",
               "Hours": "hours"}, match_on="uuid")  # fmt: skip
    made.refresh_from_db()
    assert made.hours == Decimal("4.5")
    accountant = staff(make_user("acct", "accounting"))
    assert "You may not add or change evidence." in importer("evidence").check_mapping(
        accountant, ["member_number", "hours"]
    )


# --- staff screens ---


def test_the_member_page_lists_evidence_with_approved_hours(client, ada, course):
    entry(ada, course, hours=Decimal(3))
    entry(ada, course, hours=Decimal(2), title="Fair Housing")
    login(client, "education")
    page = client.get(reverse("open_ams_people:member", args=[ada.pk]))
    assert page.status_code == 200
    assert "Fair Housing" in page.text and "5" in page.text and "Add evidence" in page.text


def test_staff_add_evidence_with_a_file(client, ada, course):
    login(client, "membership")
    url = reverse("open_ams_requirements:evidence_add", args=[ada.pk])
    assert client.get(url).status_code == 200
    data = {"kind": course.pk, "title": "Risk Management", "hours": "7.5", "completed_on": "2026-05-02"}
    refused = client.post(url, data | {"upload": SimpleUploadedFile("x.pdf", b"not a pdf")})
    assert refused.status_code == 200 and not Evidence.objects.exists()
    assert client.post(url, data | {"upload": pdf()}).status_code == 302
    made = Evidence.objects.get()
    assert made.source == EvidenceSource.STAFF and made.status == EvidenceStatus.APPROVED and made.file


def test_staff_approve_a_submission_and_download_its_file(client, ada, course):
    sent = evidence.submit(ada, kind=course, title="Pricing", hours=Decimal(2), completed_on=D(2026, 5, 1),
                           file=pdf("mine.pdf"))  # fmt: skip
    login(client, "membership")
    url = reverse("open_ams_requirements:evidence", args=[sent.pk])
    page = client.get(url)
    assert page.status_code == 200 and "Approve" in page.text
    download = client.get(reverse("open_ams_requirements:evidence_file", args=[sent.pk]))
    assert download.status_code == 200 and b"".join(download.streaming_content) == PDF
    assert download["Content-Disposition"].startswith("attachment") and download["X-Content-Type-Options"] == "nosniff"
    assert client.post(url, {"decide": "approve", "note": "Seen"}).status_code == 302
    sent.refresh_from_db()
    assert sent.status == EvidenceStatus.APPROVED and sent.decision_note == "Seen"


def test_staff_without_the_decide_permission_cannot_approve(client, ada, course):
    sent = evidence.submit(ada, kind=course, title="Pricing", hours=Decimal(2), completed_on=D(2026, 5, 1), file=pdf())
    login(client, "read_only")
    client.post(reverse("open_ams_requirements:evidence", args=[sent.pk]), {"decide": "approve"})
    sent.refresh_from_db()
    assert sent.status == EvidenceStatus.PENDING


def test_staff_remove_evidence(client, ada, course, media, django_capture_on_commit_callbacks):
    made = entry(ada, course, file=pdf())
    stored = media / made.file.name
    login(client, "membership")
    with django_capture_on_commit_callbacks(execute=True):
        client.post(reverse("open_ams_requirements:evidence", args=[made.pk]), {"delete": "1"})
    assert not Evidence.objects.exists() and not stored.exists()


# --- portal ---


@pytest.fixture
def ada_signed_in(client, ada):
    ada.account = make_user("ada")
    ada.save()
    client.force_login(ada.account)
    return ada


def test_a_member_sends_evidence_in_the_portal(client, ada_signed_in, course):
    listing = client.get(reverse("requirements_portal:evidence_list"))
    assert listing.status_code == 200 and "Nothing is on record yet" in listing.text
    url = reverse("requirements_portal:evidence_submit")
    assert client.get(url).status_code == 200
    data = {"kind": course.pk, "title": "Pricing Strategies", "hours": "6", "completed_on": "2026-05-01"}
    refused = client.post(url, data)  # no file
    assert refused.status_code == 200 and not Evidence.objects.exists()
    assert client.post(url, data | {"upload": pdf()}).status_code == 302
    sent = Evidence.objects.get()
    assert sent.status == EvidenceStatus.PENDING and sent.source == EvidenceSource.MEMBER
    assert sent.entered_by == ada_signed_in.account
    listing = client.get(reverse("requirements_portal:evidence_list"))
    assert "Pricing Strategies" in listing.text and "Waiting for approval" in listing.text
    download = client.get(reverse("requirements_portal:evidence_file", args=[sent.uuid]))
    assert download.status_code == 200


def test_a_member_cannot_download_someone_elses_file(client, ada_signed_in, course):
    other = entry(Person.objects.create(family_name="Oakes"), course, file=pdf())
    assert client.get(reverse("requirements_portal:evidence_file", args=[other.uuid])).status_code == 404
