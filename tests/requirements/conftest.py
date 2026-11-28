# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fixtures shared by the requirements tests. Names are invented."""

import pytest
from django.test import override_settings

from open_ams.memberships.models import MembershipType
from open_ams.people.models import Organization
from open_ams.requirements.models import EvidenceKind


@pytest.fixture
def here():
    association = Organization.objects.create(name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION)
    with override_settings(ASSOCIATION_UUID=association.uuid):
        yield association


@pytest.fixture
def regular() -> MembershipType:
    return MembershipType.objects.create(code="regular", label="Regular")


@pytest.fixture
def emeritus() -> MembershipType:
    return MembershipType.objects.create(code="emeritus", label="Emeritus")


@pytest.fixture
def ce() -> EvidenceKind:
    return EvidenceKind.objects.get(code="continuing_education")
