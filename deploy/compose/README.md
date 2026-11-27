# Installing open-ams on one server

This folder runs open-ams on one Linux server with Docker Compose ([D-0094](../../docs/decisions.md)). It is the
reference install for a small association. Five services:

| Service | What it does |
|---|---|
| `db` | PostgreSQL 18, data in the `db` volume. Leave it out to use an outside PostgreSQL server (below). |
| `migrate` | Applies database migrations, then exits. `web` and `worker` start only once it has finished cleanly. |
| `web` | The app under gunicorn: staff shell, member portal, logins. Static files are served by the app (WhiteNoise). |
| `worker` | Background jobs and schedules: sending email, imports, nightly pruning. Same image as `web`. |
| `caddy` | HTTPS with automatic certificates (Let's Encrypt), HTTP sent to HTTPS, everything passed to `web`. |

Files in this folder: `compose.yaml` (the services), `Caddyfile` (the proxy), `env.example` (the settings to copy).

## What you need

- A Linux server with at least **2 CPUs, 4 GB of memory and 40 GB of disk** (D-0094; to be confirmed by the load
  test). Any distribution that runs Docker.
- **Docker Engine** with the Compose plugin (`docker compose version` prints 2.24 or later).
- A **domain name** for the install, such as `ams.example.org`, with a DNS `A` (and `AAAA`, if the server has IPv6)
  record pointing at the server.
- **Ports 80 and 443** open to the internet: Caddy needs port 80 to get and renew certificates.
- An **email service**: an SMTP server or a provider such as Postmark, Amazon SES, SendGrid, Mailgun or Brevo. The
  first login sends a confirmation code by email, so email has to work before anyone can log in.

## Install

1. Put this folder on the server (for example in `/opt/open-ams`) and go there:

   ```sh
   sudo mkdir -p /opt/open-ams && sudo chown "$USER" /opt/open-ams && cd /opt/open-ams
   curl -fsSLO https://raw.githubusercontent.com/jeremeybingham/open-ams/main/deploy/compose/{compose.yaml,Caddyfile,env.example}
   ```

   (Or copy `compose.yaml`, `Caddyfile` and `env.example` from a checkout of the release you are installing.)

2. Make the settings file and fill in every `CHANGE_ME` and every `example.org` value:

   ```sh
   cp env.example .env && chmod 600 .env
   openssl rand -hex 24   # a value for POSTGRES_PASSWORD
   openssl rand -hex 32   # a value for SECRET_KEY
   nano .env
   ```

   `OPEN_AMS_DOMAIN`, `ALLOWED_HOSTS` and `OPEN_AMS_BASE_URL` name the same address. Set `OPEN_AMS_IMAGE` to a
   release tag (`ghcr.io/jeremeybingham/open-ams:0.1.0`) rather than `latest`, so an upgrade happens only when you
   change it. Every other setting the app reads is listed at the top of `src/open_ams/settings.py`.

3. Start it:

   ```sh
   docker compose up -d --wait
   docker compose ps
   ```

   `--wait` returns once `web` answers its readiness check (`/readyz`: the database answers and every migration is
   applied) and Caddy is up. The first start takes a minute or two while Caddy gets the certificate. `migrate`
   shows as exited: that is expected.

4. Check email with a test message (the worker sends it within a few seconds):

   ```sh
   docker compose exec web django-admin send_test_message you@example.org
   ```

5. Make the first staff account:

   ```sh
   docker compose exec web django-admin createsuperuser --email you@example.org
   ```

   Then open `https://<your domain>/admin/` and log in. You get a code by email to confirm the address, then you
   set up a second factor (an authenticator app or a passkey): every staff login needs one (D-0078).

## Everyday commands

Run these in the install folder.

| To | Run |
|---|---|
| See the services and their health | `docker compose ps` |
| Read the logs (one JSON object per line, no personal data; D-0099) | `docker compose logs -f web worker` |
| Run a management command | `docker compose exec web django-admin <command>` |
| Stop everything (data stays in the volumes) | `docker compose down` |
| Start again | `docker compose up -d --wait` |

## Upgrade

1. Read the release notes (`CHANGELOG.md`) for the new version: they list every migration, slow ones and changed
   settings (D-0098). Take a backup first.
2. Set `OPEN_AMS_IMAGE` in `.env` to the new tag, then:

   ```sh
   docker compose pull
   docker compose up -d --wait
   ```

   The `migrate` service runs the new migrations before the new `web` and `worker` start; no upgrade needs a manual
   SQL step (D-0098). If `migrate` fails, `docker compose logs migrate` says why and the new `web` and `worker` do
   not start. Each migration runs in its own transaction, so a failed one leaves nothing half done; restore the backup
   only if the release notes say a migration cannot be undone.

## Backups

Not yet built: the backup service and restore script come with #29 (D-0097). Until then, a manual copy:

```sh
docker compose exec -T db pg_dump -U open_ams -Fc open_ams > open_ams-$(date +%F).dump
docker compose cp web:/data/media ./media-$(date +%F)
```

Keep copies off the server.

## Using an outside PostgreSQL server

Remove the `COMPOSE_PROFILES=db` line from `.env` (the `db` service then does not run) and set `DATABASE_URL` to the
server, for example `postgres://open_ams:PASSWORD@db.example.org:5432/open_ams?sslmode=require`. The database must
be PostgreSQL 18 and the user must own the database (migrations create tables, functions and triggers). The `migrate`
service starts as soon as you run `docker compose up`.

## How it is put together

- **One image** for `migrate`, `web` and `worker` (D-0023, D-0145): slim Debian with Python 3.14, the app and its
  locked dependencies, static files collected at build time with content-hashed names. It runs as a non-root user
  (uid 10001); the services run with a read-only file system, no Linux capabilities and a temporary `/tmp`.
- **Files:** uploads (Wagtail images and documents) are in the `media` volume, shared by `web` and `worker`. Caddy
  serves image renditions (`/media/images/`) straight from the volume; original uploads are not served, and documents
  go through the app, which checks who may read them.
- **Health checks:** Compose checks `web` with `/readyz`. `/healthz` answers as long as the process runs, for checks
  that should not restart `web` while the database is down. Both are answered before the host check, over plain HTTP
  inside the Compose network (D-0144).
- **Metrics:** set `OPEN_AMS_METRICS_TOKEN` and point a Prometheus scraper at `https://<your domain>/metrics` with
  that bearer token. The web processes share their counts through a directory gunicorn empties at start.
- **Request IDs:** Caddy gives each request an ID (`X-Request-ID`); the app writes it on its log lines and sends it
  back, so a complaint about one request can be found in the logs.
- **Web processes:** `WEB_CONCURRENCY` (default 3); about two per CPU.

Trying it on your own machine, from a checkout: build the image with `docker build -t open-ams:dev .`, then
`tools/compose-smoke.sh` starts this Compose setup on `https://localhost` (with a certificate Caddy makes for itself),
checks it answers, and removes it and its volumes again. CI runs the same script on every pull request.

There is no published image yet: release images on GHCR come with #30. Until then build it yourself and set
`OPEN_AMS_IMAGE` to the tag you built.
