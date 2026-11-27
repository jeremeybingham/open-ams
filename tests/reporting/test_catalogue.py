# SPDX-License-Identifier: AGPL-3.0-or-later
"""open_ams.reporting: the catalogue of sources, fields and relations (D-0070, D-0101, D-0131).

There are no domain modules yet, so these tests register sources on Django's account models in their own catalogue.
"""

import pytest
from django.contrib.auth.models import Group
from django.core import checks
from django.db.models import F
from django.db.models.functions import ExtractYear

from open_ams import reporting
from open_ams.accounts.models import User
from open_ams.reporting import Catalogue, CatalogueError, Field, FieldType, Relation, Source
from open_ams.reporting.checks import check_field, problems


def account_catalogue() -> Catalogue:
    catalogue = Catalogue()
    catalogue.register(
        Source(
            key="accounts",
            model=User,
            label="Accounts",
            permission="accounts.view_user",
            fields=(
                Field("username", path="email", former_keys=("login",)),
                Field("email_address", path="email"),
                Field("is_staff", groupable=True, personal=False),
                Field("joined", path="date_joined"),
                Field(
                    "joined_year",
                    label="Year joined",
                    type=FieldType.INTEGER,
                    expression=lambda p: ExtractYear(F(p + "date_joined")),
                    groupable=True,
                    summable=True,
                    personal=False,
                ),
                Field("birth_date", path="first_name", sensitive=True),  # stands in for a sensitive field
            ),
            relations=(Relation("groups", target="account_groups", many=True),),
        ),
        Source(
            key="account_groups",
            model="auth.Group",
            label="Account groups",
            permission="auth.view_group",
            fields=(Field("name", groupable=True, personal=False, permission="auth.view_permission"),),
            relations=(Relation("members", target="accounts", path="user", many=True),),
        ),
    )
    return catalogue


def test_a_field_resolves_with_its_type_and_label_taken_from_the_model():
    resolved = account_catalogue().resolve("accounts", "email_address")
    assert resolved.type == FieldType.TEXT
    assert str(resolved.label) == "email address"
    assert resolved.lookup == "email"
    assert resolved.permissions == {"accounts.view_user"}
    assert resolved.personal and not resolved.sensitive and not resolved.many


def test_a_path_across_a_relation_collects_every_permission_on_the_way():
    resolved = account_catalogue().resolve("accounts", "groups.name")
    assert resolved.lookup == "groups__name"
    assert resolved.permissions == {"accounts.view_user", "auth.view_group", "auth.view_permission"}
    assert resolved.many
    assert [s.key for s in resolved.sources] == ["accounts", "account_groups"]


def test_a_former_key_resolves_to_the_current_field():
    resolved = account_catalogue().resolve("accounts", "login")
    assert resolved.field.key == "username"
    assert resolved.path == "username"


def test_fields_are_personal_unless_declared_otherwise_and_sensitive_ones_always_are():
    catalogue = account_catalogue()
    assert catalogue.resolve("accounts", "username").personal
    assert not catalogue.resolve("accounts", "is_staff").personal
    assert catalogue.resolve("accounts", "birth_date").sensitive
    with pytest.raises(CatalogueError, match="sensitive"):
        Field("gender", sensitive=True, personal=False)


@pytest.mark.django_db
def test_values_and_computed_fields_work_in_filters_and_grouping():
    group = Group.objects.create(name="Board")
    for name, staff in (("a1", True), ("a2", True), ("a3", False)):
        User.objects.create_user(f"{name}@example.org", is_staff=staff).groups.add(group)
    catalogue = account_catalogue()
    staff = catalogue.resolve("accounts", "is_staff")
    year = catalogue.resolve("accounts", "joined_year")
    rows = (
        User.objects.annotate(staff=staff.expression(), year=year.expression())
        .filter(staff=True)
        .values_list("year", flat=True)
    )
    assert len(rows) == 2
    # The same computed field reached through a relation gets the relation's prefix.
    through = catalogue.resolve("account_groups", "members.joined_year")
    assert Group.objects.annotate(year=through.expression()).filter(year__gte=2000).count() == 3


@pytest.mark.django_db
@pytest.mark.parametrize("path", account_catalogue().paths("accounts", depth=1))
def test_every_field_filters_groups_sums_and_exports(path):
    check_field(account_catalogue(), "accounts", path)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("source", "path"),
    [(s.key, p) for s in reporting.catalogue.sources() for p in reporting.catalogue.paths(s.key, depth=1)],
)
def test_every_registered_field_filters_groups_sums_and_exports(source, path):
    """The generated test for the application's own catalogue: one case per field (D-0070)."""
    check_field(reporting.catalogue, source, path)


def test_the_registered_catalogue_passes_its_system_check():
    assert [m for m in checks.run_checks() if m.id == "reporting.E001"] == []


def test_a_layer_extends_a_source_without_replacing_it():
    catalogue = account_catalogue()
    catalogue.extend("accounts", fields=(Field("last_name", personal=True),))
    assert catalogue.resolve("accounts", "last_name").lookup == "last_name"
    assert catalogue.resolve("accounts", "username").lookup == "email"
    assert catalogue.source("accounts").permission == "accounts.view_user"


@pytest.mark.parametrize(
    ("make", "match"),
    [
        (lambda: Field("Last Name"), "lower-case"),
        (lambda: Field("x", path="a", expression=lambda p: F(p + "a"), type=FieldType.TEXT, label="X"), "both"),
        (lambda: Field("x", expression=lambda p: F(p + "a")), "needs a type"),
        (lambda: Field("x", type=FieldType.TEXT, summable=True), "cannot be summed"),
        (lambda: Source("s", User, "S", fields=(Field("a"), Field("b", former_keys=("a",)))), "twice"),
    ],
)
def test_bad_declarations_are_refused(make, match):
    with pytest.raises(CatalogueError, match=match):
        make()


def test_a_source_key_is_registered_once():
    catalogue = account_catalogue()
    with pytest.raises(CatalogueError, match="registered twice"):
        catalogue.register(Source("accounts", User, "Again"))


def test_unknown_paths_are_refused():
    catalogue = account_catalogue()
    with pytest.raises(CatalogueError, match="no relation"):
        catalogue.resolve("accounts", "office.name")
    with pytest.raises(CatalogueError, match="no field"):
        catalogue.resolve("accounts", "groups.colour")
    with pytest.raises(CatalogueError, match="No source"):
        catalogue.resolve("invoices", "total")


def test_the_check_finds_broken_registrations():
    catalogue = Catalogue()
    catalogue.register(
        Source(
            "broken",
            "accounts.User",
            "Broken",
            fields=(Field("nope"), Field("email", summable=True)),
            relations=(
                Relation("lost", target="missing"),
                Relation("wrong", target="accounts", path="groups"),
                Relation("not_a_link", target="accounts", path="email"),
            ),
        ),
        Source("accounts", User, "Accounts"),
        Source("ghost", "auth.Nothing", "Ghost"),
    )
    found = problems(catalogue)
    assert any("broken.nope" in p for p in found)
    assert any("broken.email" in p and "summed" in p for p in found)
    assert any("no target source 'missing'" in p for p in found)
    assert any("broken.wrong" in p and "Group" in p for p in found)
    assert any("broken.not_a_link" in p for p in found)
    assert any("no model 'auth.Nothing'" in p for p in found)
    assert len(found) == 6
