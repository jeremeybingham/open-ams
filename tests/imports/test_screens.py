# SPDX-License-Identifier: AGPL-3.0-or-later
"""The staff import screens (#184, D-0202): upload, map, test run, import, row by row, report, history and the
"Needs attention" link. Forms are posted with CSRF checks on (#119). The jobs are queued, then run by the test.
Names and numbers are invented."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from open_ams.attention import queue
from open_ams.imports import service
from open_ams.imports.models import ImportMapping, ImportRun
from open_ams.imports.retention import prune_import_rows
from open_ams.people.models import Person
from open_ams.permissions import staff
from tests.helpers import starter_code_lists
from tests.people.test_staff_edit import post, staff_client
from tests.people.test_staff_views import make_user

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _starter_lists(db):
    starter_code_lists()


MEMBERS = (
    "Member No,First Name,Last Name,Email\n1001,Ada,Quill,ada@example.org\n1002,Bram,Oakes,bram@example.org\n1003,,,\n"
)
INDEX = reverse("open_ams_imports:index")
NEW = reverse("open_ams_imports:new")


def upload(client, text: str = MEMBERS, name: str = "members.csv", importer: str = "people"):
    return post(client, NEW, {"importer": importer, "file": SimpleUploadedFile(name, text.encode("utf-8"), "text/csv")})


def run_page(run: ImportRun) -> str:
    return reverse("open_ams_imports:run", args=[run.pk])


def step(client, run: ImportRun, action: str, **data):
    return post(client, run_page(run), {"action": action, **data})


def select(page: str, name: str) -> str:
    return page.split(f'name="{name}"', 1)[1].split("</select>", 1)[0]


def mapped_run(client) -> ImportRun:
    run = ImportRun.objects.get(pk=upload(client).url.split("/")[-2])
    step(client, run, "start", start="suggest")
    return ImportRun.objects.get(pk=run.pk)


def test_upload_map_test_and_import_from_the_screens():
    client = staff_client("membership")
    assert NEW in client.get(INDEX).text
    done = upload(client)
    assert done.status_code == 302
    run = ImportRun.objects.get()
    assert (run.filename, run.row_count, run.importer, run.status) == ("members.csv", 3, "people", "uploaded")

    page = client.get(run_page(run)).text
    assert "column_0" in page and "Match columns by their names" in page
    step(client, run, "start", start="suggest")
    run.refresh_from_db()
    assert run.columns == {
        "Member No": "member_number", "First Name": "given_name", "Last Name": "family_name", "Email": "email",
    }  # fmt: skip

    form = {f"column_{n}": run.columns[header] for n, header in enumerate(run.headers)}
    step(client, run, "test", match_on="member_number", save_as="Member list", **form)
    run.refresh_from_db()
    assert run.status == "testing" and run.match_on == "member_number"
    assert ImportMapping.objects.get().name == "Member list"
    assert "refreshes by itself" in client.get(run_page(run)).text
    assert not Person.objects.exists()

    service.test_run(run.pk)
    page = client.get(run_page(run)).text
    assert "Nothing was changed" in page and "Run the import" in page
    rows = client.get(reverse("open_ams_imports:rows", args=[run.pk]), {"outcome": "error"}).text
    assert 'oams-number">3<' in rows and 'oams-number">1<' not in rows  # row 3 has no name; the others are fine
    assert not Person.objects.exists()

    step(client, run, "import")
    service.run_import(run.pk)
    run.refresh_from_db()
    assert run.status == "finished" and run.counts["create"] == 2 and run.counts["error"] == 1
    assert Person.objects.count() == 2
    page = client.get(run_page(run)).text
    assert "Result" in page and "Run the import" not in page
    assert run.filename in client.get(INDEX).text

    report = client.get(reverse("open_ams_imports:report", args=[run.pk]))
    assert report.status_code == 200 and report["Content-Type"].startswith("text/csv")
    assert "ada@example.org" in report.text and "attachment" in report["Content-Disposition"]


def test_a_saved_mapping_starts_the_next_file():
    client = staff_client("membership")
    first = mapped_run(client)
    ImportMapping.objects.create(importer="people", name="Saved", columns=first.columns, match_on="member_number")
    second = ImportRun.objects.get(pk=upload(client).url.split("/")[-2])
    step(client, second, "start", start=f"saved:{ImportMapping.objects.get().pk}")
    second.refresh_from_db()
    assert second.columns == first.columns and second.match_on == "member_number"


def test_a_bad_mapping_is_shown_and_nothing_starts():
    client = staff_client("membership")
    run = ImportRun.objects.get(pk=upload(client).url.split("/")[-2])
    suggested = run.columns
    refused = step(client, run, "test", column_0="member_number", column_1="member_number")
    assert refused.status_code == 302
    follow = client.get(run_page(run)).text
    assert "Two columns are mapped to" in follow
    run.refresh_from_db()
    assert run.status == "uploaded" and run.columns == suggested


def test_a_new_upload_opens_with_matching_columns_mapped():
    """#199: the columns whose names match a field (or an alias) are mapped when the page opens, and rows are
    matched on the member number, else the email, when a column fills it."""
    client = staff_client("membership")
    text = "Member No,First name,Last name,Email address,Shoe size\n1001,Ada,Quill,ada@example.org,7\n"
    run = ImportRun.objects.get(pk=upload(client, text).url.split("/")[-2])
    assert run.columns == {
        "Member No": "member_number", "First name": "given_name", "Last name": "family_name",
        "Email address": "email",
    }  # fmt: skip
    assert run.match_on == "member_number" and run.status == "uploaded"
    page = client.get(run_page(run)).text
    assert "4 of 5 columns matched a field by name" in page
    assert 'value="member_number" selected' in select(page, "column_0")
    assert 'value="member_number" selected' in select(page, "match_on")

    by_email = ImportRun.objects.get(pk=upload(client, "Email,Surname\nbram@example.org,Oakes\n").url.split("/")[-2])
    assert by_email.match_on == "email"


def test_a_new_upload_with_no_matching_column_says_so():
    client = staff_client("membership")
    run = ImportRun.objects.get(pk=upload(client, "Colour,Shoe size\nred,7\n").url.split("/")[-2])
    assert not run.columns and not run.match_on
    assert "No column could be matched by its name" in client.get(run_page(run)).text


def test_a_wrong_file_is_refused_on_the_upload_form():
    client = staff_client("membership")
    refused = upload(client, "not a spreadsheet", name="notes.pdf")
    assert refused.status_code == 200 and "Upload a CSV file" in refused.text
    assert not ImportRun.objects.exists()


def test_a_reader_may_look_but_not_import():
    ImportRun.objects.create(importer="people", filename="old.csv", headers=["A"], row_count=1)
    client = staff_client("read_only", name="reader")
    run = ImportRun.objects.get()
    listing = client.get(INDEX).text
    assert "old.csv" in listing and NEW not in listing
    assert client.get(run_page(run)).status_code == 200
    assert client.get(NEW).status_code in (302, 403)
    refused = post_without_form(client, run_page(run), {"action": "import"})
    assert refused.status_code in (302, 403)
    run.refresh_from_db()
    assert run.status == "uploaded"


def post_without_form(client, url: str, data: dict):
    page = client.get(url)
    token = (
        page.text.split("csrfmiddlewaretoken", 1)[1].split('value="', 1)[1].split('"', 1)[0]
        if "csrfmiddlewaretoken" in page.text
        else ""
    )
    return client.post(url, {"csrfmiddlewaretoken": token, **data})


def test_someone_without_the_permission_gets_no_screen():
    client = staff_client(name="nobody")
    assert client.get(INDEX).status_code in (302, 403)


def test_the_report_of_pruned_rows_is_refused_with_a_message():
    client = staff_client("membership")
    run = mapped_run(client)
    ImportRun.objects.filter(pk=run.pk).update(created_at="2020-01-01T00:00:00Z")
    prune_import_rows()
    page = client.get(reverse("open_ams_imports:rows", args=[run.pk])).text
    assert "have been deleted" in page
    back = client.get(reverse("open_ams_imports:report", args=[run.pk]))
    assert back.status_code == 302


def test_needs_attention_links_to_the_import():
    clerk = staff_client("membership")
    run = mapped_run(clerk)
    ImportRun.objects.filter(pk=run.pk).update(
        status="finished", counts={"error": 2}, finished_at="2026-01-01T00:00:00Z"
    )
    items, _more = queue(staff(make_user("exec2", "executive")))
    assert [i.item.url for i in items if i.source.kind == "import_errors"] == [run_page(run)]
