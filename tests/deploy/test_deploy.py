# SPDX-License-Identifier: AGPL-3.0-or-later
"""The container image's web settings and the Compose files (D-0023, D-0094, D-0144)."""

import importlib
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import yaml

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = ROOT / "deploy" / "compose"


def gunicorn_conf(monkeypatch, tmp_path):
    monkeypatch.setenv("PROMETHEUS_MULTIPROC_DIR", str(tmp_path / "prometheus"))
    import open_ams.gunicorn_conf as conf

    return importlib.reload(conf)


def test_gunicorn_starts_with_an_empty_metrics_directory(monkeypatch, tmp_path):
    conf = gunicorn_conf(monkeypatch, tmp_path)
    directory = tmp_path / "prometheus"
    directory.mkdir()
    (directory / "counter_123.db").write_bytes(b"left from the last run")
    conf.on_starting(server=None)
    assert directory.is_dir()
    assert not list(directory.iterdir())


def test_a_dead_worker_is_marked_in_the_metrics_directory(monkeypatch, tmp_path):
    conf = gunicorn_conf(monkeypatch, tmp_path)
    directory = tmp_path / "prometheus"
    directory.mkdir()
    (directory / "gauge_livesum_4242.db").write_bytes(b"")
    conf.child_exit(server=None, worker=SimpleNamespace(pid=4242))
    assert not (directory / "gauge_livesum_4242.db").exists()


def test_gunicorn_uses_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("WEB_CONCURRENCY", "5")
    monkeypatch.setenv("OPEN_AMS_WEB_PORT", "9000")
    conf = gunicorn_conf(monkeypatch, tmp_path)
    assert conf.workers == 5
    assert conf.bind == "0.0.0.0:9000"
    assert conf.accesslog is None  # the app writes its own access line, without paths


def test_static_names_carry_a_hash_only_when_collected():
    env = {key: value for key, value in os.environ.items() if key != "STATIC_ROOT"}
    code = "from django.conf import settings; print(settings.STORAGES['staticfiles']['BACKEND'])"
    plain = subprocess.run(
        [sys.executable, "-c", f"import django; django.setup(); {code}"],
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )
    collected = subprocess.run(
        [sys.executable, "-c", f"import django; django.setup(); {code}"],
        env={**env, "STATIC_ROOT": "/tmp/static"},
        text=True,
        capture_output=True,
        check=True,
    )
    assert plain.stdout.strip() == "django.contrib.staticfiles.storage.StaticFilesStorage"
    assert collected.stdout.strip() == "whitenoise.storage.CompressedManifestStaticFilesStorage"


def test_compose_runs_migrations_before_web_and_worker():
    services = yaml.safe_load((COMPOSE / "compose.yaml").read_text())["services"]
    assert set(services) == {"db", "migrate", "web", "worker", "caddy"}
    for name in ("web", "worker"):
        assert services[name]["depends_on"]["migrate"]["condition"] == "service_completed_successfully"
    assert "/readyz" in " ".join(services["web"]["healthcheck"]["test"])
    for name in ("migrate", "web", "worker"):
        assert services[name]["read_only"] is True
        assert services[name]["cap_drop"] == ["ALL"]


def test_the_example_settings_name_every_required_value():
    lines = [line.split("#")[0].strip() for line in (COMPOSE / "env.example").read_text().splitlines()]
    names = {line.split("=")[0] for line in lines if "=" in line}
    assert {"POSTGRES_PASSWORD", "SECRET_KEY", "ALLOWED_HOSTS", "OPEN_AMS_DOMAIN", "OPEN_AMS_BASE_URL"} <= names
