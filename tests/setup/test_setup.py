# SPDX-License-Identifier: AGPL-3.0-or-later
"""First-run setup (#198, D-0206): the association and the first staff account, from the environment or the setup
screen behind a one-time link; details the environment sets win. Names and addresses are invented."""

import io
import re
import sys

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, override_settings
from django.urls import reverse

from open_ams.accounts.models import User
from open_ams.memberships.models import default_association
from open_ams.people import edit, federation
from open_ams.people.models import (
    Address,
    EmailAddress,
    Organization,
    Person,
    Phone,
    RelationshipRole,
    ThisAssociation,
)
from open_ams.permissions import SYNC_SUBJECT, staff
from open_ams.setup import service
from open_ams.setup.models import SetupState
from open_ams.website.models import FooterSettings

pytestmark = pytest.mark.django_db

ENV = {
    "name": "Harbour Keepers Association",
    "email": "office@example.org",
    "address_line1": "1 Pier Road",
    "address_city": "Saltby",
    "address_country": "us",
}
STAFF = {"email": "ada@example.org", "given_name": "Ada", "family_name": "Quill"}
PASSWORD = "plum orchard by the river"


def _migrate_hook(**kwargs) -> str:
    out = io.StringIO()
    real, sys.stdout = sys.stdout, out
    try:
        service.on_post_migrate(sender=None, **kwargs)
    finally:
        sys.stdout = real
    return out.getvalue()


# --- the stored association and the environment ---


def test_the_stored_association_is_used_unless_the_setting_names_another():
    stored = Organization.objects.create(name="Stored Association", kind="association")
    other = Organization.objects.create(name="Other Association", kind="association")
    with override_settings(ASSOCIATION_UUID=None):
        assert federation.this_association() is None
        federation.store(stored)
        assert federation.this_association() == stored
    with override_settings(ASSOCIATION_UUID=other.uuid):
        assert federation.this_association() == other


def test_only_an_association_can_be_stored():
    office = Organization.objects.create(name="Harbour Realty", kind="office")
    with pytest.raises(ValidationError, match="kind Association"):
        federation.store(office)


def test_the_environment_adds_the_association_and_wins_at_every_migrate():
    with override_settings(ASSOCIATION_UUID=None, ASSOCIATION_DETAILS=ENV):
        _migrate_hook()
        association = federation.this_association()
        assert association.kind == "association" and association.name == ENV["name"]
        details = federation.details_of(association)
        assert details["email"] == "office@example.org" and details["address_country"] == "US"
        assert details["address_city"] == "Saltby"
        # Changed in the database by the sync's own path, then put back from the environment by the next migrate.
        edit.update_organization(association, by=SYNC_SUBJECT, values={"name": "Renamed"})
        _migrate_hook()
        association.refresh_from_db()
        assert association.name == ENV["name"]
    assert Organization.objects.filter(kind="association").count() == 1
    assert ThisAssociation.objects.count() == 1


def test_details_the_environment_sets_are_locked_for_staff(rf):
    clerk = User.objects.create_superuser("clerk@example.org")
    with override_settings(ASSOCIATION_UUID=None, ASSOCIATION_DETAILS=ENV):
        _migrate_hook()
        association = federation.this_association()
        with pytest.raises(ValidationError, match="environment"):
            edit.update_organization(association, by=staff(clerk), values={"name": "Renamed"})
        edit.update_organization(association, by=staff(clerk), values={"website": "https://example.org"})
        row = EmailAddress.objects.get(organization=association)
        with pytest.raises(ValidationError, match="environment"):
            edit.update_contact(row, by=staff(clerk), values={"email": "new@example.org"})
        with pytest.raises(ValidationError, match="environment"):
            edit.remove_contact(row, by=staff(clerk))
        # Not set in the environment: a phone staff add stays theirs to change.
        phone = edit.add_contact(
            association, Phone, by=staff(clerk), values={"number": "+1 555 0100", "type": "business"}
        )
        edit.update_contact(phone, by=staff(clerk), values={"number": "+1 555 0101"})
    # Without the environment, nothing is locked.
    with override_settings(ASSOCIATION_UUID=association.uuid, ASSOCIATION_DETAILS={}):
        edit.update_organization(association, by=staff(clerk), values={"name": "Renamed"})


def test_the_environment_names_the_first_staff_account():
    admin = {"email": "Ada@Example.org", "given_name": "Ada", "family_name": "Quill"}
    with override_settings(ASSOCIATION_UUID=None, ASSOCIATION_DETAILS=ENV, SETUP_ADMIN=admin):
        assert _migrate_hook() == ""  # finished: nothing to print
        assert service.is_finished()
        _migrate_hook()  # a second migrate makes no second login
    user = User.objects.get()
    assert user.is_staff and user.is_superuser and not user.has_usable_password()
    assert (user.first_name, user.last_name) == ("Ada", "Quill")
    assert list(user.groups.values_list("role__starter", flat=True)) == ["executive"]
    person = Person.objects.get(account=user)
    assert person.relationships.get().organization.name == ENV["name"]
    footer = FooterSettings.load()
    assert footer.email == "office@example.org" and footer.address == "1 Pier Road\nSaltby"


# --- the setup link ---


def test_migrate_prints_a_new_link_while_setup_is_unfinished():
    with override_settings(ASSOCIATION_UUID=None, SETUP_TOKEN=""):
        first = re.search(r"token=(\S+)", _migrate_hook()).group(1)
        assert service.token_ok(first)
        second = re.search(r"token=(\S+)", _migrate_hook()).group(1)
        assert service.token_ok(second) and not service.token_ok(first)
        assert _migrate_hook(verbosity=0) == ""
        assert SetupState.objects.get().token_hash not in (first, second)  # only a hash is kept


def test_the_environment_can_fix_the_token():
    with override_settings(ASSOCIATION_UUID=None, SETUP_TOKEN="fixed-token-for-scripts"):
        assert "token=fixed-token-for-scripts" in _migrate_hook()
        assert service.token_ok("fixed-token-for-scripts") and not service.token_ok("other")


def test_the_setup_link_command():
    with override_settings(ASSOCIATION_UUID=None, SETUP_TOKEN=""):
        out = io.StringIO()
        call_command("setup_link", stdout=out)
        assert service.token_ok(out.getvalue().strip().split("token=")[1])


def test_the_setup_link_command_refuses_once_finished():
    with override_settings(ASSOCIATION_UUID=None, ASSOCIATION_DETAILS=ENV, SETUP_ADMIN=STAFF):
        _migrate_hook()
        with pytest.raises(CommandError, match="finished"):
            call_command("setup_link")


# --- the setup screen ---


def _open(client: Client, token: str) -> None:
    response = client.get(reverse("setup:start") + f"?token={token}")
    assert response.status_code == 302 and response.url == reverse("setup:start")


def _csrf(client: Client) -> str:
    response = client.get(reverse("setup:start"))
    assert response.status_code == 200
    return re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', response.content.decode()).group(1)


def _form(**extra) -> dict:
    return {
        "name": "Riverbend Area Association",
        "email": "hello@example.org",
        "phone": "+1 555 0100",
        "website": "riverbend.example.org",
        "address_line1": "2 Mill Lane",
        "address_city": "Riverbend",
        "address_country": "ca",
        "staff_email": STAFF["email"],
        "staff_given_name": STAFF["given_name"],
        "staff_family_name": STAFF["family_name"],
        "password1": PASSWORD,
        "password2": PASSWORD,
        **extra,
    }


def test_the_screen_needs_the_token():
    with override_settings(ASSOCIATION_UUID=None, SETUP_TOKEN=""):
        service.new_token()
        client = Client()
        assert client.get(reverse("setup:start")).status_code == 403
        assert client.get(reverse("setup:start") + "?token=wrong").status_code == 403
        assert client.post(reverse("setup:start"), _form()).status_code == 403
    assert not Organization.objects.exists() and not User.objects.exists()


def test_the_screen_sets_up_the_association_and_the_first_staff_account():
    with override_settings(ASSOCIATION_UUID=None, SETUP_TOKEN=""):
        token = service.new_token()
        client = Client(enforce_csrf_checks=True)
        _open(client, token)
        response = client.post(reverse("setup:start"), {**_form(), "csrfmiddlewaretoken": _csrf(client)})
        assert response.status_code == 302 and response.url == reverse("wagtailadmin_home")
        association = federation.this_association()
        assert association.name == "Riverbend Area Association"
        assert association.website == "https://riverbend.example.org"
        assert Address.objects.get(organization=association).country == "CA"
        user = User.objects.get()
        assert user.check_password(PASSWORD) and user.groups.filter(role__starter="executive").exists()
        assert int(client.session["_auth_user_id"]) == user.pk
        assert service.is_finished() and not service.token_ok(token)
        # Finished: the screen is gone, and memberships have their association.
        assert Client().get(reverse("setup:start")).status_code == 404
        assert default_association() == association


def test_the_screen_shows_environment_details_locked_and_ignores_them_in_a_post():
    with override_settings(ASSOCIATION_UUID=None, ASSOCIATION_DETAILS=ENV, SETUP_TOKEN="t0ken"):
        _migrate_hook()
        client = Client()
        _open(client, "t0ken")
        page = client.get(reverse("setup:start")).content.decode()
        assert re.search(r'<input[^>]*name="name"[^>]*disabled', page)
        assert "environment; change it there" in page
        response = client.post(reverse("setup:start"), _form(name="Something Else", email="other@example.org"))
        assert response.status_code == 302
        association = federation.this_association()
        assert association.name == ENV["name"]
        assert federation.details_of(association)["email"] == "office@example.org"
        assert federation.details_of(association)["phone"] == "+1 555 0100"  # not in the environment: taken


def test_the_screen_completes_a_login_made_with_createsuperuser():
    existing = User.objects.create_superuser(STAFF["email"])
    with override_settings(ASSOCIATION_UUID=None, SETUP_TOKEN="t0ken"):
        client = Client()
        _open(client, "t0ken")
        response = client.post(reverse("setup:start"), _form(password1="", password2=""))
        assert response.status_code == 302
    existing.refresh_from_db()
    assert (existing.first_name, existing.last_name) == ("Ada", "Quill")
    assert existing.groups.filter(role__starter="executive").exists() and not existing.has_usable_password()
    assert Person.objects.get(account=existing).relationships.exists()
    assert User.objects.count() == 1


def test_the_screen_asks_only_for_the_association_when_staff_are_ready():
    admin = {"email": "lead@example.org", "given_name": "Lin", "family_name": "Reed"}
    with override_settings(ASSOCIATION_UUID=None, SETUP_ADMIN=admin, SETUP_TOKEN="t0ken"):
        _migrate_hook()
        assert not service.is_finished()  # no association yet
        client = Client()
        _open(client, "t0ken")
        assert 'name="staff_email"' not in client.get(reverse("setup:start")).content.decode()
        response = client.post(reverse("setup:start"), {"name": "Lakeside Association"})
        assert response.status_code == 200 and "The association is set up" in response.content.decode()
        assert service.is_finished()
        # The staff member was made before there was an association: finishing links them to it as an employee.
        link = Person.objects.get(account__email="lead@example.org").relationships.get()
        assert link.organization == federation.this_association() and link.role.code == "employee"
        assert link.is_primary


def test_finishing_links_staff_without_taking_over_their_primary_organization():
    association = Organization.objects.create(name="Old Association", kind="association")
    firm = Organization.objects.create(name="Quill Brokerage", kind="company")
    user = User.objects.create_superuser("old@example.org")
    user.groups.add(service._starter_role().group)
    person = edit.create_person(by=SYNC_SUBJECT, values={"given_name": "Old", "family_name": "Hand"})
    person.account = user
    person.save(update_fields=["account"])
    edit.add_relationship(
        person, firm, by=SYNC_SUBJECT, role=RelationshipRole.objects.get(code="employee"), is_primary=True
    )
    with override_settings(ASSOCIATION_UUID=association.uuid):
        assert service.finish_if_ready()
    rows = {r.organization.name: r.is_primary for r in person.relationships.all()}
    assert rows == {"Quill Brokerage": True, "Old Association": False}


def test_the_screen_checks_the_password_and_the_names():
    with override_settings(ASSOCIATION_UUID=None, SETUP_TOKEN="t0ken"):
        client = Client()
        _open(client, "t0ken")
        response = client.post(reverse("setup:start"), _form(password2="something else entirely"))
        assert response.status_code == 200 and "not the same" in response.content.decode()
        response = client.post(reverse("setup:start"), _form(staff_family_name="", name=""))
        assert response.status_code == 200
    assert not Organization.objects.exists() and not User.objects.exists() and not service.is_finished()


def test_an_install_upgraded_with_an_association_and_staff_is_finished_at_migrate():
    association = Organization.objects.create(name="Old Association", kind="association")
    user = User.objects.create_superuser("old@example.org")
    user.groups.add(service._starter_role().group)
    with override_settings(ASSOCIATION_UUID=association.uuid):
        assert _migrate_hook() == ""
        assert service.is_finished()


def test_a_missing_association_says_what_to_do():
    with override_settings(ASSOCIATION_UUID=None), pytest.raises(ValidationError, match="first-run setup"):
        default_association()
