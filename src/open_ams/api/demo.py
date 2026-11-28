# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo API clients (D-0137, D-0172): a membership sync that reads people and memberships of current members, and a
revoked old client, with a day of calls in the log. The sync may fetch the published demo report. Tokens are made
and thrown away (never printed).
"""

import datetime

from django.utils import timezone

from open_ams.api import resources, service
from open_ams.api.models import ApiCall, ApiClient
from open_ams.demo import Demo, register
from open_ams.reports.models import Publication

ROUTES = ("/api/v1/people/", "/api/v1/people/{person}/", "/api/v1/memberships/")


@register("api", fills=["api.ApiClient", "api.ApiCall"])
def build(demo: Demo) -> None:
    user = demo.staff.user
    sync, _token = service.create_client(
        user,
        name="Chapter website sync",
        description="Reads current members for the chapter websites.",
        access={"people": resources.READ, "memberships": resources.READ},
        record_scopes=["current_members", "current_memberships"],
    )
    sync.published_reports.set(Publication.objects.all())  # the reports step's published report
    old, _token = service.create_client(user, name="Old newsletter tool", access={"people": resources.READ})
    service.revoke(old)
    now = timezone.now()
    calls = []
    for n in range(48):
        at = now - datetime.timedelta(minutes=30 * n)
        status = 200 if demo.chance(0.95) else 404
        calls.append(ApiCall(client=sync, at=at, method="GET", route=demo.rng.choice(ROUTES), status=status,
                             duration_ms=demo.rng.randint(8, 120)))  # fmt: skip
    calls.append(ApiCall(client=None, at=now, method="GET", route="/api/v1/people/", status=401, duration_ms=2))
    ApiCall.objects.bulk_create(calls)
    demo.count("API clients", ApiClient.objects.count())
    demo.count("API calls", len(calls))
