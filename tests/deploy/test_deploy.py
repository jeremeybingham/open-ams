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
    assert set(services) == {"db", "migrate", "web", "worker", "caddy", "backup", "restore", "mailpit"}
    for name in ("web", "worker"):
        assert services[name]["depends_on"]["migrate"]["condition"] == "service_completed_successfully"
    assert "/readyz" in " ".join(services["web"]["healthcheck"]["test"])
    for name in ("migrate", "web", "worker", "backup", "restore", "mailpit"):
        assert services[name]["read_only"] is True
        assert services[name]["cap_drop"] == ["ALL"]


def test_the_app_trusts_one_proxy_for_client_addresses():
    # Regression (#31): without it every member shared Caddy's address for the login rate limits.
    services = yaml.safe_load((COMPOSE / "compose.yaml").read_text())["services"]
    for name in ("web", "worker", "migrate"):
        assert services[name]["environment"]["OPEN_AMS_TRUSTED_PROXY_COUNT"] == "${OPEN_AMS_TRUSTED_PROXY_COUNT:-1}"


def test_backups_read_media_and_only_a_restore_writes_it():
    """D-0146: the nightly service reads the media volume; the hand-run restore replaces it. Only these two read
    backup.env, so the storage keys are not in the app containers."""
    services = yaml.safe_load((COMPOSE / "compose.yaml").read_text())["services"]
    assert "media:/data/media:ro" in services["backup"]["volumes"]
    assert "media:/data/media" in services["restore"]["volumes"]
    assert services["backup"]["profiles"] == ["backup"] and services["restore"]["profiles"] == ["restore"]
    assert services["restore"]["restart"] == "no"
    for name, service in services.items():
        assert ("backup.env" in str(service.get("env_file"))) == (name in {"backup", "restore"})


def test_the_demo_mail_catcher_is_off_by_default_and_its_inbox_never_public():
    """D-0179: the inbox holds login codes, so it is published on the loopback only and Caddy never routes to it;
    relay credentials are in mailpit.env, which only the mail catcher reads."""
    services = yaml.safe_load((COMPOSE / "compose.yaml").read_text())["services"]
    mailpit = services["mailpit"]
    assert mailpit["profiles"] == ["demo"]
    assert mailpit["image"].startswith("axllent/mailpit:v")  # pinned, never latest
    assert mailpit["ports"] == ["127.0.0.1:8025:8025"]
    assert "mailpit" not in (COMPOSE / "Caddyfile").read_text()
    assert mailpit["env_file"] == [{"path": "mailpit.env", "required": False}]
    for name, service in services.items():
        assert ("mailpit.env" in str(service.get("env_file"))) == (name == "mailpit")
    for name in ("web", "worker"):
        assert services[name]["depends_on"]["mailpit"] == {"condition": "service_healthy", "required": False}


def test_the_demo_email_block_points_at_the_mail_catcher():
    text = (COMPOSE / "env.example").read_text()
    for line in ("# EMAIL_HOST=mailpit", "# EMAIL_PORT=1025", "# EMAIL_USE_TLS=false", "# OPEN_AMS_FROM_EMAIL="):
        assert line in text
    relay = (COMPOSE / "mailpit.env.example").read_text()
    assert "# MP_SMTP_RELAY_MATCHING=" in relay and "# MP_SMTP_RELAY_OVERRIDE_FROM=" in relay


def test_the_backup_settings_example_names_every_required_value():
    lines = [line.split("#")[0].strip() for line in (COMPOSE / "backup.env.example").read_text().splitlines()]
    names = {line.split("=")[0] for line in lines if "=" in line}
    assert {"OPEN_AMS_BACKUP_REMOTE", "OPEN_AMS_BACKUP_AGE_RECIPIENTS"} <= names


def test_the_example_settings_name_every_required_value():
    lines = [line.split("#")[0].strip() for line in (COMPOSE / "env.example").read_text().splitlines()]
    names = {line.split("=")[0] for line in lines if "=" in line}
    assert {"POSTGRES_PASSWORD", "SECRET_KEY", "ALLOWED_HOSTS", "OPEN_AMS_DOMAIN", "OPEN_AMS_BASE_URL"} <= names


def test_compose_pulls_published_images_and_builds_nothing():
    """D-0147: the server needs no source folder; both images are release images chosen in .env."""
    services = yaml.safe_load((COMPOSE / "compose.yaml").read_text())["services"]
    assert not [name for name, service in services.items() if "build" in service]
    assert services["web"]["image"].startswith("${OPEN_AMS_IMAGE:-ghcr.io/jeremeybingham/open-ams:")
    assert services["backup"]["image"].startswith("${OPEN_AMS_BACKUP_IMAGE:-ghcr.io/jeremeybingham/open-ams-backup:")
    lines = [line.split("#")[0].strip() for line in (COMPOSE / "env.example").read_text().splitlines()]
    assert {"OPEN_AMS_IMAGE", "OPEN_AMS_BACKUP_IMAGE"} <= {line.split("=")[0] for line in lines if "=" in line}


def release_steps():
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "release.yml").read_text())
    return workflow["jobs"]["image"]["steps"]


def test_release_tags_are_refused_while_the_repository_is_private():
    """D-0147, D-0181: a release is signed keyless, which needs a public repository, so no release tag before then."""
    guard = release_steps()[0]
    assert guard["if"] == "github.ref_type == 'tag' && github.event.repository.private"
    assert "exit 1" in guard["run"]


def test_a_private_repository_never_signs_to_the_public_log():
    """D-0147: Sigstore's public log would name the repository before it goes public (D-0180)."""
    steps = {step.get("name"): step for step in release_steps()}
    keyless, private = steps["Sign (keyless)"], steps["Sign (trial key, no public log)"]
    assert keyless["if"] == "env.PRIVATE != 'true'" and private["if"] == "env.PRIVATE == 'true'"
    commands = [line.strip() for line in private["run"].splitlines() if line.strip().startswith("cosign ")]
    for command in commands:
        if command.startswith(("cosign sign", "cosign attest")):
            assert '"${offline[@]}"' in command and "--key cosign.key" in command
    assert "--use-signing-config=false --tlog-upload=false" in private["run"]
