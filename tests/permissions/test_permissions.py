# SPDX-License-Identifier: AGPL-3.0-or-later
"""open_ams.permissions: action permissions, starter roles, the field policy and record scopes (D-0106, D-0101).

There are no domain modules yet, so these tests use Django's accounts as the catalogue source, in their own
catalogue and service.
"""

import pytest
from django.contrib.auth.models import Group, Permission
from django.db.models import F, Q

from open_ams import history, permissions
from open_ams.accounts.models import User
from open_ams.permissions import (
    SYNC_SUBJECT,
    Access,
    Actor,
    FieldRule,
    PermissionService,
    RuleError,
    Scope,
    StarterRole,
    api_client,
    broker,
    member,
    staff,
    sync_only,
)
from open_ams.permissions.checks import problems
from open_ams.permissions.models import Role, StarterRoleInstall
from open_ams.permissions.roles import install_starter_roles
from open_ams.reporting import Catalogue, Field, FieldType, Relation, Source

pytestmark = pytest.mark.django_db


def account_service() -> PermissionService:
    catalogue = Catalogue()
    catalogue.register(
        Source(
            key="accounts",
            model=User,
            label="Accounts",
            permission="accounts.view_user",
            fields=(
                Field("username", path="email"),
                Field("email_address", path="email"),
                Field("last_name"),
                Field("upper_name", label="Name", type=FieldType.TEXT, expression=lambda p: F(p + "email")),
                Field("birth_date", path="first_name", sensitive=True),  # stands in for a sensitive field
            ),
            relations=(Relation("groups", target="account_groups", many=True),),
        ),
        Source(
            key="account_groups",
            model=Group,
            label="Account groups",
            permission="auth.view_group",
            fields=(Field("name", personal=False),),
        ),
    )
    service = PermissionService(catalogue)
    service.register_rule(
        FieldRule(
            "accounts",
            "email_address",
            see={Actor.STAFF, Actor.MEMBER, Actor.SYNC},
            edit={Actor.STAFF, Actor.MEMBER, Actor.SYNC},
        ),
        sync_only("accounts", "last_name", see={Actor.STAFF, Actor.MEMBER, Actor.BROKER, Actor.SYNC}),
        FieldRule("accounts", "birth_date", see={Actor.STAFF, Actor.MEMBER}, edit={Actor.MEMBER}),
    )
    return service


def make_user(name: str, *perms: str, **extra) -> User:
    user = User.objects.create_user(f"{name}@example.org", password="a long passphrase here", **extra)
    for perm in perms:
        app_label, _, codename = perm.partition(".")
        user.user_permissions.add(Permission.objects.get(content_type__app_label=app_label, codename=codename))
    return User.objects.get(pk=user.pk)  # a fresh object: Django caches permissions


def role(name: str, *perms: str, scopes: tuple[str, ...] = ()) -> Group:
    group = Group.objects.create(name=name)
    for perm in perms:
        app_label, _, codename = perm.partition(".")
        group.permissions.add(Permission.objects.get(content_type__app_label=app_label, codename=codename))
    Role.objects.create(group=group, scopes=list(scopes))
    return group


# --- field rules ---


def test_edit_defaults_to_the_actors_of_see_that_edit_unruled_fields():
    rule = FieldRule("accounts", "username", see={Actor.STAFF, Actor.MEMBER})
    assert rule.edit == {Actor.STAFF}
    with pytest.raises(RuleError, match="must also see"):
        FieldRule("accounts", "username", see={Actor.STAFF}, edit={Actor.MEMBER})


def test_a_field_has_one_rule_unless_replaced():
    service = account_service()
    with pytest.raises(RuleError, match="has a rule already"):
        service.register_rule(FieldRule("accounts", "email_address"))
    service.register_rule(sync_only("accounts", "email_address", replace=True))
    assert service.can_edit(SYNC_SUBJECT, "accounts", "email_address")
    assert service.rules["accounts", "email_address"].edit == {Actor.SYNC}


def test_staff_see_a_field_with_the_catalogue_permissions_and_edit_it_with_the_change_permission():
    service = account_service()
    nobody = make_user("nobody")
    viewer = make_user("viewer", "accounts.view_user")
    editor = make_user("editor", "accounts.view_user", "accounts.change_user")
    assert service.field_access(staff(nobody), "accounts", "username") is Access.NONE
    assert service.field_access(staff(viewer), "accounts", "username") is Access.VIEW
    assert service.field_access(staff(editor), "accounts", "username") is Access.EDIT
    # computed fields and fields reached through a relation are never edited from here
    assert service.field_access(staff(editor), "accounts", "upper_name") is Access.VIEW
    assert service.field_access(staff(editor), "accounts", "groups.name") is Access.NONE  # needs auth.view_group
    superuser = User.objects.create_superuser("root@example.org", password="a long passphrase here")
    assert service.field_access(staff(superuser), "accounts", "groups.name") is Access.VIEW


def test_members_and_brokers_see_only_what_a_rule_gives_them():
    service = account_service()
    user = make_user("someone")
    assert service.field_access(member(user), "accounts", "username") is Access.NONE  # no rule: staff and sync
    assert service.field_access(member(user), "accounts", "email_address") is Access.EDIT
    assert service.field_access(broker(user), "accounts", "email_address") is Access.NONE
    assert service.field_access(broker(user), "accounts", "last_name") is Access.VIEW
    assert service.visible_paths(broker(user), "accounts", ["username", "last_name", "email_address"]) == ["last_name"]


def test_a_sync_only_field_is_changed_by_the_sync_alone():
    service = account_service()
    editor = make_user("editor", "accounts.view_user", "accounts.change_user")
    assert service.field_access(staff(editor), "accounts", "last_name") is Access.VIEW
    assert service.field_access(member(editor), "accounts", "last_name") is Access.VIEW
    assert service.field_access(SYNC_SUBJECT, "accounts", "last_name") is Access.EDIT


def test_sensitive_fields_are_off_until_switched_on_and_then_need_their_permission():
    service = account_service()
    plain = make_user("plain", "accounts.view_user", "accounts.change_user")
    trusted = make_user("trusted", "accounts.view_user", "permissions.view_sensitive")
    for subject in (staff(plain), staff(trusted), member(plain), SYNC_SUBJECT):
        assert service.field_access(subject, "accounts", "birth_date") is Access.NONE
    service.register_sensitive_switch(lambda resolved: True)
    assert service.field_access(staff(plain), "accounts", "birth_date") is Access.NONE
    assert service.field_access(staff(trusted), "accounts", "birth_date") is Access.VIEW
    assert service.field_access(member(plain), "accounts", "birth_date") is Access.EDIT  # their own data
    service.register_sensitive_switch(lambda resolved: resolved.field.key != "birth_date")
    assert service.field_access(staff(trusted), "accounts", "birth_date") is Access.NONE


def test_api_clients_act_with_their_token_permissions_never_as_a_user():
    service = account_service()
    reader = api_client("partner", permissions={"accounts.view_user"})
    assert service.field_access(reader, "accounts", "username") is Access.NONE  # no rule names API clients
    service.register_rule(FieldRule("accounts", "username", see={Actor.STAFF, Actor.API_CLIENT, Actor.SYNC}))
    assert service.field_access(reader, "accounts", "username") is Access.VIEW
    assert service.field_access(api_client("other"), "accounts", "username") is Access.NONE
    assert service.can(reader, "accounts.view_user") and not service.can(reader, "accounts.change_user")


# --- actions ---


def test_actions_follow_the_roles_and_members_hold_none():
    service = account_service()
    user = make_user("someone")
    user.groups.add(role("Office", "accounts.view_user"))
    user = User.objects.get(pk=user.pk)
    assert service.can(staff(user), "accounts.view_user")
    assert not service.can(staff(user), "accounts.delete_user")
    assert not service.can(member(user), "accounts.view_user")
    assert service.can(SYNC_SUBJECT, "accounts.delete_user")
    user.is_active = False
    assert not service.can(staff(user), "accounts.view_user")


# --- record scopes ---


def scoped_service() -> PermissionService:
    service = account_service()
    service.register_scope(
        Scope("own_account", "accounts", "My own account", lambda s: Q(pk=s.user.pk), actors=frozenset({Actor.MEMBER})),
        Scope("staff_accounts", "accounts", "Staff accounts", lambda s: Q(is_staff=True)),
        Scope("a_accounts", "accounts", "Accounts starting with a", lambda s: Q(email__startswith="a")),
        Scope("named_groups", "account_groups", "Some groups", lambda s: Q(name__startswith="x")),
    )
    return service


def names(queryset) -> list[str]:
    return sorted(email.split("@")[0] for email in queryset.values_list("email", flat=True))


def test_members_see_their_own_record_and_brokers_with_no_scope_see_none():
    service = scoped_service()
    alice = make_user("alice")
    make_user("bob")
    assert names(service.scoped(member(alice), "accounts")) == ["alice"]
    assert names(service.scoped(broker(alice), "accounts")) == []


def test_staff_roles_see_every_row_unless_each_role_carries_a_scope_on_the_source():
    service = scoped_service()
    make_user("alice")
    make_user("bob", is_staff=True)
    make_user("carol")
    user = make_user("dan")
    assert names(service.scoped(staff(user), "accounts")) == ["alice", "bob", "carol", "dan"]  # no roles
    user.groups.add(role("Staff desk", "accounts.view_user", scopes=("staff_accounts", "named_groups")))
    assert names(service.scoped(staff(user), "accounts")) == ["bob"]
    user.groups.add(role("A desk", "accounts.view_user", scopes=("a_accounts",)))
    assert names(service.scoped(staff(user), "accounts")) == ["alice", "bob"]  # roles add up
    user.groups.add(role("Groups only", "auth.view_group", scopes=("named_groups",)))
    assert names(service.scoped(staff(user), "accounts")) == ["alice", "bob", "carol", "dan"]  # unscoped on accounts


def test_a_role_naming_an_unregistered_scope_sees_nothing():
    service = scoped_service()
    user = make_user("dan")
    user.groups.add(role("Layer desk", "accounts.view_user", scopes=("gone_scope",)))
    assert names(service.scoped(staff(user), "accounts")) == []
    user.is_active = False
    assert names(service.scoped(staff(user), "accounts")) == []


def test_api_clients_see_their_scopes_or_everything_and_the_sync_everything():
    service = scoped_service()
    make_user("alice")
    make_user("bob", is_staff=True)
    assert names(service.scoped(api_client("x", scopes=["staff_accounts"]), "accounts")) == ["bob"]
    assert names(service.scoped(api_client("x", scopes=[]), "accounts")) == []
    assert names(service.scoped(api_client("x"), "accounts")) == ["alice", "bob"]
    assert names(service.scoped(SYNC_SUBJECT, "accounts")) == ["alice", "bob"]
    assert names(service.scoped(SYNC_SUBJECT, "accounts", User.objects.filter(is_staff=True))) == ["bob"]


def test_a_scope_key_is_registered_once():
    service = scoped_service()
    with pytest.raises(RuleError, match="twice"):
        service.register_scope(Scope("own_account", "accounts", "Again", lambda s: Q()))


# --- the system check ---


def test_the_check_finds_unknown_permissions_fields_and_sources():
    service = account_service()
    service.catalogue.register(Source(key="bad", model=User, label="Bad", permission="auth.fly_user"))
    service.register_rule(FieldRule("accounts", "nothing"), FieldRule("accounts", "username", edit_permission="x.y"))
    service.register_scope(Scope("lost", "no_source", "Lost", lambda s: Q()))
    service.register_starter_role(StarterRole("desk", "Desk"))
    service.grant("desk", "accounts.view_user", "accounts.teleport_user")
    found = problems(service)
    assert "catalogue source 'bad' names an unknown permission 'auth.fly_user'" in found
    assert "field rule accounts.nothing: Source 'accounts' has no field 'nothing'" in found
    assert "field rule accounts.username names an unknown permission 'x.y'" in found
    assert "scope 'lost': No source 'no_source'" in found
    assert "starter role 'desk' is granted an unknown permission 'accounts.teleport_user'" in found
    assert len(found) == 5


def test_the_registered_permissions_pass_their_system_check():
    assert problems(permissions.service) == []


def test_grants_go_to_registered_starter_roles_only():
    with pytest.raises(RuleError, match="No starter role"):
        account_service().grant("nobody", "accounts.view_user")


# --- starter roles ---


def test_migrate_installs_the_starter_roles():
    starters = dict(Role.objects.exclude(starter="").values_list("starter", "group__name"))
    assert starters == {
        "executive": "Executive",
        "membership": "Membership",
        "accounting": "Accounting",
        "education": "Education",
        "read_only": "Read-only",
        "website_editor": "Website editor",
    }
    executive = Group.objects.get(role__starter="executive")
    assert set(executive.permissions.values_list("codename", flat=True)) >= {"view_sensitive", "manage_roles"}


def test_starter_roles_are_created_once_and_later_grants_added_once():
    service = account_service()
    service.register_starter_role(StarterRole("desk", "Front desk", "Answers the phone."))
    service.grant("desk", "accounts.view_user", "auth.view_nothing")  # not in the database (yet): left for later
    assert install_starter_roles(service) == ["created role desk", "granted desk: accounts.view_user"]
    desk = Group.objects.get(name="Front desk")
    assert desk.role.description == "Answers the phone." and desk.role.starter == "desk"
    assert install_starter_roles(service) == []

    desk.permissions.clear()  # the association takes a permission away
    service.grant("desk", "accounts.change_user")  # a later release grants another
    assert install_starter_roles(service) == ["granted desk: accounts.change_user"]
    assert list(desk.permissions.values_list("codename", flat=True)) == ["change_user"]

    desk.delete()  # the association deletes the role: it is not brought back
    service.grant("desk", "accounts.delete_user")
    install_starter_roles(service)
    assert not Group.objects.filter(name="Front desk").exists()
    assert "accounts.delete_user" in StarterRoleInstall.objects.get(key="desk").granted


def test_a_starter_role_adopts_a_group_of_the_same_name():
    Group.objects.create(name="Front desk")
    service = account_service()
    service.register_starter_role(StarterRole("desk", "Front desk"))
    install_starter_roles(service)
    assert Group.objects.filter(name="Front desk").count() == 1
    assert Group.objects.get(name="Front desk").role.starter == "desk"


def test_changes_to_roles_and_their_permissions_are_recorded():
    group = role("Desk", "accounts.view_user")
    group.role.scopes = ["staff_accounts"]
    group.role.save()
    assert [e.pgh_label for e in history.events_for(group.role)] == ["update", "insert"]
    from open_ams.history.models import TrackedGroup, TrackedGroupPermission

    assert history.events_for(TrackedGroup(pk=group.pk)).count() == 1
    assert TrackedGroupPermission.pgh_event_model.objects.filter(group_id=group.pk).count() == 1
