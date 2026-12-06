# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Content Security Policy breaks nothing (#26, D-0143): portal, login and staff pages load in a real browser with
no CSP violation. Uses the ``browser`` fixture from ``tests/conftest.py``."""

import pytest
from django.urls import reverse
from django.utils import timezone
from wagtail.models import Collection, Locale, Page

from open_ams.accounts.models import User
from open_ams.api import service as api_service
from open_ams.directory.models import DirectorySettings
from open_ams.documents.models import Document, DocumentBatch
from open_ams.imports.models import ImportRow, ImportRun
from open_ams.lists.models import SavedList
from open_ams.memberships.batches import prepare_batch
from open_ams.memberships.models import Application, Membership, MembershipType, StatusReason
from open_ams.people.models import Organization, Person
from open_ams.portal.models import ThemeSettings
from open_ams.reports import definition as spec
from open_ams.reports import publishing
from open_ams.reports.models import Report
from tests.helpers import with_mfa

pytestmark = [pytest.mark.browser, pytest.mark.django_db(transaction=True)]


def _visit(browser, live_server, client, user, urls: list[str]) -> dict[str, list[str]]:
    client.force_login(user)
    context = browser.new_context()
    context.add_cookies([{"name": "sessionid", "value": client.cookies["sessionid"].value, "url": live_server.url}])
    page = context.new_page()
    errors: list[str] = []
    page.on("console", lambda message: errors.append(message.text) if "Content Security Policy" in message.text else 0)
    found: dict[str, list[str]] = {}
    for url in urls:
        errors.clear()
        response = page.goto(live_server.url + url)
        assert response is not None and response.status == 200, url
        page.wait_for_load_state("networkidle")
        if errors:
            found[url] = list(errors)
    context.close()
    return found


def test_member_and_login_pages_load_without_violations(browser, live_server, client):
    user = User.objects.create_user("ada@example.org")
    Person.objects.create(given_name="Ada", family_name="Quill", account=user)
    MembershipType.objects.create(code="associate", label="Associate", applications_open=True)
    urls = [
        reverse("memberships_portal:apply_list"),
        reverse("memberships_portal:apply", args=["associate"]),
        reverse("portal:home"),
        reverse("portal:profile"),
        reverse("portal:edit_details"),
        reverse("requirements_portal:evidence_list"),
        reverse("requirements_portal:evidence_submit"),
        reverse("requirements_portal:requirement_list"),
        reverse("documents_portal:list"),
        reverse("documents_check:form"),
        reverse("documents_check:code", args=["ABCDEFGH2345"]),
        reverse("account_email"),
        reverse("account_change_password"),
        reverse("mfa_index"),
        reverse("mfa_activate_totp"),
        reverse("mfa_add_webauthn"),
    ]
    found = _visit(browser, live_server, client, user, urls)
    anonymous = browser.new_page()
    login_errors: list[str] = []
    anonymous.on("console", lambda m: login_errors.append(m.text) if "Content Security Policy" in m.text else 0)
    for name in ("account_login", "account_request_login_code", "account_reset_password"):
        anonymous.goto(live_server.url + reverse(name))
        anonymous.wait_for_load_state("networkidle")
    anonymous.close()
    assert not found and not login_errors, (found, login_errors)


def test_staff_pages_load_without_violations(browser, live_server, client):
    # A transaction test's flush removes the rows Wagtail's migrations make: the root page and collection.
    if not Page.objects.exists():
        Page.add_root(instance=Page(title="Root", locale=Locale.objects.get_or_create(language_code="en")[0]))
    if not Collection.objects.exists():
        Collection.add_root(name="Root")
    staff = with_mfa(User.objects.create_superuser("staff@example.org", password="a long passphrase here"))
    person = Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")
    association = Organization.objects.create(name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION)
    mtype = MembershipType.objects.create(code="regular", label="Regular")
    membership = Membership.objects.create(type=mtype, person=person, association=association, joined_on="2026-01-01")
    reason, _made = StatusReason.objects.get_or_create(code="sanction", defaults={"label": "Sanction"})
    batch = prepare_batch(
        title="Suspend", to_status="suspended", reason=reason, effective_on="2026-07-01", memberships=[membership]
    )
    application = Application.objects.create(
        membership=membership, person=person, type=mtype, submitted_at=timezone.now()
    )
    letter = Document.objects.create(
        kind="good_standing", person=person, name="Ada Quill", title="Letter of good standing", issued_on="2026-06-15"
    )
    documents = DocumentBatch.objects.create(kind="good_standing", title="Awards", created_by=staff)
    saved = SavedList.objects.create(name="Everyone", source="people", columns=["name"], owner=staff)
    summary = Report.objects.create(
        name="By type", owner=staff,
        definition={"version": 1, "source": "memberships", "shape": "summary", "groups": [{"field": "type"}],
                    "summaries": [{"fn": "count"}]},
    )  # fmt: skip
    summary.definition = spec.normalize(summary.definition)
    summary.save()
    published = publishing.publish(staff, key="by-type", report=summary)
    run = ImportRun.objects.create(
        importer="people", filename="members.csv", headers=["Name"], row_count=1, columns={"Name": "family_name"}
    )
    ImportRow.objects.create(run=run, number=1, values={"Name": "Quill"}, test_action="create")
    api_client, _token = api_service.create_client(staff, name="Sync", access={"people": "read"})
    urls = [
        reverse("open_ams_api:index"),
        reverse("open_ams_api:new"),
        reverse("open_ams_api:client", args=[api_client.pk]),
        reverse("open_ams_documents:document", args=[letter.pk]),
        reverse("open_ams_documents:batches"),
        reverse("open_ams_documents:batch_new"),
        reverse("open_ams_documents:batch", args=[documents.pk]),
        reverse("open_ams_lists:index"),
        reverse("open_ams_lists:new"),
        reverse("open_ams_lists:list", args=[saved.pk]),
        reverse("open_ams_lists:edit", args=[saved.pk]),
        reverse("open_ams_lists:action", args=[saved.pk, "add_tag"]),
        reverse("list_tags:index"),
        reverse("open_ams_reports:index"),
        reverse("open_ams_reports:new"),
        reverse("open_ams_reports:dashboard"),
        reverse("open_ams_reports:report", args=[summary.pk]),
        reverse("open_ams_reports:edit", args=[summary.pk]),
        reverse("open_ams_reports:drill", args=[summary.pk]) + "?d=%5B%22Regular%22%5D",
        reverse("open_ams_reports:published"),
        reverse("open_ams_reports:publish") + f"?report={summary.pk}",
        reverse("open_ams_reports:publication", args=[published.pk]),
        reverse("open_ams_memberships:applications"),
        reverse("open_ams_memberships:application", args=[application.pk]),
        reverse("wagtailadmin_home"),
        reverse("open_ams_people:list"),
        reverse("open_ams_people:member", args=[person.pk]),
        reverse("open_ams_people:add"),
        reverse("open_ams_people:edit", args=[person.pk]),
        reverse("open_ams_people:relationship_add", args=[person.pk]),
        reverse("open_ams_people:contact_add", args=["person", person.pk, "addresses"]),
        reverse("open_ams_people:organizations"),
        reverse("open_ams_people:organization", args=[association.pk]),
        reverse("open_ams_people:organization_add"),
        reverse("open_ams_people:organization_edit", args=[association.pk]),
        reverse("open_ams_billing:start"),
        reverse("membership_types:index"),
        reverse("membership_types:add"),
        reverse("requirement_rules:index"),
        reverse("requirement_rules:add"),
        reverse("open_ams_requirements:exemption_add", args=[person.pk]),
        reverse("membership_status_labels:index"),
        reverse("membership_status_reasons:index"),
        reverse("open_ams_memberships:status", args=[membership.pk]),
        reverse("open_ams_memberships:batches"),
        reverse("open_ams_memberships:batch_new"),
        reverse("open_ams_attention:queue"),
        reverse("open_ams_imports:index"),
        reverse("open_ams_imports:new"),
        reverse("open_ams_imports:run", args=[run.pk]),
        reverse("open_ams_imports:rows", args=[run.pk]),
        reverse("open_ams_memberships:batch", args=[batch.pk]),
        reverse("wagtailusers_users:index"),
        reverse("wagtailusers_users:edit", args=[staff.pk]),
        reverse("wagtailusers_groups:index"),
        reverse("wagtailusers_groups:add"),
        reverse("wagtailimages:index"),
        reverse("wagtailimages:add_multiple"),
        reverse("wagtaildocs:index"),
        reverse("wagtailadmin_account"),
        reverse("wagtailsettings:edit", args=["directory", "directorysettings", DirectorySettings.load().pk]),
        reverse("wagtailsettings:edit", args=["portal", "themesettings", ThemeSettings.load().pk]),
    ]
    assert not (found := _visit(browser, live_server, client, staff, urls)), found
