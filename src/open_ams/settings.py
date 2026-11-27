# SPDX-License-Identifier: AGPL-3.0-or-later
"""Settings, read from the environment.

Required: DATABASE_URL (PostgreSQL), and SECRET_KEY unless DEBUG is on.
Optional: DEBUG, ALLOWED_HOSTS (comma-separated), OPEN_AMS_LAYERS (comma-separated layer packages to turn on,
for example ``open_ams_realtor``), LANGUAGE_CODE, STATIC_ROOT,
OPEN_AMS_TIME_ZONE (the association's time zone, an IANA name such as ``America/Chicago``; default UTC; used for
schedules now and for display and deadlines later, D-0021),
OPEN_AMS_RETENTION_FINISHED_JOBS_DAYS (default 30) and OPEN_AMS_RETENTION_FAILED_JOBS_DAYS (default 365): how long
job records are kept before the nightly pruning job deletes them (D-0108),
OPEN_AMS_RETENTION_ACCESS_RECORDS_DAYS (default 365): how long login and access records are kept (D-0108),
OPEN_AMS_ASSOCIATION: the UUID of the organization (kind "association") this install serves; unset until that record
exists (D-0029, D-0134),
OPEN_AMS_DUPLICATE_RULES (comma-separated; default ``name,email,phone``) and OPEN_AMS_DUPLICATE_NAME_SIMILARITY
(trigram similarity from 0 to 1 for the ``name`` rule; default 0.6): how likely duplicate people are found (D-0030,
D-0135),
OPEN_AMS_RETENTION_IMPORT_ROWS_DAYS (default 90): how long the rows of an import (a copy of the uploaded file) are
kept after it finishes, or after the upload if it never ran; the import record and its counts stay (D-0136),
OPEN_AMS_BASE_URL: the address the staff shell is reached at, such as ``https://ams.example.org`` (default
``http://localhost:8000`` when DEBUG is on), for admin links outside a request.
Email (D-0062): OPEN_AMS_FROM_EMAIL, the address messages come from (a ``noreply@localhost`` placeholder until set;
``check --deploy`` warns); EMAIL_BACKEND, a Django email backend path, or a short name: ``smtp`` (the default),
``console`` (the default when DEBUG is on), or a django-anymail provider such as ``postmark``, ``amazon_ses``,
``sendgrid``, ``mailgun`` or ``brevo``; for SMTP, EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD,
EMAIL_USE_TLS, EMAIL_USE_SSL and EMAIL_TIMEOUT (seconds, default 30); for a provider, its anymail settings as
ANYMAIL_<NAME> variables, for example ANYMAIL_POSTMARK_SERVER_TOKEN,
OPEN_AMS_RETENTION_MESSAGE_BODIES_DAYS (default 730): how long message bodies and merge data are kept; the message
record stays (D-0108).
"""

import os
import re
import uuid
import zoneinfo
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    if value.lower() in {"1", "true", "yes", "on"}:
        return True
    if value.lower() in {"0", "false", "no", "off"}:
        return False
    raise ImproperlyConfigured(f"{name} must be true or false")


def env_int(name: str, default: int, minimum: int = 1) -> int:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    try:
        number = int(value)
    except ValueError:
        raise ImproperlyConfigured(f"{name} must be a whole number") from None
    if number < minimum:
        raise ImproperlyConfigured(f"{name} must be at least {minimum}")
    return number


def env_list(name: str) -> list[str]:
    return [item.strip() for item in os.environ.get(name, "").split(",") if item.strip()]


BASE_DIR = Path(__file__).resolve().parent

DEBUG = env_bool("DEBUG")

SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("SECRET_KEY is required when DEBUG is off")
    SECRET_KEY = "insecure-development-key"  # DEBUG only

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS") or (["localhost", "127.0.0.1"] if DEBUG else [])

if not os.environ.get("DATABASE_URL"):
    raise ImproperlyConfigured("DATABASE_URL is required, for example postgres://user:password@localhost:5432/open_ams")
DATABASES = {"default": dj_database_url.config(conn_max_age=60, conn_health_checks=True)}
if DATABASES["default"]["ENGINE"] != "django.db.backends.postgresql":
    raise ImproperlyConfigured("DATABASE_URL must point at PostgreSQL, the only supported database (D-0020)")

LAYERS = env_list("OPEN_AMS_LAYERS")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "procrastinate.contrib.django",
    "pgtrigger",
    "pghistory",
    "taggit",
    "modelcluster",
    "wagtail.users",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail",
    "open_ams.jobs",
    "open_ams.accounts",
    "open_ams.history",
    "open_ams.reporting",
    "open_ams.permissions",
    "open_ams.core",
    "open_ams.imports",
    "open_ams.demo",
    "open_ams.people",
    "open_ams.notifications",
    "open_ams.groups",
    "open_ams.billing",
    *LAYERS,
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "pghistory.middleware.HistoryMiddleware",  # the user and path on every change recorded during a request
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "open_ams.urls"
WSGI_APPLICATION = "open_ams.wsgi.application"
ASGI_APPLICATION = "open_ams.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# One login per person, by email address (D-0031).
AUTH_USER_MODEL = "accounts.User"

# Language and time (D-0014, D-0021): every string marked for translation; times stored in UTC.
LANGUAGE_CODE = os.environ.get("LANGUAGE_CODE", "en-us")
USE_I18N = True
LOCALE_PATHS = [BASE_DIR / "locale"]
USE_TZ = True
TIME_ZONE = "UTC"
ASSOCIATION_TIME_ZONE = os.environ.get("OPEN_AMS_TIME_ZONE") or "UTC"
try:
    zoneinfo.ZoneInfo(ASSOCIATION_TIME_ZONE)
except zoneinfo.ZoneInfoNotFoundError, ValueError:
    raise ImproperlyConfigured("OPEN_AMS_TIME_ZONE must be an IANA time zone name, for example Europe/Dublin") from None

# Federation (D-0029): which association record is this install. open_ams.people.federation.this_association() reads it.
try:
    ASSOCIATION_UUID = uuid.UUID(os.environ["OPEN_AMS_ASSOCIATION"]) if os.environ.get("OPEN_AMS_ASSOCIATION") else None
except ValueError:
    raise ImproperlyConfigured("OPEN_AMS_ASSOCIATION must be the UUID of an organization") from None

# Duplicates (D-0030, D-0135): the matching rules that flag likely pairs of people, and the name threshold.
DUPLICATE_RULE_NAMES = ("name", "email", "phone")
DUPLICATE_RULES = tuple(env_list("OPEN_AMS_DUPLICATE_RULES") or DUPLICATE_RULE_NAMES)
if unknown := set(DUPLICATE_RULES) - set(DUPLICATE_RULE_NAMES):
    raise ImproperlyConfigured(f"OPEN_AMS_DUPLICATE_RULES has unknown rules: {', '.join(sorted(unknown))}")
try:
    DUPLICATE_NAME_SIMILARITY = float(os.environ.get("OPEN_AMS_DUPLICATE_NAME_SIMILARITY") or 0.6)
except ValueError:
    raise ImproperlyConfigured("OPEN_AMS_DUPLICATE_NAME_SIMILARITY must be a number from 0 to 1") from None
if not 0 < DUPLICATE_NAME_SIMILARITY <= 1:
    raise ImproperlyConfigured("OPEN_AMS_DUPLICATE_NAME_SIMILARITY must be a number from 0 to 1")

# Background jobs (D-0019): Procrastinate runs on the default database; workers import each app's tasks.py.
# Retention of job records (D-0108).
RETENTION_FINISHED_JOBS_DAYS = env_int("OPEN_AMS_RETENTION_FINISHED_JOBS_DAYS", 30)
RETENTION_FAILED_JOBS_DAYS = env_int("OPEN_AMS_RETENTION_FAILED_JOBS_DAYS", 365)

# Change history (D-0021): kept forever. Login and access records: OPEN_AMS_RETENTION_ACCESS_RECORDS_DAYS (D-0108).
RETENTION_ACCESS_RECORDS_DAYS = env_int("OPEN_AMS_RETENTION_ACCESS_RECORDS_DAYS", 365)

# Imports (D-0136): the uploaded rows are personal data, pruned after this many days.
RETENTION_IMPORT_ROWS_DAYS = env_int("OPEN_AMS_RETENTION_IMPORT_ROWS_DAYS", 90)

# The staff shell (D-0017): Wagtail admin at /admin/. OPEN_AMS_BASE_URL is the address staff reach it at, for links in
# messages sent outside a request.
WAGTAIL_SITE_NAME = "open-ams"
WAGTAILADMIN_BASE_URL = os.environ.get("OPEN_AMS_BASE_URL") or ("http://localhost:8000" if DEBUG else "")

# Email (D-0062): every message goes through open_ams.notifications; its direct backend sends with EMAIL_BACKEND.
FROM_EMAIL_SET = bool(os.environ.get("OPEN_AMS_FROM_EMAIL"))
DEFAULT_FROM_EMAIL = SERVER_EMAIL = os.environ.get("OPEN_AMS_FROM_EMAIL") or "noreply@localhost"
_EMAIL_BACKENDS = {
    "smtp": "django.core.mail.backends.smtp.EmailBackend",
    "console": "django.core.mail.backends.console.EmailBackend",
}
_email_backend = os.environ.get("EMAIL_BACKEND") or ("console" if DEBUG else "smtp")
if "." in _email_backend:
    _backend_path = _email_backend
elif _email_backend in _EMAIL_BACKENDS:
    _backend_path = _EMAIL_BACKENDS[_email_backend]
elif re.fullmatch(r"[a-z_]+", _email_backend):
    _backend_path = f"anymail.backends.{_email_backend}.EmailBackend"
else:
    raise ImproperlyConfigured("EMAIL_BACKEND must be smtp, console, an anymail provider name or a dotted path")
_smtp_options = {
    "host": os.environ.get("EMAIL_HOST") or "localhost",
    "port": env_int("EMAIL_PORT", 25),
    "username": os.environ.get("EMAIL_HOST_USER", ""),
    "password": os.environ.get("EMAIL_HOST_PASSWORD", ""),
    "use_tls": env_bool("EMAIL_USE_TLS"),
    "use_ssl": env_bool("EMAIL_USE_SSL"),
    "timeout": env_int("EMAIL_TIMEOUT", 30),
}
if _smtp_options["use_tls"] and _smtp_options["use_ssl"]:
    raise ImproperlyConfigured("EMAIL_USE_TLS and EMAIL_USE_SSL cannot both be on")
# Django 6.1's MAILERS (the EMAIL_* settings are deprecated); the SMTP options apply only to the SMTP backend.
MAILERS = {
    "default": {
        "BACKEND": _backend_path,
        "OPTIONS": _smtp_options if _backend_path == _EMAIL_BACKENDS["smtp"] else {},
    }
}
ANYMAIL = {name.removeprefix("ANYMAIL_"): value for name, value in os.environ.items() if name.startswith("ANYMAIL_")}
RETENTION_MESSAGE_BODIES_DAYS = env_int("OPEN_AMS_RETENTION_MESSAGE_BODIES_DAYS", 730)

STATIC_URL = "static/"
STATIC_ROOT = os.environ.get("STATIC_ROOT") or None
