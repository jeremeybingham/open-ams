# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/webhook-catcher.py (#112) checks signatures the way the app makes them (D-0173), and prints a real push."""

import importlib.util
import io
import threading
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer
from pathlib import Path

from open_ams.reports import webhooks

PATH = Path(__file__).resolve().parents[2] / "tools" / "webhook-catcher.py"
spec = importlib.util.spec_from_file_location("webhook_catcher", PATH)
catcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catcher)


def test_a_signature_made_by_the_app_is_accepted_and_a_changed_body_is_not():
    body = b'{"event": "report.run"}'
    header = webhooks.signature("s3cret", 1764300000, body)
    assert catcher.signature_ok("s3cret", header, body)
    assert not catcher.signature_ok("s3cret", header, body + b" ")
    assert not catcher.signature_ok("other", header, body)
    assert not catcher.signature_ok("s3cret", "", body)


def test_it_answers_the_chosen_status_and_prints_the_push():
    server = ThreadingHTTPServer(("127.0.0.1", 0), catcher.make_handler("s3cret", 503, 4000))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    body = b'{"event": "report.run", "publication": "demo"}'
    headers = {"Content-Type": "application/json", "X-Open-AMS-Signature": webhooks.signature("s3cret", 1, body)}
    out = io.StringIO()
    try:
        with redirect_stdout(out):
            status = webhooks._post(f"http://127.0.0.1:{server.server_port}/", body, headers)
    finally:
        server.shutdown()
        server.server_close()
    assert status == 503
    printed = out.getvalue()
    assert "signature: ok" in printed
    assert '"publication": "demo"' in printed
