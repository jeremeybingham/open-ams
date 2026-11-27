# SPDX-License-Identifier: AGPL-3.0-or-later
"""Security headers (#26, D-0100, D-0102, D-0143): the Content Security Policy on every page (looser in the staff
shell), HSTS on HTTPS requests, frame, referrer and type policies, and Django's deployment checks."""

import pytest
from django.core import checks
from django.http import HttpResponse
from django.test import RequestFactory
from django.urls import reverse
from django.utils.csp import CSP

from open_ams.accounts.models import User
from open_ams.core.middleware import ContentSecurityPolicy
from tests.helpers import with_mfa

pytestmark = pytest.mark.django_db


def _policy(response) -> dict[str, list[str]]:
    header = response[CSP.HEADER_ENFORCE]
    return {part.split()[0]: part.split()[1:] for part in header.split("; ")}


def test_member_and_login_pages_allow_no_inline_code(client):
    for url in (reverse("account_login"), reverse("portal:home")):
        policy = _policy(client.get(url))
        assert policy["script-src"] == ["'self'"], url
        assert policy["style-src"] == ["'self'"], url
        assert policy["object-src"] == ["'none'"]
        assert policy["frame-ancestors"] == ["'self'"]
        assert policy["form-action"] == ["'self'"]


def test_the_staff_shell_allows_inline_code_and_nothing_else(client):
    client.force_login(with_mfa(User.objects.create_superuser("staff@example.org", password="a long passphrase here")))
    response = client.get(reverse("wagtailadmin_home"))
    assert response.status_code == 200
    policy = _policy(response)
    assert policy["script-src"] == ["'self'", "'unsafe-inline'"]
    assert policy["style-src"] == ["'self'", "'unsafe-inline'"]
    assert policy["default-src"] == ["'self'"]
    assert policy["img-src"] == ["'self'", "data:"]


def test_a_view_policy_wins_in_the_staff_shell(settings):
    # A view that sets its own policy (csp_override, as payment pages will, D-0102) keeps it, even under /admin/.
    strict = {"default-src": [CSP.NONE]}

    def view(request):
        response = HttpResponse()
        response._csp_config = strict
        return response

    response = ContentSecurityPolicy(view)(RequestFactory().get("/admin/pay/"))
    assert response[CSP.HEADER_ENFORCE] == "default-src 'none'"


def test_other_headers(client):
    response = client.get(reverse("account_login"))
    assert response["Referrer-Policy"] == "same-origin"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["X-Frame-Options"] == "SAMEORIGIN"
    assert response["Cross-Origin-Opener-Policy"] == "same-origin"


def test_hsts_only_over_https(client, settings):
    assert settings.SECURE_HSTS_SECONDS == 365 * 86400  # the default outside DEBUG
    assert "Strict-Transport-Security" not in client.get(reverse("account_login"))
    assert client.get(reverse("account_login"), secure=True)["Strict-Transport-Security"] == "max-age=31536000"


# Warnings left on purpose (D-0143): HSTS subdomains and preload are the association's call (W005, W021); framing by
# our own pages for Wagtail's preview (W019). Left to the environment: the redirect to HTTPS, usually the proxy's
# (W008), the secret key (W009) and the host names (W020).
ACCEPTED = {"security.W005", "security.W021", "security.W019", "security.W008", "security.W009", "security.W020"}


def test_the_deployment_checks_pass():
    found = {message.id for message in checks.run_checks(include_deployment_checks=True, tags=[checks.Tags.security])}
    assert found <= ACCEPTED, found - ACCEPTED
