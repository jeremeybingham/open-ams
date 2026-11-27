# SPDX-License-Identifier: AGPL-3.0-or-later
"""The scaffold: settings come from the environment, PostgreSQL 18 or later, the layer can be switched on."""

import os
import subprocess
import sys

import pytest
from django.apps import apps
from django.core.management import call_command
from django.db import connection


def load_settings(env: dict[str, str]) -> subprocess.CompletedProcess:
    """Import the settings module in a fresh interpreter with only the given variables set."""
    clean = {key: value for key, value in os.environ.items() if key not in {"DATABASE_URL", "SECRET_KEY", "DEBUG"}}
    return subprocess.run(
        [sys.executable, "-c", "import open_ams.settings"],
        env={**clean, **env},
        capture_output=True,
        text=True,
        check=False,
    )


def test_database_url_is_required():
    result = load_settings({"DEBUG": "1"})
    assert result.returncode != 0
    assert "DATABASE_URL is required" in result.stderr


def test_secret_key_is_required_without_debug():
    result = load_settings({"DATABASE_URL": "postgres://u:p@localhost/db"})
    assert result.returncode != 0
    assert "SECRET_KEY is required" in result.stderr


def test_only_postgresql_is_accepted():
    result = load_settings({"DEBUG": "1", "DATABASE_URL": "sqlite:///x.db"})
    assert result.returncode != 0
    assert "must point at PostgreSQL" in result.stderr


def test_settings_load_from_environment():
    result = load_settings({"SECRET_KEY": "x" * 50, "DATABASE_URL": "postgres://u:p@localhost/db"})
    assert result.returncode == 0, result.stderr


def test_system_checks_pass():
    call_command("check")


def test_realtor_layer_is_installed_in_tests():
    assert apps.is_installed("open_ams_realtor")


@pytest.mark.django_db
def test_database_is_postgresql_18_or_later():
    assert connection.vendor == "postgresql"
    assert connection.pg_version >= 180000
