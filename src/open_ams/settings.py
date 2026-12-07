# SPDX-License-Identifier: AGPL-3.0-or-later
"""Settings, read from the environment.

Required: DATABASE_URL (PostgreSQL), and SECRET_KEY unless DEBUG is on.
Optional: DEBUG, ALLOWED_HOSTS (comma-separated), OPEN_AMS_LAYERS (comma-separated layer packages to turn on,
for example ``open_ams_realtor``), LANGUAGE_CODE,
OPEN_AMS_TIME_ZONE (the association's time zone, an IANA name such as ``America/Chicago``; default UTC; used for
schedules now and for display and deadlines later, D-0021),
OPEN_AMS_OPERATING_YEAR_START (the day the association's operating or fiscal year starts, as MM-DD such as ``07-01``;
default ``01-01``, the calendar year; 02-29 falls on 28 February in other years): the "operating year" relative dates
in report filters, the standard reports' and dashboard tiles' "this year" and, from v0.3, billing and accounting
periods use it (D-0177); changing it moves every report that uses it, past years included,
OPEN_AMS_RETENTION_FINISHED_JOBS_DAYS (default 30) and OPEN_AMS_RETENTION_FAILED_JOBS_DAYS (default 365): how long
job records are kept before the nightly pruning job deletes them (D-0108),
OPEN_AMS_RETENTION_ACCESS_RECORDS_DAYS (default 365): how long login and access records are kept (D-0108),
OPEN_AMS_ASSOCIATION: the UUID of the organization (kind "association") this install serves; when set it overrides
the one the first-run setup stored (D-0029, D-0134, D-0206),
First-run setup (D-0206): OPEN_AMS_ASSOCIATION_NAME, _EMAIL, _PHONE, _WEBSITE, _ADDRESS_LINE1, _ADDRESS_LINE2,
_ADDRESS_CITY, _ADDRESS_REGION, _ADDRESS_POSTAL_CODE and _ADDRESS_COUNTRY (two letters): the association's details;
each one set wins over the database: ``migrate`` writes it to the association (creating the association when the
name is set and there is none) and the setup screen shows it locked. OPEN_AMS_ADMIN_EMAIL, _GIVEN_NAME and
_FAMILY_NAME: the first staff account, made by ``migrate`` when no login has that address (it signs in by emailed
code). OPEN_AMS_SETUP_TOKEN: the token of the setup link (``/setup/?token=...``); unset, ``migrate`` makes a random
one and logs the link while setup is unfinished,
OPEN_AMS_DUPLICATE_RULES (comma-separated; default ``name,email,phone``) and OPEN_AMS_DUPLICATE_NAME_SIMILARITY
(trigram similarity from 0 to 1 for the ``name`` rule; default 0.6): how likely duplicate people are found (D-0030,
D-0135),
OPEN_AMS_RETENTION_IMPORT_ROWS_DAYS (default 90): how long the rows of an import (a copy of the uploaded file) are
kept after it finishes, or after the upload if it never ran; the import record and its counts stay (D-0136),
OPEN_AMS_BASE_URL: the address the staff shell is reached at, such as ``https://ams.example.org`` (default
``http://localhost:8000`` when DEBUG is on), for admin links outside a request.
Website (D-0185): OPEN_AMS_WEBSITE (default off) turns on the public website: Wagtail pages served at ``/``, edited in
the staff shell. Off, ``/`` redirects to ``/portal/``, page addresses answer 404 and the page explorer and page menus
are hidden; the module stays installed either way, so turning it on later needs no migration. Video embeds on pages
come only from YouTube and Vimeo by oEmbed, played in frames from WEBSITE_EMBED_FRAMES (YouTube from
youtube-nocookie.com; D-0186). With it on, ``/sitemap.xml``, ``/robots.txt`` (its text a setting), ``/search/`` and
redirects (staff screen with a CSV import) answer too; absolute addresses in them and in page links for sharing use
OPEN_AMS_BASE_URL when set, else the request's (#129). Website forms (#131): OPEN_AMS_WEBSITE_FORM_RATE_LIMIT
(default 10): form posts one address may make in an hour; OPEN_AMS_WEBSITE_FORM_MIN_SECONDS (default 3): a form sent
sooner after it was shown is taken for a robot; OPEN_AMS_RETENTION_FORM_SUBMISSIONS_DAYS (default 365): how long a new
form keeps its submissions (staff change it per form). Caching (#132): OPEN_AMS_WEBSITE_PAGE_CACHE_SECONDS (default
600; 0 turns it off): how long a public page served to a visitor without a session is kept in the page cache, which
is emptied whenever a page, menu, footer, theme, image, document or redirect changes (other changes, such as a
committee's members or a published report's new run, show once the entry expires); OPEN_AMS_WEBSITE_MAX_AGE (default
60): the ``Cache-Control: public, max-age`` such pages carry for browsers and a CDN.
Theme (D-0187): OPEN_AMS_TEMPLATES_DIR, a directory of the association's own templates, searched before the app's,
so a file there named like one of ours (such as ``portal/includes/brand.html``) replaces it; the names that are safe
to override are in ``docs/theming.md``. Logo, colours and fonts are set by staff in the theme setting.
Files (D-0023, D-0094): STATIC_ROOT, where ``collectstatic`` puts static files (set in the container image; when set,
file names carry a content hash); MEDIA_ROOT, the directory for uploaded files (default ``media`` in the source tree);
OPEN_AMS_S3_BUCKET: keep uploaded files in this private S3-compatible bucket instead (#132), with
OPEN_AMS_S3_ENDPOINT_URL (for a provider other than AWS, such as ``https://<account>.r2.cloudflarestorage.com``),
OPEN_AMS_S3_REGION, OPEN_AMS_S3_PREFIX (a folder in the bucket) and OPEN_AMS_S3_ADDRESSING_STYLE (``path`` or
``virtual``); the keys come from AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY, or the server's role. Files keep the
install's own addresses (nothing links to the bucket), so the bucket stays private;
OPEN_AMS_EVIDENCE_MAX_MB, the largest evidence file accepted, in MB (default 10).
Letters and certificates (D-0169): OPEN_AMS_PAPER_SIZE, ``letter`` (the default), ``a4`` or ``legal``; the check
address printed on them comes from OPEN_AMS_BASE_URL when they are made by a job.
Reports (D-0171): OPEN_AMS_REPORT_TIMEOUT (seconds, default 15) and OPEN_AMS_REPORT_INLINE_ROWS (default 5000): a
report that takes longer or makes more rows runs as a background job instead, with OPEN_AMS_REPORT_JOB_TIMEOUT
(seconds, default 300); OPEN_AMS_REPORT_MAX_ROWS (default 100000): the most rows one report makes;
OPEN_AMS_REPORT_KEEP_DAYS (default 7): how long a background run's result is kept.
Published reports (D-0081, D-0108, D-0173): OPEN_AMS_REPORT_PUBLISHED_KEEP_RUNS (default 20) and
OPEN_AMS_REPORT_PUBLISHED_KEEP_DAYS (default 90): a new publication keeps its last runs or those of the last days,
whichever keeps more (staff can change both per publication); OPEN_AMS_REPORT_WEBHOOK_BODY_LIMIT (bytes, default
262144): the largest JSON sent inside a webhook POST (a bigger run sends only links).
API (D-0107, D-0172): OPEN_AMS_API_RATE_LIMIT (default 60): the calls per minute a new API client is given (staff can
change it per client); OPEN_AMS_RETENTION_API_CALLS_DAYS (default 365): how long the API call log is kept (D-0108).
Email (D-0062): OPEN_AMS_FROM_EMAIL, the address messages come from (a ``noreply@localhost`` placeholder until set;
``check --deploy`` warns); EMAIL_BACKEND, a Django email backend path, or a short name: ``smtp`` (the default),
``console`` (the default when DEBUG is on), or a django-anymail provider such as ``postmark``, ``amazon_ses``,
``sendgrid``, ``mailgun`` or ``brevo``; for SMTP, EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD,
EMAIL_USE_TLS, EMAIL_USE_SSL and EMAIL_TIMEOUT (seconds, default 30); for a provider, its anymail settings as
ANYMAIL_<NAME> variables, for example ANYMAIL_POSTMARK_SERVER_TOKEN,
OPEN_AMS_RETENTION_MESSAGE_BODIES_DAYS (default 730): how long message bodies and merge data are kept; the message
record stays (D-0108).
Logins (D-0078, D-0100): OPEN_AMS_LOGIN_FAILURES (default 5) failed logins for one address lock it for
OPEN_AMS_LOCKOUT_MINUTES (default 15); OPEN_AMS_PASSWORD_BREACH_CHECK, ``online`` (the default: the Pwned Passwords
range API, falling back to a local list when it cannot be reached) or ``local`` (the local list only, for an install
without outside access); OPEN_AMS_STAFF_SESSION_HOURS (default 8) and OPEN_AMS_STAFF_IDLE_MINUTES (default 30): how
long a staff session lasts and how long it may sit idle; OPEN_AMS_MEMBER_SESSION_DAYS (default 14): how long other
sessions last; OPEN_AMS_SITE_NAME: the name the portal and the login pages show, and authenticator apps
show, and the staff shell shows in its sidebar, headings and page titles (default ``Open AMS``).
HTTPS and headers (D-0100, D-0143): OPEN_AMS_HSTS_SECONDS (default one year, 31536000, outside DEBUG; 0 turns HSTS
off), OPEN_AMS_HSTS_INCLUDE_SUBDOMAINS and OPEN_AMS_HSTS_PRELOAD (default off: they bind every subdomain of the
address, and preloading is hard to undo); OPEN_AMS_TRUST_FORWARDED_PROTO (default off): set it when a proxy that ends
TLS sits in front and sets ``X-Forwarded-Proto``, never otherwise, or HSTS, secure cookies and links will not know the
request came over HTTPS; OPEN_AMS_TRUSTED_PROXY_COUNT (default 0): how many proxies in front append to
``X-Forwarded-For`` (1 behind the Compose install's Caddy), so login rate limits and login records see the member's
address instead of the proxy's; never more than there are, or a client can choose its own address;
OPEN_AMS_SSL_REDIRECT (default off): send plain HTTP requests to HTTPS from the app, when the
proxy does not already do it. The Content Security Policy, frame and referrer policies are fixed (below).
Monitoring (D-0099, D-0144): OPEN_AMS_LOG_FORMAT, ``json`` (the default: one JSON object per line on standard error)
or ``text`` (the default when DEBUG is on); OPEN_AMS_LOG_LEVEL (default INFO); OPEN_AMS_METRICS_TOKEN: the bearer
token a Prometheus scraper sends to read ``/metrics`` (unset: ``/metrics`` answers 404); PROMETHEUS_MULTIPROC_DIR: an
empty directory shared by the web processes when there are several (gunicorn workers), so request counts add up;
OPEN_AMS_SENTRY_DSN: report errors to a Sentry-compatible service (Sentry, GlitchTip), scrubbed of personal data
(unset: off); OPEN_AMS_SENTRY_ENVIRONMENT: the environment name on those reports, such as ``production``.
``/healthz`` and ``/readyz`` are always on.
Backups (D-0097, D-0146): OPEN_AMS_BACKUP_CHECK (default off): log an error each morning when no backup succeeded
for a day, and report it in ``/metrics``; turn it on where the backup service runs (deploy/compose does).
"""

import datetime
import importlib.metadata
import os
import re
import uuid
import zoneinfo
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from django.utils.csp import CSP
from wagtail.embeds.oembed_providers import vimeo as oembed_vimeo
from wagtail.embeds.oembed_providers import youtube as oembed_youtube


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
    "django.contrib.sitemaps",  # the sitemap.xml template (open_ams.website.seo, #129)
    "procrastinate.contrib.django",
    "pgtrigger",
    "pghistory",
    "taggit",
    "modelcluster",
    "wagtail.users",
    "wagtail.sites",  # the page explorer root and page usage views link to it (#155)
    "wagtail.snippets",
    "wagtail.embeds",
    "wagtail.contrib.settings",
    "wagtail.contrib.routable_page",
    "wagtail.contrib.redirects",  # website redirects and their CSV import (D-0185, #129)
    "wagtail.contrib.forms",  # website forms: submissions stored, listed and exported (#131)
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "open_ams.branding",  # before wagtail.admin: its templates extend Wagtail's (#156)
    "wagtail.admin",
    "wagtail",
    "open_ams.jobs",
    "open_ams.accounts",
    "open_ams.portal",  # before allauth: its layout template restyles allauth's pages (D-0142)
    "allauth",
    "allauth.account",
    "allauth.mfa",
    "open_ams.history",
    "open_ams.reporting",
    "open_ams.permissions",
    "open_ams.core",
    "open_ams.imports",
    "open_ams.demo",
    "open_ams.backups",
    "open_ams.people",
    "open_ams.notifications",
    "open_ams.groups",
    "open_ams.staffwork",  # notes, tasks and the staff search box (#187)
    "open_ams.memberships",
    "open_ams.requirements",
    "open_ams.documents",
    "open_ams.billing",
    "open_ams.lists",
    "open_ams.reports",
    "open_ams.api",
    "open_ams.directory",  # the member directory (D-0193)
    "open_ams.website",  # always installed; OPEN_AMS_WEBSITE switches page serving on (D-0185)
    "open_ams.attention",  # after the modules: its demo step marks their items
    *LAYERS,
    "open_ams.setup",  # last: after migrate it needs every app's tables and the starter roles (D-0206)
]

MIDDLEWARE = [
    "open_ams.observability.middleware.Probes",  # /healthz, /readyz, /metrics: before the host check and redirect
    "open_ams.observability.middleware.RequestContext",  # request ID, access line, request metrics
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # static files from the app (D-0023), before the CSP and sessions
    "open_ams.core.middleware.ContentSecurityPolicy",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "open_ams.accounts.middleware.StaffSessionMiddleware",
    "open_ams.accounts.middleware.StaffMfaMiddleware",
    "pghistory.middleware.HistoryMiddleware",  # the user and path on every change recorded during a request
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "open_ams.api.middleware.CallLog",  # every call under /api/ (D-0107)
    "open_ams.website.middleware.Redirects",  # a website address not found: its redirect, while the website is on
]

ROOT_URLCONF = "open_ams.urls"
WSGI_APPLICATION = "open_ams.wsgi.application"
ASGI_APPLICATION = "open_ams.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # An association's own templates (D-0187) come before the apps', so a file of the same name replaces ours.
        "DIRS": [os.environ["OPEN_AMS_TEMPLATES_DIR"]] if os.environ.get("OPEN_AMS_TEMPLATES_DIR") else [],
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

# Logins (D-0078, D-0100): django-allauth with password, emailed code and passkey; MFA required for staff.
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]
LOGIN_URL = "account_login"
LOGIN_REDIRECT_URL = "portal:home"  # members land in the portal; staff go to the staff shell (the adapter)
ACCOUNT_LOGOUT_REDIRECT_URL = "account_login"
ACCOUNT_ADAPTER = "open_ams.accounts.adapter.AccountAdapter"
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*"]  # signup itself is closed by the adapter
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_EMAIL_VERIFICATION_BY_CODE_ENABLED = True
ACCOUNT_LOGIN_BY_CODE_ENABLED = True
ACCOUNT_LOGIN_BY_CODE_TIMEOUT = 10 * 60  # the code goes out through the job queue: allow for a busy worker
ACCOUNT_CHANGE_EMAIL = True  # one address per login: a new one replaces the old once confirmed
ACCOUNT_EMAIL_UNKNOWN_ACCOUNTS = False
ACCOUNT_EMAIL_NOTIFICATIONS = True
ACCOUNT_SESSION_REMEMBER = True
# Lockout (D-0100): after this many failed logins for one address, it is locked for this many minutes.
# Rate limits are allauth's defaults (login, code requests, password resets) with the lockout added.
ACCOUNT_RATE_LIMITS = {
    "login_failed": f"10/m/ip,{env_int('OPEN_AMS_LOGIN_FAILURES', 5)}/{env_int('OPEN_AMS_LOCKOUT_MINUTES', 15)}m/key"
}
# Behind a proxy every request comes from the proxy's address: without this, the per-address limits above (30 logins
# a minute) would count the whole site as one client. Login records use the same address (open_ams.history).
ALLAUTH_TRUSTED_PROXY_COUNT = env_int("OPEN_AMS_TRUSTED_PROXY_COUNT", 0, minimum=0)
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes", "webauthn"]
MFA_PASSKEY_LOGIN_ENABLED = True
MFA_WEBAUTHN_ALLOW_INSECURE_ORIGIN = DEBUG  # passkeys on http://localhost while developing
SITE_NAME = os.environ.get("OPEN_AMS_SITE_NAME") or "Open AMS"
MFA_TOTP_ISSUER = SITE_NAME
# The staff shell uses the same login; Wagtail's own password and email screens are off.
WAGTAILADMIN_LOGIN_URL = "account_login"
WAGTAIL_PASSWORD_MANAGEMENT_ENABLED = False
WAGTAIL_PASSWORD_RESET_ENABLED = False
WAGTAIL_EMAIL_MANAGEMENT_ENABLED = False
# Members-only pages send visitors to the same login page, not Wagtail's own front-end login.
WAGTAIL_FRONTEND_LOGIN_URL = "account_login"

# Passwords (D-0100): at least 12 characters, not on a breach list; no forced rotation.
PASSWORD_BREACH_CHECK = os.environ.get("OPEN_AMS_PASSWORD_BREACH_CHECK") or "online"
if PASSWORD_BREACH_CHECK not in {"online", "local"}:
    raise ImproperlyConfigured("OPEN_AMS_PASSWORD_BREACH_CHECK must be online or local")
# Hashes (D-0150): Argon2id, Django's settings for it (100 MB, two passes). The load test (#31) measured a member
# login at 630 ms median and 790 ms for 95% with Django's PBKDF2 (1.5 million rounds) on the minimum server, past the
# 500 ms page target. PBKDF2 stays to check older hashes; each is rehashed with Argon2 at its next login.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "open_ams.accounts.passwords.BreachedPasswordValidator"},
]

# Sessions (D-0100): staff sessions end after 8 hours or 30 minutes idle, member sessions after 2 weeks. Changing a
# password ends the login's other sessions (Django's session hash).
STAFF_SESSION_SECONDS = env_int("OPEN_AMS_STAFF_SESSION_HOURS", 8) * 3600
STAFF_IDLE_SECONDS = env_int("OPEN_AMS_STAFF_IDLE_MINUTES", 30) * 60
SESSION_COOKIE_AGE = env_int("OPEN_AMS_MEMBER_SESSION_DAYS", 14) * 86400
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = "Lax"

# HTTPS and headers (D-0100, D-0102, D-0143). HSTS is only sent on HTTPS requests: behind a proxy that ends TLS, set
# OPEN_AMS_TRUST_FORWARDED_PROTO so the app knows which requests those are.
SECURE_HSTS_SECONDS = env_int("OPEN_AMS_HSTS_SECONDS", 0 if DEBUG else 365 * 86400, minimum=0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("OPEN_AMS_HSTS_INCLUDE_SUBDOMAINS")
SECURE_HSTS_PRELOAD = env_bool("OPEN_AMS_HSTS_PRELOAD")
if env_bool("OPEN_AMS_TRUST_FORWARDED_PROTO"):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env_bool("OPEN_AMS_SSL_REDIRECT")
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"  # links to other sites carry no address from here (portal URLs hold UUIDs)
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
# Framing: only by our own pages (Wagtail's preview frames pages of the same site); other sites may not frame us.
X_FRAME_OPTIONS = "SAMEORIGIN"
# Content Security Policy (open_ams.core.middleware): our own files only, no inline code, on every page. The Wagtail
# admin (STAFF_CSP_PATH) still writes inline scripts, so it gets the same policy with inline scripts and styles allowed.
# Payment pages will set a stricter one of their own with csp_override (D-0102).
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF],
    "style-src": [CSP.SELF],
    # One inline style is allowed, by its hash: allauth's hidden "pending change" form on the email and phone pages.
    "style-src-attr": [CSP.UNSAFE_HASHES, "'sha256-ZdHxw9eWtnxUb3mk6tBS+gIiVUPE3pGM470keHPDFlE='"],  # display: none
    "img-src": [CSP.SELF, "data:"],  # data: for the favicon placeholder and allauth's TOTP QR code
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.SELF],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.SELF],
}
# Website pages holding a video embed allow frames from the embed providers only (open_ams.website.embeds, D-0186);
# the staff shell allows them too, for page previews.
WEBSITE_EMBED_FRAMES = ["https://www.youtube-nocookie.com", "https://player.vimeo.com"]
STAFF_CSP_PATH = "/admin/"
STAFF_CSP = {
    **SECURE_CSP,
    "frame-src": [CSP.SELF, *WEBSITE_EMBED_FRAMES],
    "script-src": [CSP.SELF, CSP.UNSAFE_INLINE],
    "style-src": [CSP.SELF, CSP.UNSAFE_INLINE],
    "style-src-attr": None,  # inline style attributes fall back to style-src
}
# No Gravatar pictures in the staff shell: they would send a hash of each login's email address to another site.
WAGTAIL_GRAVATAR_PROVIDER_URL = None
# No upgrade check from staff browsers to releases.wagtail.org: the CSP would block it, and upgrades are the operator's.
WAGTAIL_ENABLE_UPDATE_CHECK = False

# The cache holds the login rate limits and lockouts, so every process must share it: a table in PostgreSQL (D-0020),
# created by a migration (accounts.0002).
# Public pages (#132) have a table of their own (website.0008), so emptying it or culling it never touches the login
# limits; keys carry the release, so an upgrade never serves pages made by the old templates.
try:
    _RELEASE = importlib.metadata.version("open-ams")
except importlib.metadata.PackageNotFoundError:  # pragma: no cover - running from a bare source tree
    _RELEASE = "source"
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "open_ams_cache"},
    "pages": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "open_ams_page_cache",
        "KEY_PREFIX": f"pages-{_RELEASE}",
        "OPTIONS": {"MAX_ENTRIES": 5000},
    },
}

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

# The operating (fiscal) year (D-0177): the day it starts, as (month, day); open_ams.years reads it.
_year_start = (os.environ.get("OPEN_AMS_OPERATING_YEAR_START") or "01-01").strip()
try:
    _month, _day = (int(part) for part in _year_start.split("-"))
    datetime.date(2028, _month, _day)  # a leap year, so 02-29 is allowed
except ValueError:
    raise ImproperlyConfigured(
        "OPEN_AMS_OPERATING_YEAR_START must be a month and day as MM-DD, for example 07-01"
    ) from None
OPERATING_YEAR_START = (_month, _day)

# Federation (D-0029): which association record is this install. open_ams.people.federation.this_association() reads it.
try:
    ASSOCIATION_UUID = uuid.UUID(os.environ["OPEN_AMS_ASSOCIATION"]) if os.environ.get("OPEN_AMS_ASSOCIATION") else None
except ValueError:
    raise ImproperlyConfigured("OPEN_AMS_ASSOCIATION must be the UUID of an organization") from None
# First-run setup (D-0206): association details and the first staff account may come from the environment. A detail
# set here wins: it is written to the association at every migrate and shown locked on the setup screen.
ASSOCIATION_DETAILS = {
    key: os.environ[f"OPEN_AMS_ASSOCIATION_{key.upper()}"].strip()
    for key in (
        "name",
        "email",
        "phone",
        "website",
        "address_line1",
        "address_line2",
        "address_city",
        "address_region",
        "address_postal_code",
        "address_country",
    )
    if (os.environ.get(f"OPEN_AMS_ASSOCIATION_{key.upper()}") or "").strip()
}
SETUP_ADMIN = {
    key: os.environ[f"OPEN_AMS_ADMIN_{key.upper()}"].strip()
    for key in ("email", "given_name", "family_name")
    if (os.environ.get(f"OPEN_AMS_ADMIN_{key.upper()}") or "").strip()
}
if SETUP_ADMIN and "email" not in SETUP_ADMIN:
    raise ImproperlyConfigured("OPEN_AMS_ADMIN_GIVEN_NAME and _FAMILY_NAME need OPEN_AMS_ADMIN_EMAIL")
SETUP_TOKEN = os.environ.get("OPEN_AMS_SETUP_TOKEN") or ""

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
# API calls (D-0108): kept a year by default.
RETENTION_API_CALLS_DAYS = env_int("OPEN_AMS_RETENTION_API_CALLS_DAYS", 365)

# Imports (D-0136): the uploaded rows are personal data, pruned after this many days.
RETENTION_IMPORT_ROWS_DAYS = env_int("OPEN_AMS_RETENTION_IMPORT_ROWS_DAYS", 90)

# The staff shell (D-0017): Wagtail admin at /admin/. OPEN_AMS_BASE_URL is the address staff reach it at, for links in
# messages sent outside a request.
WAGTAIL_SITE_NAME = SITE_NAME
# The public website (D-0185): off by default; open_ams.website.views reads it on each request.
WEBSITE = env_bool("OPEN_AMS_WEBSITE")
# Website forms (#131): spam checks with no outside service, and how long a new form keeps its submissions.
WEBSITE_FORM_RATE_LIMIT = env_int("OPEN_AMS_WEBSITE_FORM_RATE_LIMIT", 10)
WEBSITE_FORM_MIN_SECONDS = env_int("OPEN_AMS_WEBSITE_FORM_MIN_SECONDS", 3, minimum=0)
RETENTION_FORM_SUBMISSIONS_DAYS = env_int("OPEN_AMS_RETENTION_FORM_SUBMISSIONS_DAYS", 365)
# Caching public pages (#132): how long a page served to visitors without a session stays in the page cache (emptied
# whenever a page, menu, footer, theme, image, document or redirect changes; 0 turns it off), and the max-age
# browsers and a CDN are told.
WEBSITE_PAGE_CACHE_SECONDS = env_int("OPEN_AMS_WEBSITE_PAGE_CACHE_SECONDS", 600, minimum=0)
WEBSITE_MAX_AGE = env_int("OPEN_AMS_WEBSITE_MAX_AGE", 60, minimum=0)
# Video embeds (D-0186): oEmbed only from these providers, looked up by the server when an editor saves the page.
WAGTAILEMBEDS_FINDERS = [{"class": "wagtail.embeds.finders.oembed", "providers": [oembed_youtube, oembed_vimeo]}]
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

# Monitoring (D-0099, D-0144): JSON logs on standard error with the request ID, user ID and route; no personal data.
LOG_FORMAT = os.environ.get("OPEN_AMS_LOG_FORMAT") or ("text" if DEBUG else "json")
if LOG_FORMAT not in {"json", "text"}:
    raise ImproperlyConfigured("OPEN_AMS_LOG_FORMAT must be json or text")
LOG_LEVEL = (os.environ.get("OPEN_AMS_LOG_LEVEL") or "INFO").upper()
if LOG_LEVEL not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
    raise ImproperlyConfigured("OPEN_AMS_LOG_LEVEL must be DEBUG, INFO, WARNING, ERROR or CRITICAL")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"request": {"()": "open_ams.observability.logs.RequestContext"}},
    "formatters": {
        "json": {"()": "open_ams.observability.logs.JsonFormatter"},
        "text": {"()": "open_ams.observability.logs.TextFormatter"},
    },
    "handlers": {
        "stdout": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stderr",  # standard error: command output on stdout stays clean
            "filters": ["request"],
            "formatter": LOG_FORMAT,
        },
    },
    "root": {"handlers": ["stdout"], "level": LOG_LEVEL},
    "loggers": {
        # Django's own handlers (console in DEBUG, mail to admins) are replaced by the one above.
        "django": {"handlers": [], "level": "INFO", "propagate": True},
        "django.server": {"handlers": [], "level": "INFO", "propagate": True},
        # SQL lines carry their parameters: never logged, even at DEBUG.
        "django.db.backends": {"handlers": [], "level": "INFO", "propagate": True},
        # Procrastinate lists its tasks at every start; the worker's job lines (procrastinate.worker) stay.
        "procrastinate.periodic": {"level": "WARNING"},
        "procrastinate.blueprints": {"level": "WARNING"},
        # WeasyPrint's progress steps and its font subsetting write several lines per PDF (D-0169).
        "weasyprint.progress": {"level": "WARNING"},
        "fontTools": {"level": "WARNING"},
    },
}
METRICS_TOKEN = os.environ.get("OPEN_AMS_METRICS_TOKEN") or ""
BACKUP_CHECK = env_bool("OPEN_AMS_BACKUP_CHECK")
if os.environ.get("OPEN_AMS_SENTRY_DSN"):
    from open_ams.observability import errors as _errors

    _errors.init(os.environ["OPEN_AMS_SENTRY_DSN"], os.environ.get("OPEN_AMS_SENTRY_ENVIRONMENT") or None)

# Static files (D-0023): WhiteNoise serves them from the app. When STATIC_ROOT is set (the container image collects
# them there at build time) names carry a content hash and files are kept compressed, so browsers may cache them for
# good; without it (development, tests) files come straight from the apps.
STATIC_URL = "static/"
STATIC_ROOT = os.environ.get("STATIC_ROOT") or None
S3_BUCKET = os.environ.get("OPEN_AMS_S3_BUCKET") or ""
STORAGES = {
    "default": {
        "BACKEND": "open_ams.core.storage.PrivateS3Storage",
        "OPTIONS": {
            "bucket_name": S3_BUCKET,
            "endpoint_url": os.environ.get("OPEN_AMS_S3_ENDPOINT_URL") or None,
            "region_name": os.environ.get("OPEN_AMS_S3_REGION") or None,
            "location": os.environ.get("OPEN_AMS_S3_PREFIX") or "",
            "addressing_style": os.environ.get("OPEN_AMS_S3_ADDRESSING_STYLE") or None,
            "default_acl": None,  # the bucket's own (private) policy; nothing is made public
            "file_overwrite": False,  # a new file never replaces another of the same name, as on the volume
            "querystring_auth": False,
        },
    }
    if S3_BUCKET
    else {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        if STATIC_ROOT
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}
# Uploaded files (Wagtail images and documents, evidence, letters, report results; D-0094): a directory on a volume, or
# a private S3-compatible bucket when OPEN_AMS_S3_BUCKET is set (#132). Only image renditions are answered at
# MEDIA_URL: by the proxy from the volume (deploy/compose/Caddyfile), else by the app (open_ams.website.media);
# documents go through Wagtail's view, which checks permissions.
MEDIA_URL = "media/"
MEDIA_ROOT = os.environ.get("MEDIA_ROOT") or str(BASE_DIR.parent.parent / "media")
WAGTAILDOCS_SERVE_METHOD = "serve_view"
# Evidence files members and staff attach (D-0166): the largest accepted, in MB.
EVIDENCE_MAX_UPLOAD_MB = int(os.environ.get("OPEN_AMS_EVIDENCE_MAX_MB") or 10)
# Letters and certificates (D-0169): the paper size their PDFs are made on.
PAPER_SIZE = (os.environ.get("OPEN_AMS_PAPER_SIZE") or "letter").lower()
if PAPER_SIZE not in ("letter", "a4", "legal"):
    raise ImproperlyConfigured("OPEN_AMS_PAPER_SIZE must be letter, a4 or legal")

REPORT_TIMEOUT = env_int("OPEN_AMS_REPORT_TIMEOUT", 15)
REPORT_JOB_TIMEOUT = env_int("OPEN_AMS_REPORT_JOB_TIMEOUT", 300)
REPORT_INLINE_ROWS = env_int("OPEN_AMS_REPORT_INLINE_ROWS", 5000)
REPORT_MAX_ROWS = env_int("OPEN_AMS_REPORT_MAX_ROWS", 100_000)
REPORT_KEEP_DAYS = env_int("OPEN_AMS_REPORT_KEEP_DAYS", 7)
REPORT_PUBLISHED_KEEP_RUNS = env_int("OPEN_AMS_REPORT_PUBLISHED_KEEP_RUNS", 20)
REPORT_PUBLISHED_KEEP_DAYS = env_int("OPEN_AMS_REPORT_PUBLISHED_KEEP_DAYS", 90)
REPORT_WEBHOOK_BODY_LIMIT = env_int("OPEN_AMS_REPORT_WEBHOOK_BODY_LIMIT", 262_144)
# API clients (D-0107, D-0172): the calls per minute a new client gets.
API_RATE_LIMIT = env_int("OPEN_AMS_API_RATE_LIMIT", 60)
