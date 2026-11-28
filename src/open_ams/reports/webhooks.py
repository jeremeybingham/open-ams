# SPDX-License-Identifier: AGPL-3.0-or-later
"""Webhook pushes of published runs (D-0081, D-0173).

Each finished run of a publication makes one ``WebhookDelivery`` per active target. A delivery is a POST of JSON::

    {"event": "report.run", "publication": "<key>", "run": "<run uuid>", "meta": {...},
     "links": {"json": "https://.../api/v1/reports/<key>/runs/<uuid>.json", ...}, "data": {...}}

``data`` (the run in the JSON layout) is there only when the target asks for it and it is under
``REPORT_WEBHOOK_BODY_LIMIT`` bytes; otherwise the receiver fetches a link with its token. Headers:
``Idempotency-Key`` (the run's UUID: the same run is never pushed twice to one target, and a receiver can drop a
repeat), ``X-Open-AMS-Delivery`` and ``X-Open-AMS-Signature: t=<unix time>,v1=<hex HMAC-SHA256 of "<t>.<body>">``
with the target's secret. A 2xx answer is delivered; anything else is tried again after 1, 5, 30, 120 and 360 minutes,
then the delivery fails and waits in "Needs attention" (where staff can try it again).
"""

import datetime
import hashlib
import hmac
import logging
import time
import urllib.error
import urllib.request
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from open_ams.reporting import output as layout
from open_ams.reports.models import DeliveryState, PublishedRun, WebhookDelivery, WebhookTarget

log = logging.getLogger(__name__)

BACKOFF_MINUTES = (1, 5, 30, 120, 360)
TIMEOUT = 10
USER_AGENT = "open-ams-webhook/1"


def check_url(url: str) -> None:
    """Only https targets, except while developing (DEBUG)."""
    if not url.startswith("https://") and not (settings.DEBUG and url.startswith("http://")):
        raise ValidationError(_("A webhook URL must start with https://."))


def add_target(publication: Any, url: str, *, send_body: bool = False) -> WebhookTarget:
    check_url(url)
    target = WebhookTarget(publication=publication, url=url, send_body=send_body)
    target.full_clean()
    target.save()
    return target


def queue(run: PublishedRun) -> list[WebhookDelivery]:
    """One delivery per active target of the run's publication, sent when the transaction commits."""
    made = [
        WebhookDelivery.objects.get_or_create(target=target, run=run)[0]
        for target in run.publication.webhooks.filter(active=True)
    ]
    if made:
        from open_ams.reports.tasks import deliver_webhook

        for delivery in made:
            transaction.on_commit(lambda pk=delivery.pk: deliver_webhook.defer(delivery_id=pk))
    return made


def links(run: PublishedRun) -> dict[str, str]:
    base = settings.WAGTAILADMIN_BASE_URL.rstrip("/")
    key = run.publication.key
    return {
        fmt: base + reverse("api-v1:report_run_file", kwargs={"key": key, "run": run.uuid, "fmt": fmt})
        for fmt in ("json", "ndjson", "csv", "xlsx", "pdf")
    }


def payload(delivery: WebhookDelivery) -> bytes:
    from open_ams.reports import output, publishing

    run, target = delivery.run, delivery.target
    pub = run.publication
    result = publishing.stored(run)
    body: dict[str, Any] = {
        "event": "report.run",
        "publication": pub.key,
        "run": str(run.uuid),
        "meta": publishing.meta(pub, run, result) if result is not None else None,
        "links": links(run),
    }
    if target.send_body and result is not None:
        data = output.document(result, body["meta"])
        if len(layout.dumps(data).encode()) <= settings.REPORT_WEBHOOK_BODY_LIMIT:
            body["data"] = data
    return layout.dumps(body).encode()


def signature(secret: str, stamp: int, body: bytes) -> str:
    digest = hmac.new(secret.encode(), f"{stamp}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={stamp},v1={digest}"


def _post(url: str, body: bytes, headers: dict[str, str]) -> int:
    """POST and return the HTTP status; raises ``OSError`` when the target cannot be reached."""
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


def deliver(delivery_id: int) -> None:
    """Try one delivery that is due; on failure set the next try, or fail it after the last."""
    delivery = (
        WebhookDelivery.objects.select_related("target__publication", "run__publication")
        .filter(pk=delivery_id, state=DeliveryState.PENDING)
        .first()
    )
    if delivery is None or delivery.next_attempt_at > timezone.now():
        return
    target = delivery.target
    status, error = None, ""
    if not target.active:
        error = _("The target was turned off.")
    else:
        body = payload(delivery)
        headers = {
            "Content-Type": layout.JSON_TYPE,
            "User-Agent": USER_AGENT,
            "Idempotency-Key": str(delivery.run.uuid),
            "X-Open-AMS-Delivery": str(delivery.uuid),
            "X-Open-AMS-Signature": signature(target.secret, int(time.time()), body),
        }
        try:
            check_url(target.url)
            status = _post(target.url, body, headers)
        except ValidationError as problem:
            error = problem.messages[0]
        except OSError as problem:
            error = type(problem).__name__
    delivery.attempts += 1
    delivery.last_status, delivery.last_error = status, error[:200]
    if status is not None and 200 <= status < 300:
        delivery.state, delivery.delivered_at = DeliveryState.DELIVERED, timezone.now()
    elif delivery.attempts > len(BACKOFF_MINUTES) or not target.active:
        delivery.state = DeliveryState.FAILED
    else:
        delivery.next_attempt_at = timezone.now() + datetime.timedelta(minutes=BACKOFF_MINUTES[delivery.attempts - 1])
    delivery.save(update_fields=["attempts", "last_status", "last_error", "state", "delivered_at", "next_attempt_at"])
    log.info(
        "webhook delivery",
        extra={
            "fields": {
                "delivery": delivery.pk, "target": target.pk, "status": status, "state": delivery.state,
                "attempt": delivery.attempts,
            }
        },
    )  # fmt: skip


def due() -> list[int]:
    return list(
        WebhookDelivery.objects.filter(state=DeliveryState.PENDING, next_attempt_at__lte=timezone.now())
        .order_by("next_attempt_at", "pk")
        .values_list("pk", flat=True)[:200]
    )


def retry(delivery: WebhookDelivery) -> None:
    """Staff: try a failed delivery again (from the start of the backoff)."""
    delivery.state, delivery.attempts, delivery.next_attempt_at = DeliveryState.PENDING, 0, timezone.now()
    delivery.save(update_fields=["state", "attempts", "next_attempt_at"])
    from open_ams.reports.tasks import deliver_webhook

    transaction.on_commit(lambda: deliver_webhook.defer(delivery_id=delivery.pk))


def verify(secret: str, header: str, body: bytes, *, tolerance: int = 300) -> bool:
    """How a receiver checks a push (also used by the tests): the signature fits and is recent."""
    try:
        parts = dict(item.split("=", 1) for item in header.split(","))
        stamp = int(parts["t"])
    except KeyError, ValueError:
        return False
    if abs(time.time() - stamp) > tolerance:
        return False
    return hmac.compare_digest(signature(secret, stamp, body), header)
