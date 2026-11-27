# SPDX-License-Identifier: AGPL-3.0-or-later
"""open_ams.core: custom field definitions, validation and access (D-0026, D-0106)."""

import datetime

import pytest
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from open_ams.accounts.models import User
from open_ams.core import custom_field_access, validate_custom
from open_ams.core.models import CustomFieldDefinition
from open_ams.people.models import Organization, Person
from open_ams.permissions import SYNC_SUBJECT, Access, member, staff

pytestmark = pytest.mark.django_db


def define(key: str, type: str = "text", model=Person, **extra) -> CustomFieldDefinition:
    definition = CustomFieldDefinition(
        record_kind=ContentType.objects.get_for_model(model), key=key, label=key.title(), type=type, **extra
    )
    definition.full_clean()
    definition.save()
    return definition


def test_values_are_checked_and_cleaned_by_type():
    define("nickname")
    define("shoe_size", "number")
    define("licensed_on", "date")
    define("tshirt", "choice", choices=["S", "M", "L"])
    define("volunteer", "boolean")
    cleaned = validate_custom(
        Person,
        {
            "nickname": "Ace",
            "shoe_size": "42",
            "licensed_on": datetime.date(2020, 5, 1),
            "tshirt": "M",
            "volunteer": True,
        },
    )
    assert cleaned == {
        "nickname": "Ace",
        "shoe_size": 42,
        "licensed_on": "2020-05-01",
        "tshirt": "M",
        "volunteer": True,
    }
    assert validate_custom(Person, {"shoe_size": 9.5}) == {"shoe_size": 9.5}


@pytest.mark.parametrize(
    ("type", "extra", "value"),
    [
        ("text", {}, 5),
        ("number", {}, "lots"),
        ("number", {}, True),
        ("number", {}, "NaN"),
        ("date", {}, "1 May 2020"),
        ("choice", {"choices": ["S", "M"]}, "XL"),
        ("boolean", {}, "yes"),
    ],
)
def test_a_wrong_value_is_refused(type, extra, value):
    define("field", type, **extra)
    with pytest.raises(ValidationError, match="field:"):
        validate_custom(Person, {"field": value})


def test_unknown_keys_and_missing_required_values_are_refused_and_empty_values_dropped():
    define("nickname", required=True)
    define("notes")
    with pytest.raises(ValidationError) as error:
        validate_custom(Person, {"colour": "red"})
    assert error.value.message_dict["custom"] == [
        "colour: There is no custom field with this key.",
        "nickname: This field is required.",
    ]
    assert validate_custom(Person, {"nickname": "Ace", "notes": ""}) == {"nickname": "Ace"}


def test_definitions_belong_to_one_kind_of_record():
    define("nickname", model=Organization)
    with pytest.raises(ValidationError, match="no custom field"):
        validate_custom(Person, {"nickname": "Ace"})
    assert validate_custom(Organization, {"nickname": "Ace"}) == {"nickname": "Ace"}


def test_inactive_fields_keep_their_values_unchecked():
    define("shoe_size", "number", required=True, active=False)
    assert validate_custom(Person, {"shoe_size": "big"}) == {"shoe_size": "big"}
    assert validate_custom(Person, {}) == {}


def test_full_clean_validates_custom_values_on_the_record():
    define("shoe_size", "number")
    person = Person(family_name="Rivera", custom={"shoe_size": "x"})
    with pytest.raises(ValidationError, match="shoe_size"):
        person.full_clean()
    person.custom = {"shoe_size": "41"}
    person.full_clean()
    assert person.custom == {"shoe_size": 41}


def test_definitions_are_checked():
    with pytest.raises(ValidationError, match="at least one choice"):
        define("tshirt", "choice")
    with pytest.raises(ValidationError, match="Only a choice field"):
        define("nickname", choices=["a"])
    with pytest.raises(ValidationError, match="must also see it"):
        define("nickname", see=["staff"], edit=["member"])
    with pytest.raises(ValidationError, match="must also see it"):
        define("nickname", edit=["member"])  # nobody named in see: staff and the sync see it
    define("nickname")
    with pytest.raises(IntegrityError):
        CustomFieldDefinition.objects.create(
            record_kind=ContentType.objects.get_for_model(Person), key="nickname", label="Again"
        )


def user_with(*perms: str) -> User:
    user = User.objects.create_user(f"user{User.objects.count()}@example.org", password="a long passphrase here")
    for perm in perms:
        app_label, _, codename = perm.partition(".")
        user.user_permissions.add(Permission.objects.get(content_type__app_label=app_label, codename=codename))
    return User.objects.get(pk=user.pk)


def test_custom_field_access_goes_through_the_permission_service():
    hidden = define("notes")
    shared = define("nickname", see=["staff", "member", "sync"], edit=["staff", "member"])
    viewer = user_with("people.view_person")
    editor = user_with("people.view_person", "people.change_person")
    assert custom_field_access(staff(viewer), hidden) is Access.VIEW
    assert custom_field_access(staff(editor), hidden) is Access.EDIT
    assert custom_field_access(staff(user_with()), hidden) is Access.NONE
    assert custom_field_access(member(viewer), hidden) is Access.NONE
    assert custom_field_access(member(viewer), shared) is Access.EDIT
    assert custom_field_access(SYNC_SUBJECT, shared) is Access.VIEW
