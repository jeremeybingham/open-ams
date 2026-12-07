# SPDX-License-Identifier: AGPL-3.0-or-later
"""The member directory (#133, D-0193): who is listed, the fields it offers and shows, the portal page, the opt-out
(the member's and staff's), the snippet and its frame policy, the website page, the API endpoint and the layer
search hook. Names are invented."""

import datetime

import pytest
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.test import Client, override_settings
from django.urls import reverse

from open_ams.api import service as api_service
from open_ams.directory import registry, service
from open_ams.directory.models import DirectorySettings, OptOut
from open_ams.memberships.models import Membership, MembershipType, Status
from open_ams.people.models import (
    Address,
    ContactType,
    EmailAddress,
    Organization,
    Person,
    Relationship,
    RelationshipRole,
)
from open_ams.permissions import can_see, directory_reader
from open_ams.website.models import DirectoryPage, HomePage
from tests.helpers import with_mfa
from tests.memberships.test_memberships import here, make_user  # noqa: F401 (here is a fixture)

pytestmark = pytest.mark.django_db

D = datetime.date
FIELDS = ["name", "relationships.organization.name", "memberships.type", "email_addresses.email", "addresses.locality"]


def person(given: str, family: str, *, login: bool = False) -> Person:
    from open_ams.accounts.models import User

    account = (
        User.objects.create_user(f"{given.lower()}@example.org", password="a long passphrase here") if login else None
    )
    return Person.objects.create(given_name=given, family_name=family, account=account)


def hold(mtype: MembershipType, who: Person, status: str = Status.ACTIVE) -> Membership:
    return Membership.objects.create(type=mtype, person=who, joined_on=D(2025, 1, 1), status=status)


def configure(enabled=True, fields=FIELDS, public=("name", "addresses.locality"), sites="") -> DirectorySettings:
    config = DirectorySettings.load()
    config.enabled, config.fields, config.public_fields, config.embed_sites = enabled, list(fields), list(public), sites
    config.save()
    return config


def signed_in(who: Person, *, csrf: bool = False) -> Client:
    client = Client(enforce_csrf_checks=csrf)
    client.force_login(who.account)
    return client


def post_with_csrf(client: Client, url: str, data: dict):
    client.get(reverse("portal:profile"))
    return client.post(url, {**data, "csrfmiddlewaretoken": client.cookies["csrftoken"].value})


@pytest.fixture
def folk(here):  # noqa: F811
    listed_type = MembershipType.objects.create(code="regular", label="Regular", benefits=["portal", "directory"])
    unlisted_type = MembershipType.objects.create(code="student", label="Student", benefits=["portal"])
    firm = Organization.objects.create(name="Lantern Realty")
    home = ContactType.objects.get(kind="email", code="home")
    ada = person("Ada", "Quill", login=True)
    ben = person("Ben", "Rook", login=True)
    cal = person("Cal", "Stone")
    dee = person("Dee", "Moss")
    eve = person("Eve", "Wren", login=True)
    for who in (ada, ben):
        hold(listed_type, who)
    hold(listed_type, cal, Status.LAPSED)
    hold(unlisted_type, dee)
    hold(unlisted_type, eve)
    EmailAddress.objects.create(person=ada, email="ada@example.org", type=home, is_preferred=True)
    EmailAddress.objects.create(
        person=ada, email="ada.old@example.org", type=ContactType.objects.get(kind="email", code="business")
    )
    address_home = ContactType.objects.get(kind="address", code="home")
    Address.objects.create(person=ada, line1="1 Quay Lane", locality="Riverbend", type=address_home, is_preferred=True)
    Relationship.objects.create(person=ada, organization=firm, role=RelationshipRole.objects.get(code="employee"))
    Relationship.objects.create(
        person=ben, organization=Organization.objects.create(name="Old Firm"),
        role=RelationshipRole.objects.get(code="employee"), end_date=D(2020, 1, 1),
    )  # fmt: skip
    return {"ada": ada, "ben": ben, "cal": cal, "dee": dee, "eve": eve, "regular": listed_type}


def names(people) -> list[str]:
    return [p.given_name for p in people]


# --- who is listed ---


def test_the_directory_is_off_until_staff_turn_it_on(folk):
    assert service.search({}, public=False).count() == 0
    configure()
    assert names(service.search({}, public=False)) == ["Ada", "Ben"]


def test_only_current_memberships_of_a_type_with_the_benefit_list_and_opting_out_removes_a_person(folk):
    configure()
    service.opt_out(folk["ben"], by_staff=False)
    assert names(service.search({}, public=False)) == ["Ada"]
    service.opt_in(folk["ben"])
    assert names(service.search({}, public=False)) == ["Ada", "Ben"]
    assert not OptOut.objects.exists()


def test_the_directory_offers_no_street_birth_date_or_member_number():
    offered = {column.path for column in service.offered()}
    assert {"name", "email_addresses.email", "addresses.locality", "memberships.type"} <= offered
    reader = directory_reader()
    for path in ("addresses.line1", "birth_date", "member_number", "middle_name"):
        assert not can_see(reader, "people", path)


def test_the_setting_refuses_a_public_field_not_shown_and_a_site_that_is_not_an_origin():
    config = DirectorySettings(fields=["name"], public_fields=["name", "email_addresses.email"])
    with pytest.raises(ValidationError) as error:
        config.clean()
    assert "public_fields" in error.value.message_dict
    config = DirectorySettings(embed_sites="https://chapter.example.org\nhttp://plain.example.org\nhttps://x.org/page")
    with pytest.raises(ValidationError) as error:
        config.clean()
    assert "http://plain.example.org" in error.value.message_dict["embed_sites"][0]
    config.embed_sites = "https://chapter.example.org/\nhttps://chapter.example.org"
    config.clean()
    assert config.origins == ["https://chapter.example.org"]


def test_values_are_read_from_preferred_and_current_rows_only(folk):
    configure()
    rows = service.rows(service.search({}, public=False), service.columns(public=False))
    ada, ben = (row["values"] for row in rows)
    assert ada["name"] == "Ada Quill"
    assert ada["email_addresses.email"] == "ada@example.org"  # the preferred one only
    assert ada["addresses.locality"] == "Riverbend"
    assert ada["relationships.organization.name"] == "Lantern Realty"
    assert ada["memberships.type"] == "Regular"
    assert ben["relationships.organization.name"] == ""  # an ended relationship


def test_search_by_name_organization_and_type(folk):
    configure()
    assert names(service.search({"q": "quill"}, public=False)) == ["Ada"]
    assert names(service.search({"q": "lantern"}, public=False)) == ["Ada"]
    assert names(service.search({"q": "lantern"}, public=True)) == []  # the organization is not public
    assert names(service.search({"type": "regular"}, public=False)) == ["Ada", "Ben"]
    assert names(service.search({"type": "student"}, public=False)) == []


def test_a_layer_adds_a_search(folk):
    search = registry.DirectorySearch(
        "initial", "Initial", apply=lambda people, value: people.filter(Q(family_name__istartswith=value))
    )
    registry.register_directory_search(search)
    try:
        configure()
        assert names(service.search({"initial": "R"}, public=False)) == ["Ben"]
        assert names(service.search({"initial": "R"}, public=True)) == ["Ada", "Ben"]  # not a public search
        with pytest.raises(ValueError, match="reserved"):
            registry.register_directory_search(registry.DirectorySearch("q", "Q", apply=lambda p, v: p))
    finally:
        registry._SEARCHES.pop("initial")


# --- the portal ---


def test_members_with_a_current_membership_open_the_directory_others_do_not(folk):
    url = reverse("directory_portal:directory")
    assert signed_in(folk["ada"]).get(url).status_code == 404  # off
    configure()
    page = signed_in(folk["eve"]).get(url)  # a current membership without the benefit still opens it
    assert page.status_code == 200
    text = page.content.decode()
    assert "Ada Quill" in text and "ada@example.org" in text and "Lantern Realty" in text
    assert "Cal" not in text and "Dee" not in text
    assert "Directory" in signed_in(folk["eve"]).get(reverse("portal:home")).content.decode()
    stranger = Person.objects.create(given_name="Fay", family_name="Pike", account=make_user("fay"))
    assert signed_in(stranger).get(url).status_code == 404
    assert Client().get(url).status_code == 302  # to sign in


def test_a_member_opts_out_and_back_in_from_the_profile_page(folk):
    configure()
    client = signed_in(folk["ada"], csrf=True)
    assert "You are listed in the member directory" in client.get(reverse("portal:profile")).content.decode()
    post_with_csrf(client, reverse("directory_portal:listing"), {"listed": "no"})
    assert OptOut.objects.filter(person=folk["ada"], by_staff=False).exists()
    assert "You chose not to be listed" in client.get(reverse("portal:profile")).content.decode()
    post_with_csrf(client, reverse("directory_portal:listing"), {"listed": "yes"})
    assert not OptOut.objects.exists()
    # Not listed and never opted out: the profile says nothing about the directory.
    assert "member directory" not in signed_in(folk["eve"]).get(reverse("portal:profile")).content.decode()


def test_a_member_cannot_undo_a_staff_opt_out(folk):
    configure()
    service.opt_out(folk["ada"], by_staff=True)
    client = signed_in(folk["ada"], csrf=True)
    assert "Staff took you out" in client.get(reverse("portal:profile")).content.decode()
    post_with_csrf(client, reverse("directory_portal:listing"), {"listed": "yes"})
    assert OptOut.objects.filter(person=folk["ada"], by_staff=True).exists()


# --- staff ---


def test_staff_with_the_right_role_take_a_person_out_and_others_only_see_it(folk):
    configure()
    clerk = with_mfa(make_user("clerk", "membership"))
    client = Client(enforce_csrf_checks=False)
    client.force_login(clerk)
    page = client.get(reverse("open_ams_people:member", args=[folk["ada"].pk]))
    assert "Listed in the member directory." in page.content.decode()
    client.post(reverse("open_ams_directory:change", args=[folk["ada"].pk]), {"listed": "no"})
    assert OptOut.objects.filter(person=folk["ada"], by_staff=True).exists()
    reader = with_mfa(make_user("reader", "read_only"))
    other = Client()
    other.force_login(reader)
    assert (
        "Staff took this person out."
        in other.get(reverse("open_ams_people:member", args=[folk["ada"].pk])).content.decode()
    )
    other.post(reverse("open_ams_directory:change", args=[folk["ada"].pk]), {"listed": "yes"})
    assert OptOut.objects.exists()  # refused: read-only staff see the opt-out but do not change it


def test_while_the_directory_is_off_the_member_page_says_when_an_opt_out_takes_effect(folk):
    # Regression (#203): "Take out of the directory" was offered with no word that the directory is off.
    client = Client()
    client.force_login(with_mfa(make_user("clerk", "membership")))
    member = reverse("open_ams_people:member", args=[folk["ada"].pk])
    later = "A change here takes effect when the directory is turned on."
    assert later in client.get(member).content.decode()
    done = client.post(reverse("open_ams_directory:change", args=[folk["ada"].pk]), {"listed": "no"}, follow=True)
    assert "will not be listed when the member directory is turned on" in done.content.decode()
    configure()
    assert later not in client.get(member).content.decode()


def test_staff_can_report_on_opt_outs(folk):
    from open_ams.reporting import catalogue

    service.opt_out(folk["ben"], by_staff=False)
    expression = catalogue.resolve("people", "directory_opt_out").expression()
    flagged = Person.objects.annotate(out=expression).filter(out=True)
    assert names(flagged) == ["Ben"]


# --- the snippet and the website ---


def test_the_snippet_shows_public_fields_to_the_sites_the_setting_names(folk):
    url = reverse("directory_public:embed")
    configure(public=())
    assert Client().get(url).status_code == 404  # members-only: no public field
    configure(sites="https://chapter.example.org")
    page = Client().get(url)
    assert page.status_code == 200
    text = page.content.decode()
    assert "Ada Quill" in text and "Riverbend" in text
    assert "ada@example.org" not in text and "Lantern Realty" not in text
    assert "X-Frame-Options" not in page.headers
    assert "frame-ancestors 'self' https://chapter.example.org" in page.headers["Content-Security-Policy"]


def test_the_website_page_shows_the_public_directory_and_is_never_cached(folk):
    home = HomePage.objects.get()
    home.add_child(instance=DirectoryPage(title="Find a member", slug="find"))
    configure()
    with override_settings(WEBSITE=True):
        page = Client().get("/find/")
    assert page.status_code == 200
    text = page.content.decode()
    assert "Ada Quill" in text and "ada@example.org" not in text
    assert "private" in page.headers["Cache-Control"]
    configure(public=())
    with override_settings(WEBSITE=True):
        text = Client().get("/find/").content.decode()
    assert "open to members only" in text and "Ada Quill" not in text


# --- the API ---


def test_an_api_client_with_directory_access_reads_what_members_see(folk):
    owner = make_user("owner", "executive")
    _client, token = api_service.create_client(owner, name="Chapter site", access={"directory": "read"})
    auth = {"HTTP_AUTHORIZATION": f"Bearer {token}"}
    url = "/api/v1/directory/"
    assert Client().get(url, **auth).status_code == 404  # off
    configure()
    found = Client().get(url, {"q": "quill"}, **auth).json()
    assert found["count"] == 1
    assert [f["key"] for f in found["fields"]] == [c.path for c in service.columns(public=False)]
    assert found["results"][0]["email_addresses.email"] == "ada@example.org"
    _other, other_token = api_service.create_client(owner, name="People sync", access={"people": "read"})
    assert Client().get(url, HTTP_AUTHORIZATION=f"Bearer {other_token}").status_code == 403


# --- the setting screen ---


def _settings_url() -> str:
    return reverse("wagtailsettings:edit", args=["directory", "directorysettings", DirectorySettings.load().pk])


def test_the_executive_role_turns_the_directory_on_and_picks_fields(client):
    client.force_login(with_mfa(make_user("boss", "executive")))
    url = _settings_url()
    page = client.get(url).content.decode()
    assert 'value="email_addresses.email"' in page and 'value="addresses.line1"' not in page
    data = {"enabled": "on", "fields": ["name", "phones.number"], "public_fields": ["phones.number", "name"]}
    client.post(url, {**data, "public_fields": ["email_addresses.email"]})
    assert not DirectorySettings.load().enabled  # refused: a public field that is not shown
    assert client.post(url, {**data, "embed_sites": "https://chapter.example.org"}).status_code == 302
    config = DirectorySettings.load()
    assert (
        config.enabled
        and config.fields == ["name", "phones.number"]
        and config.origins == ["https://chapter.example.org"]
    )


def test_roles_without_the_right_cannot_change_the_directory(client):
    client.force_login(with_mfa(make_user("clerk", "membership")))
    client.post(_settings_url(), {"enabled": "on", "fields": ["name"]})
    assert not DirectorySettings.load().enabled
