# SPDX-License-Identifier: AGPL-3.0-or-later
"""gunicorn settings for the web role of the container image (D-0023, D-0144).

Used as ``gunicorn -c python:open_ams.gunicorn_conf open_ams.wsgi``. Environment: ``WEB_CONCURRENCY`` (worker
processes; gunicorn's own variable, default 3), ``OPEN_AMS_WEB_PORT`` (default 8000), ``OPEN_AMS_WEB_TIMEOUT``
(seconds a request may take, default 60), ``PROMETHEUS_MULTIPROC_DIR`` (default ``/tmp/prometheus``; set
here, for the web processes only).

Several worker processes share request counts through ``PROMETHEUS_MULTIPROC_DIR``: the directory is emptied when
gunicorn starts (counts from an earlier run would be added in), and a worker's files are marked dead when it exits.
"""

import os
import shutil
from pathlib import Path

os.environ.setdefault("PROMETHEUS_MULTIPROC_DIR", "/tmp/prometheus")  # read by the workers' prometheus_client

bind = f"0.0.0.0:{os.environ.get('OPEN_AMS_WEB_PORT') or 8000}"
workers = int(os.environ.get("WEB_CONCURRENCY") or 3)
timeout = int(os.environ.get("OPEN_AMS_WEB_TIMEOUT") or 60)
# The app writes one JSON access line per request (open_ams.observability); gunicorn's own would repeat it with paths.
accesslog = None
errorlog = "-"
# Whether a request came over HTTPS is Django's call (OPEN_AMS_TRUST_FORWARDED_PROTO), not gunicorn's.
forwarded_allow_ips = ""
control_socket_disable = True  # gunicorn's control socket is not used; the image's file system is read-only
worker_tmp_dir = "/dev/shm"  # heartbeat files in memory, not on a slow or read-only disk


def on_starting(server) -> None:
    directory = os.environ["PROMETHEUS_MULTIPROC_DIR"]
    shutil.rmtree(directory, ignore_errors=True)
    Path(directory).mkdir(parents=True, exist_ok=True)


def child_exit(server, worker) -> None:
    from prometheus_client import multiprocess

    multiprocess.mark_process_dead(worker.pid)
