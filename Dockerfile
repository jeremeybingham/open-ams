# SPDX-License-Identifier: AGPL-3.0-or-later
# One image for every role (D-0023): the command picks it.
#   web (default): gunicorn -c python:open_ams.gunicorn_conf open_ams.wsgi
#   worker:        django-admin worker
#   migrations:    django-admin migrate --noinput   (the migration job, D-0098)
# Build: docker build -t open-ams .   Settings come from the environment (src/open_ams/settings.py).
#
# Slim Debian with the official Python. The C in it comes inside the wheels in uv.lock (psycopg-binary with libpq,
# cryptography with OpenSSL, argon2-cffi-bindings with libargon2, Pillow and pillow-heif with their image
# libraries). The one exception is WeasyPrint (letters and certificates, D-0169): it calls Pango, HarfBuzz and
# fontconfig through ctypes, so the final stage installs them from Debian with one font family (D-0145); fontconfig
# keeps its per-user cache in /tmp (XDG_CACHE_HOME), the one writable place in the read-only Compose containers.

ARG PYTHON_IMAGE=python:3.14-slim-trixie

FROM ghcr.io/astral-sh/uv:0.12 AS uv

FROM ${PYTHON_IMAGE} AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/app/venv
WORKDIR /src
# Dependencies first, so a source change does not reinstall them.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project
COPY README.md LICENSE ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-editable
# Static files, collected once with every layer on; names carry a content hash (STORAGES in settings).
RUN DATABASE_URL=postgres://build@localhost/build SECRET_KEY=build-only OPEN_AMS_LAYERS=open_ams_realtor \
    STATIC_ROOT=/app/static DJANGO_SETTINGS_MODULE=open_ams.settings \
    /app/venv/bin/django-admin collectstatic --noinput --verbosity 0

FROM ${PYTHON_IMAGE}
LABEL org.opencontainers.image.title="open-ams" \
      org.opencontainers.image.description="Open-source association management system" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later" \
      org.opencontainers.image.source="https://github.com/jeremeybingham/open-ams"
# Debian security updates newer than the base image, and WeasyPrint's libraries and fonts. The base image's own
# pip (with its vendored packages) is not used at run time: the app has /app/venv. Removed so the image scan
# (D-0147) does not flag packages that never run.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/* \
 && rm -rf /usr/local/lib/python3.14/site-packages/pip* /usr/local/lib/python3.14/ensurepip /usr/local/bin/pip* \
 && groupadd --system --gid 10001 open-ams \
 && useradd --system --uid 10001 --gid open-ams --home-dir /app --no-create-home --shell /usr/sbin/nologin open-ams \
 && install -d -o open-ams -g open-ams /data/media
COPY --from=build /app /app
ENV PATH=/app/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=open_ams.settings \
    STATIC_ROOT=/app/static \
    MEDIA_ROOT=/data/media \
    XDG_CACHE_HOME=/tmp/cache
USER 10001:10001
WORKDIR /app
EXPOSE 8000
CMD ["gunicorn", "-c", "python:open_ams.gunicorn_conf", "open_ams.wsgi"]
