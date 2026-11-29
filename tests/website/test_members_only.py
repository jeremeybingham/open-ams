# SPDX-License-Identifier: AGPL-3.0-or-later
"""Members-only pages and the website editor role (#130). Names are invented."""

import datetime

import pytest
from django.contrib.auth.models import Group as Role
from django.core.exceptions import ValidationError
from django.test import Client, override_settings
from django.urls import reverse
from wagtail.models import GroupPagePermission, Page, PageViewRestriction
from wagtail.rich_text import RichText

from open_ams.accounts.models import User
from open_ams.groups.models import Group, GroupMembership, GroupType, Position
from open_ams.memberships.models import Membership, MembershipType, Status
from open_ams.people.models import Organization, Person
from open_ams.website.models import ContentPage, HomePage, MembersOnly, SectionPage
from open_ams.website.roles import install_website_rights
from tests.helpers import with_mfa

pytestmark = pytest.mark.django_db

D = datetime.date
TEXT = ("rich_text", RichText("<p>The lighthouse keepers' rota.</p>"))


@pytest.fixture
def here():
    association = Organization.objects.create(name="Harbour Keepers Association", kind=Organization.Kind.ASSOCIATION)
    with override_settings(ASSOCIATION_UUID=association.uuid, ASSOCIATION_TIME_ZONE="UTC"):
        yield association


@pytest.fixture
def regular() -> MembershipType:
    return MembershipType.objects.create(code="regular", label="Regular")


@pytest.fixture
def affiliate() -> MembershipType:
    return MembershipType.objects.create(code="affiliate", label="Affiliate")


@pytest.fixture
def board() -> Group:
    return Group.objects.create(name="Lamp Board", type=GroupType.objects.get(code="board"), visibility="members")


@pytest.fixture
def area(here) -> SectionPage:
    """A members-only section with one page below it, and a public page beside it."""
    home = HomePage.objects.get()
    section = home.add_child(instance=SectionPage(title="Keepers area", slug="keepers", intro="For keepers."))
    section.add_child(instance=ContentPage(title="Rota", slug="rota", body=[TEXT]))
    home.add_child(instance=ContentPage(title="Visiting", slug="visiting", body=[TEXT]))
    return section


def person(name: str) -> Person:
    user = User.objects.create_user(f"{name}@example.org", password="a long passphrase here")
    return Person.objects.create(given_name=name.title(), family_name="Wick", account=user)


def holding(mtype, who, status=Status.ACTIVE) -> Membership:
    return Membership.objects.create(type=mtype, person=who, joined_on=D(2025, 1, 1), status=status)


def signed_in(who: Person) -> Client:
    client = Client()
    client.force_login(who.account)
    return client


def get(client, path: str):
    with override_settings(WEBSITE=True):
        return client.get(path)


def rule(page, types=(), groups=()) -> MembersOnly:
    made = MembersOnly.objects.create(page=page)
    made.membership_types.set(types)
    made.groups.set(groups)
    return made


# --- who is admitted ---


def test_a_visitor_not_signed_in_is_sent_to_sign_in_and_back(client, area, regular):
    rule(area, types=[regular])
    response = get(client, "/keepers/rota/")
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("account_login")) and "next=/keepers/rota/" in response["Location"]


def test_a_member_of_a_chosen_type_sees_the_page_and_those_below_it(area, regular):
    rule(area, types=[regular])
    ada = person("ada")
    holding(regular, ada)
    client = signed_in(ada)
    for path in ("/keepers/", "/keepers/rota/"):
        response = get(client, path)
        assert response.status_code == 200
        assert "private" in response["Cache-Control"]


def test_a_member_of_another_type_gets_the_friendly_page(area, regular, affiliate):
    rule(area, types=[regular])
    bea = person("bea")
    holding(affiliate, bea)
    response = get(signed_in(bea), "/keepers/rota/")
    assert response.status_code == 403
    body = response.content.decode()
    assert "This page is for members" in body and "Regular" in body and "Rota" in body
    assert reverse("memberships_portal:apply_list") in body and reverse("portal:home") in body
    assert "no-store" in response["Cache-Control"] and "private" in response["Cache-Control"]
    assert "keepers' rota" not in body


@pytest.mark.parametrize("status", [Status.SUSPENDED, Status.LAPSED])
def test_a_membership_not_held_today_does_not_admit(area, regular, status):
    rule(area, types=[regular])
    cy = person("cy")
    holding(regular, cy, status=status)
    assert get(signed_in(cy), "/keepers/").status_code == 403


def test_a_membership_with_another_association_does_not_admit(area, regular):
    rule(area)
    other = Organization.objects.create(name="Inland Association", kind=Organization.Kind.ASSOCIATION)
    dee = person("dee")
    Membership.objects.create(type=regular, person=dee, joined_on=D(2025, 1, 1), association=other)
    assert get(signed_in(dee), "/keepers/").status_code == 403


def test_with_no_type_or_group_any_current_member_is_admitted(area, regular, affiliate):
    rule(area)
    eve, fay = person("eve"), person("fay")
    holding(affiliate, eve)
    assert get(signed_in(eve), "/keepers/").status_code == 200
    response = get(signed_in(fay), "/keepers/")
    assert response.status_code == 403 and "current members of the association" in response.content.decode()


def test_serving_in_a_chosen_group_admits_without_a_membership(area, regular, board):
    rule(area, types=[regular], groups=[board])
    gus, hal = person("gus"), person("hal")
    chair = Position.objects.get(code="chair")
    GroupMembership.objects.create(group=board, person=gus, position=chair, start_date=D(2025, 1, 1))
    GroupMembership.objects.create(
        group=board, person=hal, position=chair, start_date=D(2020, 1, 1), end_date=D(2021, 1, 1)
    )
    assert get(signed_in(gus), "/keepers/").status_code == 200
    refused = get(signed_in(hal), "/keepers/")
    assert refused.status_code == 403 and "Lamp Board" in refused.content.decode()


def test_a_hidden_group_is_not_named_on_the_friendly_page(area):
    hidden = Group.objects.create(name="Secret Lamp Panel", type=GroupType.objects.get(code="board"))
    rule(area, groups=[hidden])
    body = get(signed_in(person("ida")), "/keepers/").content.decode()
    assert "Secret Lamp Panel" not in body and "some of the association" in body


def test_a_page_under_two_rules_needs_both(area, regular, affiliate):
    rule(area, types=[regular])
    rule(ContentPage.objects.get(slug="rota"), types=[affiliate])
    jo = person("jo")
    holding(regular, jo)
    client = signed_in(jo)
    assert get(client, "/keepers/").status_code == 200
    assert get(client, "/keepers/rota/").status_code == 403


def test_a_staff_role_alone_does_not_admit(area, regular):
    rule(area, types=[regular])
    staffer = User.objects.create_user("kit@example.org", password="a long passphrase here", is_staff=True)
    staffer.groups.add(Role.objects.get(role__starter="executive"))
    client = Client()
    client.force_login(with_mfa(staffer))
    assert get(client, "/keepers/").status_code == 403


# --- the rule and its Wagtail restriction ---


def test_the_rule_stands_on_a_login_restriction_and_takes_it_away_with_it(area):
    made = rule(area)
    assert made.restriction.page_id == area.pk and made.restriction.restriction_type == PageViewRestriction.LOGIN
    made.delete()
    assert not PageViewRestriction.objects.filter(page=area).exists()
    rule(area)
    MembersOnly.objects.all().delete()  # a bulk delete too
    assert not PageViewRestriction.objects.exists()


def test_making_the_page_public_in_the_explorer_removes_the_rule(area):
    made = rule(area)
    made.restriction.delete()
    assert not MembersOnly.objects.exists()


def test_a_page_with_a_privacy_setting_of_its_own_is_refused(area):
    PageViewRestriction.objects.create(page=area, restriction_type=PageViewRestriction.PASSWORD, password="lamp")
    with pytest.raises(ValidationError) as error:
        MembersOnly(page=area).full_clean()
    assert "page" in error.value.message_dict
    with pytest.raises(ValidationError):
        MembersOnly(page=Page.objects.get(depth=1)).full_clean()


def test_members_only_pages_are_out_of_the_sitemap_and_others_searches(area, regular):
    rule(area, types=[regular])
    with override_settings(WEBSITE=True, WAGTAILADMIN_BASE_URL="https://www.example.org"):
        sitemap = Client().get("/sitemap.xml").content.decode()
    assert "/keepers/" not in sitemap and "/visiting/" in sitemap
    lin, mo = person("lin"), person("mo")
    holding(regular, lin)
    with override_settings(WEBSITE=True):
        found = signed_in(lin).get("/search/?q=rota").content.decode()
        hidden = signed_in(mo).get("/search/?q=rota").content.decode()
    assert "/keepers/rota/" in found
    assert "/keepers/rota/" not in hidden


# --- the staff screen and the website editor ---


def staff_client(*starters: str) -> tuple[Client, User]:
    user = User.objects.create_user("nell@example.org", password="a long passphrase here", is_staff=True)
    for starter in starters:
        user.groups.add(Role.objects.get(role__starter=starter))
    client = Client(enforce_csrf_checks=True)
    client.force_login(with_mfa(user))
    return client, User.objects.get(pk=user.pk)


def test_the_website_editor_holds_page_rights_and_no_member_data():
    editor = Role.objects.get(role__starter="website_editor")
    codenames = set(editor.permissions.values_list("content_type__app_label", "codename"))
    assert ("wagtailadmin", "access_admin") in codenames
    assert ("website", "add_membersonly") in codenames and ("wagtailredirects", "add_redirect") in codenames
    assert not {app for app, _ in codenames} & {"people", "memberships", "groups", "requirements", "documents"}
    rights = set(
        GroupPagePermission.objects.filter(group=editor, page__depth=1).values_list("permission__codename", flat=True)
    )
    assert rights == {"add_page", "change_page", "publish_page", "lock_page", "unlock_page"}


def test_page_rights_are_installed_once_and_not_put_back(here):
    executive = Role.objects.get(role__starter="executive")
    GroupPagePermission.objects.filter(group=executive, permission__codename="publish_page").delete()
    assert install_website_rights() == []
    assert not GroupPagePermission.objects.filter(group=executive, permission__codename="publish_page").exists()


def test_a_website_editor_cannot_open_a_member_record(here, regular):
    ada = person("ada")
    holding(regular, ada)
    client, _user = staff_client("website_editor")
    assert client.get(reverse("wagtailadmin_home")).status_code == 200
    for name, args in (("open_ams_people:member", [ada.pk]), ("open_ams_people:list", [])):
        response = client.get(reverse(name, args=args))
        assert response.status_code in (302, 403)
        assert b"Ada" not in response.content


def test_a_website_editor_makes_a_page_members_only_on_the_staff_screen(area, regular):
    client, _user = staff_client("website_editor")
    form = client.get(reverse("website-members-only:add"))
    assert form.status_code == 200
    token = form.cookies["csrftoken"].value
    response = client.post(
        reverse("website-members-only:add"),
        {"page": area.pk, "membership_types": [regular.pk], "csrfmiddlewaretoken": token},
    )
    assert response.status_code == 302
    made = MembersOnly.objects.get()
    assert made.page_id == area.pk and list(made.membership_types.all()) == [regular]
    assert PageViewRestriction.objects.filter(page=area).count() == 1


def test_a_website_editor_can_edit_and_publish_pages(area):
    _client, user = staff_client("website_editor")
    permissions = area.permissions_for_user(user)
    assert permissions.can_edit() and permissions.can_publish()
