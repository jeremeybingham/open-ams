# SPDX-License-Identifier: AGPL-3.0-or-later
"""The member portal (#25, D-0075, D-0106, D-0142): login lands in the portal, the profile page shows and edits only
what the field policy allows, and a member reaches only their own rows. Names and addresses are invented."""

import pytest
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse

from open_ams.accounts.models import User
from open_ams.core.models import CustomFieldDefinition, SensitiveField
from open_ams.history import events_for
from open_ams.people.models import ContactType, EmailAddress, Person, Phone
from open_ams.permissions import Actor, FieldRule, service
from open_ams.portal import PortalPage, pages, register_page
from tests.helpers import with_mfa

pytestmark = pytest.mark.django_db
PASSWORD = "a long passphrase here"


def email_type(code: str = "home") -> ContactType:
    return ContactType.objects.get(kind="email", code=code)


@pytest.fixture
def ada() -> Person:
    user = User.objects.create_user("ada@example.org", password=PASSWORD)
    person = Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001", account=user)
    EmailAddress.objects.create(person=person, email="ada@example.org", type=email_type(), is_preferred=True)
    return person


@pytest.fixture
def bram() -> Person:
    person = Person.objects.create(given_name="Bram", family_name="Okafor")
    EmailAddress.objects.create(person=person, email="bram@example.org", type=email_type())
    return person


@pytest.fixture
def member_client(client, ada):
    client.force_login(ada.account)
    return client


@pytest.fixture
def replace_rule():
    """Swap a field rule for one test, as a layer would (``replace=True``), and put the old one back."""
    saved = dict(service.rules)
    yield lambda *rules: service.register_rule(*(FieldRule(**{**r.__dict__, "replace": True}) for r in rules))
    service.rules.clear()
    service.rules.update(saved)


def test_the_portal_needs_a_login(client):
    page = client.get(reverse("portal:profile"))
    assert page.status_code == 302
    assert page.url.startswith(reverse("account_login"))


def test_a_member_lands_in_the_portal_after_logging_in(client, ada):
    from allauth.account.models import EmailAddress as LoginAddress

    LoginAddress.objects.update_or_create(
        user=ada.account, email="ada@example.org", defaults={"verified": True, "primary": True}
    )
    page = client.post(reverse("account_login"), {"login": "ada@example.org", "password": PASSWORD})
    assert page.status_code == 302
    assert page.url == reverse("portal:home")


def test_the_login_page_has_the_portal_look(client):
    page = client.get(reverse("account_login"))
    assert page.status_code == 200
    assert b"portal/portal.css" in page.content
    assert b'href="#main"' in page.content
    # Sign-up is closed (D-0141): the page must not send members to it.
    assert reverse("account_signup").encode() not in page.content


def test_home_greets_the_member_and_lists_pages(member_client):
    page = member_client.get(reverse("portal:home"))
    assert page.status_code == 200
    assert b"Welcome, Ada Quill" in page.content
    assert reverse("portal:profile").encode() in page.content


def test_a_login_without_a_person_sees_a_notice(client):
    client.force_login(User.objects.create_user("nobody@example.org"))
    for name in ("portal:home", "portal:profile"):
        page = client.get(reverse(name))
        assert page.status_code == 200
        assert b"not linked to a member record" in page.content
    assert client.get(reverse("portal:edit_details")).status_code == 200  # the same notice, no form


def test_the_profile_shows_own_fields_and_hides_sensitive_ones(member_client, ada, bram):
    Person.objects.filter(pk=ada.pk).update(birth_date="1980-02-03")
    page = member_client.get(reverse("portal:profile"))
    assert page.status_code == 200
    content = page.content.decode()
    assert "1001" in content and "ada@example.org" in content
    assert "bram@example.org" not in content
    assert "1980" not in content  # birth date is sensitive and not turned on (D-0101)
    SensitiveField.objects.create(source="people", field="birth_date")
    assert "1980" in member_client.get(reverse("portal:profile")).content.decode()


def test_the_details_form_holds_only_fields_the_member_edits(member_client, ada):
    form = member_client.get(reverse("portal:edit_details")).context["form"]
    assert set(form.fields) == {"preferred_name"}  # legal names and the member number are staff's (people/access.py)


def test_a_member_edits_their_preferred_name_and_the_change_is_tracked(member_client, ada):
    page = member_client.post(
        reverse("portal:edit_details"), {"preferred_name": "Addie", "given_name": "Changed", "member_number": "9"}
    )
    assert page.status_code == 302
    ada.refresh_from_db()
    assert ada.preferred_name == "Addie"
    assert (ada.given_name, ada.member_number) == ("Ada", "1001")  # posted but not in the form: ignored
    latest = events_for(ada).first()
    assert latest.pgh_context["user"] == ada.account_id


def test_a_field_a_layer_makes_read_only_leaves_the_form(member_client, replace_rule):
    staff_and_member = frozenset({Actor.STAFF, Actor.MEMBER, Actor.SYNC})
    replace_rule(FieldRule("people", "preferred_name", see=staff_and_member, edit=frozenset({Actor.STAFF})))
    assert member_client.get(reverse("portal:edit_details")).status_code == 404  # nothing left to edit
    replace_rule(FieldRule("people", "preferred_name"))  # staff and sync only: not even shown
    assert b"preferred name" not in member_client.get(reverse("portal:profile")).content.lower()


def test_custom_fields_follow_their_definition(member_client, ada):
    kind = ContentType.objects.get_for_model(Person)
    CustomFieldDefinition.objects.create(
        record_kind=kind, key="area", label="Practice area", type="choice", choices=["Homes", "Land"],
        see=["staff", "member"], edit=["staff", "member"],
    )  # fmt: skip
    CustomFieldDefinition.objects.create(
        record_kind=kind, key="since", label="Licensed since", type="date", see=["staff", "member"]
    )
    CustomFieldDefinition.objects.create(record_kind=kind, key="notes", label="Staff notes")
    Person.objects.filter(pk=ada.pk).update(custom={"since": "2001-05-06", "notes": "staff only"})
    profile = member_client.get(reverse("portal:profile")).content.decode()
    assert "2001-05-06" in profile and "staff only" not in profile
    form = member_client.get(reverse("portal:edit_details")).context["form"]
    assert "custom__area" in form.fields and "custom__since" not in form.fields and "custom__notes" not in form.fields
    bad = member_client.post(reverse("portal:edit_details"), {"preferred_name": "", "custom__area": "Sea"})
    assert bad.status_code == 200 and bad.context["form"].errors["custom__area"]
    member_client.post(reverse("portal:edit_details"), {"preferred_name": "", "custom__area": "Land"})
    ada.refresh_from_db()
    assert ada.custom == {"since": "2001-05-06", "notes": "staff only", "area": "Land"}


def test_a_member_adds_an_email_address_and_it_can_take_over_preferred(member_client, ada):
    url = reverse("portal:add_contact", args=["email_addresses"])
    form = member_client.get(url).context["form"]
    assert set(form.fields) == {"email", "type", "is_preferred"}
    home = email_type()
    page = member_client.post(url, {"email": "ada.q@example.net", "type": home.pk, "is_preferred": "on"})
    assert page.status_code == 302
    rows = {row.email: row.is_preferred for row in ada.email_addresses.all()}
    assert rows == {"ada@example.org": False, "ada.q@example.net": True}


def test_a_contact_point_is_checked_like_any_other(member_client, ada):
    url = reverse("portal:add_contact", args=["email_addresses"])
    page = member_client.post(url, {"email": "not an address", "type": email_type().pk})
    assert page.status_code == 200 and "email" in page.context["form"].errors
    phone_type = ContactType.objects.get(kind="phone", code="home")
    page = member_client.post(url, {"email": "x@example.org", "type": phone_type.pk})  # a phone type on an email
    assert page.status_code == 200 and "type" in page.context["form"].errors


def test_a_member_edits_and_removes_their_own_rows(member_client, ada):
    phone = Phone.objects.create(person=ada, number="555-0123", type=ContactType.objects.get(kind="phone", code="home"))
    edit = reverse("portal:edit_contact", args=["phones", phone.pk])
    page = member_client.post(edit, {"number": "555-0145", "extension": "", "type": phone.type_id})
    assert page.status_code == 302
    phone.refresh_from_db()
    assert phone.number == "555-0145"
    remove = reverse("portal:remove_contact", args=["phones", phone.pk])
    assert member_client.get(remove).status_code == 200  # the question first
    assert member_client.post(remove).status_code == 302
    assert not Phone.objects.filter(pk=phone.pk).exists()


def test_a_member_cannot_reach_someone_elses_rows(member_client, bram):
    theirs = bram.email_addresses.get()
    for name in ("portal:edit_contact", "portal:remove_contact"):
        assert member_client.get(reverse(name, args=["email_addresses", theirs.pk])).status_code == 404
        assert member_client.post(reverse(name, args=["email_addresses", theirs.pk])).status_code == 404
    assert EmailAddress.objects.filter(pk=theirs.pk, email="bram@example.org").exists()
    assert member_client.get(reverse("portal:add_contact", args=["groups"])).status_code == 404


def test_adding_needs_edit_access_to_the_required_fields(member_client, replace_rule):
    seen = frozenset({Actor.STAFF, Actor.MEMBER, Actor.SYNC})
    replace_rule(FieldRule("email_addresses", "type", see=seen, edit=frozenset({Actor.STAFF, Actor.SYNC})))
    assert member_client.get(reverse("portal:add_contact", args=["email_addresses"])).status_code == 404
    page = member_client.get(reverse("portal:profile")).content.decode()
    assert reverse("portal:add_contact", args=["email_addresses"]) not in page


def test_staff_without_a_second_factor_are_still_sent_to_set_one_up(client, ada):
    ada.account.is_staff = True
    ada.account.save()
    client.force_login(ada.account)
    page = client.get(reverse("portal:home"))
    assert page.status_code == 302 and page.url == reverse("mfa_index")


def test_modules_add_portal_pages():
    register_page(PortalPage("test_page", "Test page", "portal:profile", order=50, show=lambda request: False))
    try:
        assert "test_page" in [page.key for page in pages()]
        assert "test_page" not in [page.key for page in pages(object())]
        with pytest.raises(ValueError):
            register_page(PortalPage("test_page", "Again", "portal:home"))
    finally:
        from open_ams.portal import registry

        registry._PAGES.pop("test_page")


def test_staff_with_a_member_record_get_a_staff_link_and_members_do_not(member_client, ada):
    """#120: staff who are members too use the portal, and reach the staff shell from its navigation."""
    admin = reverse("wagtailadmin_home").encode()
    assert admin not in member_client.get(reverse("portal:home")).content
    ada.account.is_staff = True
    ada.account.save()
    with_mfa(ada.account)
    page = member_client.get(reverse("portal:home"))
    assert page.status_code == 200
    assert b"Staff admin" in page.content and admin in page.content


def test_a_member_without_a_record_still_sees_the_no_record_page(client):
    client.force_login(User.objects.create_user("cleo@example.org", password=PASSWORD))
    page = client.get(reverse("portal:home"))
    assert page.status_code == 200
    assert b"No member record" in page.content
