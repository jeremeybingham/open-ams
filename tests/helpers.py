# SPDX-License-Identifier: AGPL-3.0-or-later
"""Helpers shared by test modules."""

from allauth.mfa.models import Authenticator


def with_mfa(user):
    """Give a staff login a second factor, so the staff MFA rule (D-0141) lets it through to the admin."""
    Authenticator.objects.create(user=user, type=Authenticator.Type.TOTP, data={"secret": "test"})
    return user


def starter_code_lists():
    """Put back the starter code lists of people.0002 (contact types, relationship roles) and memberships.0003
    (status labels and reasons) and memberships.0005 (checklist steps). A ``transaction=True``
    test runs after a flush that removes data-migration rows, so one that needs them calls this first."""
    import importlib

    from django.apps import apps

    importlib.import_module("open_ams.people.migrations.0002_starter_code_lists").add(apps, None)
    importlib.import_module("open_ams.memberships.migrations.0003_starter_lifecycle_lists").add(apps, None)
    importlib.import_module("open_ams.memberships.migrations.0005_starter_checklist_steps").add(apps, None)
