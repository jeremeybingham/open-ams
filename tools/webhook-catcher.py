#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A local receiver for published-report webhooks (D-0173, #112), for development only.

    uv run python tools/webhook-catcher.py [--port 8090] [--secret SECRET] [--status 200]

Listens on 127.0.0.1, prints each POST (the open-ams headers and the JSON body) and answers ``--status``, so a
non-2xx answer can exercise the retries. With ``--secret`` (the target's secret, shown on the publication's staff
screen) it checks ``X-Open-AMS-Signature`` the way a real receiver should. Point a publication's webhook target at
``http://localhost:8090/`` (``http://`` is allowed only while DEBUG is on) and run the worker. Standard library only.
"""

import argparse
import contextlib
import hashlib
import hmac
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HEADERS = ("Content-Type", "User-Agent", "Idempotency-Key", "X-Open-AMS-Delivery", "X-Open-AMS-Signature")


def signature_ok(secret: str, header: str, body: bytes) -> bool:
    """True when ``t=<stamp>,v1=<hex>`` is the HMAC-SHA256 of ``"<stamp>.<body>"`` with the secret."""
    parts = dict(part.split("=", 1) for part in header.split(",") if "=" in part)
    if "t" not in parts or "v1" not in parts:
        return False
    expected = hmac.new(secret.encode(), f"{parts['t']}.".encode() + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, parts["v1"])


def make_handler(secret: str | None, status: int, limit: int) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            print(f"\n== POST {self.path} ({len(body)} bytes) -> {status}", flush=True)
            for name in HEADERS:
                if name in self.headers:
                    print(f"{name}: {self.headers[name]}")
            if secret is not None:
                good = signature_ok(secret, self.headers.get("X-Open-AMS-Signature", ""), body)
                print(f"signature: {'ok' if good else 'BAD'}")
            try:
                text = json.dumps(json.loads(body), indent=2)
            except ValueError:
                text = body.decode(errors="replace")
            print(text if len(text) <= limit else text[:limit] + f"\n... ({len(text) - limit} more characters)")
            sys.stdout.flush()
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, format: str, *args: object) -> None:  # the access line is printed above
            pass

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--secret", help="the target's secret; checks X-Open-AMS-Signature")
    parser.add_argument("--status", type=int, default=200, help="the HTTP status to answer (default 200)")
    parser.add_argument("--limit", type=int, default=4000, help="characters of body to print (default 4000)")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(args.secret, args.status, args.limit))
    print(f"webhook catcher on http://localhost:{args.port}/ (Ctrl-C stops)", flush=True)
    with contextlib.suppress(KeyboardInterrupt):
        server.serve_forever()


if __name__ == "__main__":
    main()
