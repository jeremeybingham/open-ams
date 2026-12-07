# Installing open-ams on one server

This folder runs open-ams on one Linux server with Docker Compose ([D-0094](../../docs/decisions.md)). It is the
reference install for a small association. Six services, one run by hand and one for demo installs:

| Service | What it does |
|---|---|
| `db` | PostgreSQL 18, data in the `db` volume. Leave it out to use an outside PostgreSQL server (below). |
| `migrate` | Applies database migrations, then exits. `web` and `worker` start only once it has finished cleanly. |
| `web` | The app under gunicorn: staff shell, member portal, logins. Static files are served by the app (WhiteNoise). |
| `worker` | Background jobs and schedules: sending email, imports, nightly pruning. Same image as `web`. |
| `caddy` | HTTPS with automatic certificates (Let's Encrypt), HTTP sent to HTTPS, everything passed to `web`. |
| `backup` | Every night, an encrypted backup of the database and uploaded files, sent off the server (below). |
| `restore` | Run by hand only: restores a backup, as a test or for real (below). |
| `mailpit` | Demo and test installs only: a mail catcher that keeps every message instead of sending it ([Demo install](#demo-install)). |

Files in this folder: `compose.yaml` (the services), `Caddyfile` (the proxy), `env.example` (the settings to copy),
`backup.env.example` (the backup settings to copy), `mailpit.env.example` (the mail catcher's optional settings) and
`backup/` (the source of the backup service's image, which is published with each release; the server does not need
it).

## What you need

- A Linux server with at least **2 CPUs, 4 GB of memory and 40 GB of disk** (D-0094; measured by the load
  test, D-0151). Any distribution that runs Docker.
- **Docker Engine** with the Compose plugin (`docker compose version` prints 2.24 or later).
- A **domain name** for the install, such as `ams.example.org`, with a DNS `A` (and `AAAA`, if the server has IPv6)
  record pointing at the server.
- **Ports 80 and 443** open to the internet: Caddy needs port 80 to get and renew certificates.
- **Storage off the server for backups**: a bucket on S3-compatible storage (Amazon S3, Backblaze B2, Wasabi,
  Cloudflare R2, DigitalOcean Spaces and others) with keys that may read and write only that bucket.
- An **email service**: an SMTP server or a provider such as Postmark, Amazon SES, SendGrid, Mailgun or Brevo. The
  first login sends a confirmation code by email, so email has to work before anyone can log in. A demo install
  needs none: see [Demo install](#demo-install).

## Install

1. Put this folder on the server (for example in `/opt/open-ams`) and go there:

   ```sh
   sudo mkdir -p /opt/open-ams && sudo chown "$USER" /opt/open-ams && cd /opt/open-ams
   V=v0.2.0   # the release you are installing
   curl -fsSL --remote-name-all "https://raw.githubusercontent.com/jeremeybingham/open-ams/$V/deploy/compose/"{compose.yaml,Caddyfile,env.example,backup.env.example,mailpit.env.example}
   ls   # compose.yaml, Caddyfile and three .example files
   ```

   Take the files from the same release as the images you run (step 2), not from `main`, which may already expect
   a newer image. (Or copy the whole folder from a checkout of that release.)

2. Make the settings file and fill in every `CHANGE_ME` and every `example.org` value:

   ```sh
   cp env.example .env && chmod 600 .env
   openssl rand -hex 24   # a value for POSTGRES_PASSWORD
   openssl rand -hex 32   # a value for SECRET_KEY
   nano .env
   ```

   Set up backups in `backup.env` too (see [Backups](#backups)); to start without them for now, change
   `COMPOSE_PROFILES=db,backup` to `COMPOSE_PROFILES=db` and set `OPEN_AMS_BACKUP_CHECK=false`.

   `OPEN_AMS_DOMAIN`, `ALLOWED_HOSTS` and `OPEN_AMS_BASE_URL` name the same address. Set `OPEN_AMS_IMAGE` to a
   release tag (`ghcr.io/jeremeybingham/open-ams:0.2.0`) rather than `latest`, so an upgrade happens only when you
   change it, and `OPEN_AMS_BACKUP_IMAGE` to the same tag (`ghcr.io/jeremeybingham/open-ams-backup:0.2.0`). To check
   the images were built by this project, see [Checking an image](#checking-an-image). Every other setting the app reads is listed at the top of `src/open_ams/settings.py`.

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

5. Set up the association and the first staff account (D-0206). While this is not done, `migrate` prints a
   one-time setup link:

   ```sh
   docker compose logs migrate        # the line with https://<your domain>/setup/?token=...
   ```

   Open it, enter the association's details (name, email, phone, website, postal address) and the first staff
   member's name and email address, and save. That account gets the Executive role and a person record, and you are
   logged in. A password is optional: without one, the account signs in with a code sent by email. You then set up a
   second factor (an authenticator app or a passkey): every staff login needs one (D-0078). The association's
   address, phone and email also fill the website footer while it is blank. Once setup is done the link stops
   working and `/setup/` answers "not found"; the details are then changed on the association's organization page.

   - The link works until setup is done or the next `migrate` (every `docker compose up`) prints a new one. Lost it?
     `docker compose exec web django-admin setup_link` prints a fresh one.
   - **Or set it all in `.env`** (the "First-run setup" block in `env.example`): `OPEN_AMS_ASSOCIATION_NAME` and the
     other `OPEN_AMS_ASSOCIATION_*` lines make the association, and `OPEN_AMS_ADMIN_EMAIL`, `_GIVEN_NAME` and
     `_FAMILY_NAME` the first staff account (no password: it signs in with an emailed code). With both, setup is done
     at the first start and no link is printed. You can set only some of them and enter the rest on the screen.
   - **What `.env` sets wins.** Those details are written again at every start and show locked on the setup screen
     and the organization page; to change one, change `.env` and run `docker compose up -d --wait`.
   - `OPEN_AMS_SETUP_TOKEN` fixes the link's token for scripted installs. `OPEN_AMS_ASSOCIATION` (an organization's
     UUID) still overrides the stored choice, for installs set up before this step existed.
   - An account made with `createsuperuser` before setup can be finished on the screen: enter the same email address.

## Demo install

A demo or test install runs on invented data (`demo_data`) and needs no mail provider: the `demo` profile adds
[Mailpit](https://mailpit.axllent.org), a mail catcher that keeps every message the app sends in an inbox on the
server and sends none of them on. Logins need an emailed code (D-0141), and the demo people and the two demo logins
all have `example.org` addresses, so this is how you log in. Never use it for real members.

1. **Profile and email settings.** In `.env`, set `COMPOSE_PROFILES=db,demo` (add `backup` if you want backups),
   comment out the email lines and use the demo email block from `env.example` instead:

   ```sh
   OPEN_AMS_FROM_EMAIL=noreply@demo.invalid
   EMAIL_BACKEND=smtp
   EMAIL_HOST=mailpit
   EMAIL_PORT=1025
   EMAIL_USE_TLS=false
   EMAIL_HOST_USER=
   EMAIL_HOST_PASSWORD=
   ```

   To show the demo's public website at `/` (pages, news, a contact form, the member directory and a theme), also
   set `OPEN_AMS_WEBSITE=true`; without it `/` goes to the member portal.

   Then `docker compose up -d --wait`. `web` and `worker` wait for Mailpit to be ready.

2. **Demo data first.** `demo_data` only fills an empty database, so run it before anything else writes to it
   (the test message below is stored as a message record):

   ```sh
   docker compose exec web django-admin demo_data --members 1000
   ```

   It stores the demo association as this install's and finishes the first-run setup, so ignore the setup link
   `migrate` printed, and leave the `OPEN_AMS_ASSOCIATION_*` and `OPEN_AMS_ADMIN_*` lines unset: they would put
   records in the database before `demo_data` runs.

3. **Test message.** `docker compose exec web django-admin send_test_message test@example.org`, then open the
   inbox (next step): the message is there within a few seconds.

4. **Open the inbox** through an SSH tunnel from your own computer, then go to `http://localhost:8025`:

   ```sh
   ssh -L 8025:localhost:8025 you@server
   ```

5. **Log in** at `https://<your domain>/admin/` as `demo-staff@example.org`, or at `/portal/` as
   `demo-member@example.org`. Neither has a password, so the password form fails: use the **Send me a sign-in code**
   link and read the code in the inbox (same browser). Staff then set up a second factor (an authenticator app or a
   passkey; D-0078) and land in the staff shell; a staff login with a member record of its own also has a **Staff
   admin** link in the portal. Without `OPEN_AMS_WEBSITE`, `/` goes to the portal, so start at `/admin/` or
   `/portal/`. For a staff account of your own, run
   `createsuperuser --email <any address>` as in [Install](#install) and read its code in the inbox too.

**The inbox holds login codes: anyone who can open it can log in as anyone.** That is why Mailpit's web inbox is
published only on the server's loopback address (`127.0.0.1:8025`) and not through Caddy: keep it that way, and keep
SSH to the server limited to the people who may log in as anyone. Mailpit keeps the last 5,000 messages, across
restarts, in the `mailpit` volume.

### Sending some messages to your real address (optional)

Mailpit can send messages for chosen addresses on to a real SMTP server, so your own account's codes reach your own
mailbox, while every demo person's mail stays in the inbox. Make your account with your real address
(`createsuperuser --email you@example.com`), then:

```sh
cp mailpit.env.example mailpit.env && chmod 600 mailpit.env
nano mailpit.env    # MP_SMTP_RELAY_MATCHING='^you@example\.com$' and the MP_SMTP_RELAY_* lines for your SMTP server
docker compose up -d --wait
```

`MP_SMTP_RELAY_MATCHING` is a regular expression on the recipient (`^(you@example\.com|colleague@example\.net)$` for
two); matching messages are sent on and also kept in the inbox. Real mail servers refuse the demo sender
`noreply@demo.invalid`, so set `MP_SMTP_RELAY_OVERRIDE_FROM` to an address your SMTP account may send as. Any SMTP
account works: your mail provider's (Gmail and others need an app password) or Amazon SES's SMTP credentials with a
verified sender. `mailpit.env.example` also shows the other choice, a copy of **every** message to fixed addresses
(`MP_SMTP_FORWARD_*`); after `demo_data` that is a lot of mail. `docker compose logs mailpit` shows each relay and
any error from the SMTP server.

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
   settings (D-0098). Take a backup first: `docker compose exec backup open-ams-backup now`.
2. Set `OPEN_AMS_IMAGE` and `OPEN_AMS_BACKUP_IMAGE` in `.env` to the new tag, then:

   ```sh
   docker compose pull
   docker compose up -d --wait
   ```

   The `migrate` service runs the new migrations before the new `web` and `worker` start; no upgrade needs a manual
   SQL step (D-0098). If `migrate` fails, `docker compose logs migrate` says why and the new `web` and `worker` do
   not start. Each migration runs in its own transaction, so a failed one leaves nothing half done; restore the backup
   only if the release notes say a migration cannot be undone.
3. When the release notes say `Caddyfile` or `compose.yaml` changed, fetch the new file from the release tag. If you
   added your own routes or services to it, keep a copy first and carry them over (services of your own are better
   kept in `compose.override.yaml`, which upgrades never touch).

## Backups

The `backup` service (D-0097, D-0146) makes one backup a night at `OPEN_AMS_BACKUP_AT` (01:30 by default, in
`OPEN_AMS_TIME_ZONE`): a dump of the database, the row count of every table and the uploaded files, in one file
encrypted with the association's **public key** ([age](https://age-encryption.org)) before it leaves the server. Only
the **private key** opens it, and that key never goes on the server: if the server is lost or broken into, the backups
stay unreadable. Backups go to `daily/` in the bucket (the last 30 kept) and the first of each month also to
`monthly/` (the last 12 kept).

### Set up

1. **Make the key pair** on a computer the association controls (not the server), with age installed
   (`apt install age`, `brew install age`, or from age-encryption.org):

   ```sh
   age-keygen -o open-ams-backup-key.txt
   ```

   It prints the public key (`age1...`). Keep `open-ams-backup-key.txt` in two safe places, such as a password
   manager and a printed copy in the office safe. **Without it no backup can be restored.**

2. **Fill in `backup.env`** on the server:

   ```sh
   cp backup.env.example backup.env && chmod 600 backup.env
   nano backup.env
   ```

   Set `OPEN_AMS_BACKUP_REMOTE` to `offsite:` and your bucket (and a folder in it), the `RCLONE_CONFIG_OFFSITE_*`
   lines to your storage's endpoint, region and keys, and `OPEN_AMS_BACKUP_AGE_RECIPIENTS` to the public key. Other
   storage than S3 works too: any [rclone](https://rclone.org/docs/) remote, set up with `RCLONE_CONFIG_OFFSITE_*`
   variables. Turn on versioning or object lock on the bucket if your storage has it, so a deleted backup can be got
   back.

3. **Start it and make the first backup now** rather than waiting for the night:

   ```sh
   docker compose up -d --wait
   docker compose exec backup open-ams-backup now
   docker compose exec backup open-ams-backup list
   ```

4. **Test a restore** (next section) with the private key, so you know the key and the backups work.

`OPEN_AMS_BACKUP_CHECK=true` in `.env` makes the app watch for missed backups: each morning at 08:00 it logs an error
when no backup succeeded for a day, and a warning when no test restore was run for three months. With monitoring
set up, alert on `open_ams_backup_missed` being 1 in `/metrics`. `docker compose logs backup` shows each run.

### Test restore (every quarter)

D-0097 asks for a test restore every three months. It restores a backup into a scratch database next to the live one,
checks the row count of every table and the number and size of the files against the backup, prints the result and
removes the scratch database again. The live data is not touched. From the computer that holds the key:

```sh
ssh you@server 'cd /opt/open-ams && docker compose run --rm -T restore --test latest' < open-ams-backup-key.txt
```

The key is sent over SSH into the restore container and is not stored on the server. Instead of `latest`, name a
backup from `open-ams-backup list` (a monthly one too). The report ends with `RESTORE TEST PASSED`, or
`RESTORE TEST FAILED` and the tables that differ. Each test restore is recorded; the app reminds you when the last
one is more than 92 days old.

### Restore for real

This replaces the live database and uploaded files with the backup: everything since the backup is lost.

```sh
docker compose stop web worker
ssh you@server 'cd /opt/open-ams && docker compose run --rm -T restore --live latest --yes' < open-ams-backup-key.txt
docker compose up -d --wait
```

The restore refuses to run while `web` or `worker` are connected, and without `--yes`. It downloads and decrypts the
backup before it changes anything, so a wrong key or a broken file stops it with the live data intact. Then it checks
the restored data the same way as a test restore. `up` runs `migrate` again, which brings the restored database up to
the installed release.

**On a new server** (the old one is gone): install as above with the same `.env` and `backup.env` (keep copies of
both somewhere safe, apart from the key), start only the database (`docker compose up -d --wait db`), restore with
`--live`, then `docker compose up -d --wait`.

## Public website (optional)

open-ams can serve the association's public website: pages edited in the staff shell under **Pages**, served at
`/` (D-0185). It is off by default: `/` then sends visitors to the member portal at `/portal/`, and the page
screens are hidden from the staff menus, so an association that keeps its own website links to the portal.

To turn it on, add `OPEN_AMS_WEBSITE=true` to `.env` and run `docker compose up -d --wait`. Nothing else changes:
the home page and the site exist on every install (a migration makes them), Caddy needs no change, and the portal,
staff shell, logins, API and `/check/` keep their addresses. Staff then edit the home page under **Pages**. To turn
it off again, remove the line and run the same command; pages are kept, just not served.

One public site per install is supported. Members-only pages and the directory come with the rest of v0.3
(`docs/plan/12-roadmap.md`, 10.15).

**Caching (#132).** A public page shown to a visitor who is not signed in is kept in a page cache (a table in the
database) for up to `OPEN_AMS_WEBSITE_PAGE_CACHE_SECONDS` (600; `0` turns it off) and sent with
`Cache-Control: public, max-age=60` (`OPEN_AMS_WEBSITE_MAX_AGE`) and `Vary: Cookie`. The cache is emptied whenever
staff publish, unpublish or move a page, change a menu, the footer, the theme, an image, a document or a redirect, or
change what a page's blocks show (groups, people, published reports). Members-only pages, form pages, pages with a
query string and everything shown to someone signed in are never kept and say `Cache-Control: private`.

**A CDN in front (optional).** Nothing needs one; a small association is served well by Caddy alone. To put one in
front (Cloudflare, Bunny, CloudFront), point it at this server and set `OPEN_AMS_TRUSTED_PROXY_COUNT` to count it
too. Let it cache `/static/` (names carry a content hash; cache for good) and `/media/images/` (a day). For pages,
either let it follow `Cache-Control` and bypass its cache whenever the request carries the `sessionid` cookie, or
do not cache pages at all; never cache `/portal/`, `/accounts/`, `/admin/`, `/api/` or `/documents/`. It cannot be
told when a page changes, so a published change shows there after up to `OPEN_AMS_WEBSITE_MAX_AGE` seconds.

The logo, colours and fonts of the portal and the website are set in the staff shell under **Settings → Theme**,
with or without the website. For your own templates, see [`docs/theming.md`](../../docs/theming.md) ("Template
overrides"): a directory mounted with a `compose.override.yaml` and `OPEN_AMS_TEMPLATES_DIR` in `.env`.

## Reporting views for outside tools (optional)

For Metabase, Power BI, Excel Power Query and similar (D-0073, D-0176). Off unless you turn it on.

1. Choose the staff role whose view of the data the tool gets (Settings, Groups in the admin). The views hold only
   the fields and rows a staff member with just that role sees, so a role made for the purpose is best. Roles limited
   to a member's own record cannot be used.
2. Build the views:

   ```sh
   docker compose exec web django-admin reporting_views enable --role "Read-only"
   ```

   This makes a `reporting` schema with one view per kind of record and a database role `open_ams_reporting`
   (no login) that may read those views and nothing else.
3. Make a login for the tool and give it the role (use your own name for it; `\password` asks for the password so
   it stays out of the shell history):

   ```sh
   docker compose exec db psql -U open_ams -d open_ams
   CREATE ROLE metabase LOGIN IN ROLE open_ams_reporting;
   ALTER ROLE metabase SET search_path = reporting;
   \password metabase
   ```

4. Let the tool reach the database. The `db` service publishes no port. Either run the tool in this Compose project
   (a `compose.override.yaml` service on the same network connects to host `db`, port 5432), or publish the port on
   the server's loopback only and reach it through an SSH tunnel (`ssh -L 5432:localhost:5432 SERVER`):

   ```yaml
   # compose.override.yaml
   services:
     db:
       ports: ["127.0.0.1:5432:5432"]
   ```

The views are rebuilt after every upgrade, every night and soon after the role's permissions change; do not build
your own views on them, as a rebuild drops those. `reporting_views list` shows when they were last built and any
error, `reporting_views columns` prints every view and column (the same list is in the view `reporting._columns`),
and `reporting_views disable --schema reporting` removes them (drop the login role yourself). For a second set with
more fields, run `enable` again with another role and `--schema reporting_NAME`. With an outside PostgreSQL server
whose `open_ams` user may not create roles, `enable` prints the `CREATE ROLE` line for the administrator to run.

## Using an outside PostgreSQL server

Remove the `COMPOSE_PROFILES=db` line from `.env` (the `db` service then does not run) and set `DATABASE_URL` to the
server, for example `postgres://open_ams:PASSWORD@db.example.org:5432/open_ams?sslmode=require`. The database must
be PostgreSQL 18 and the user must own the database (migrations create tables, functions and triggers). The `migrate`
service starts as soon as you run `docker compose up`.

## How it is put together

- **One image** for `migrate`, `web` and `worker` (D-0023, D-0145): slim Debian with Python 3.14, the app and its
  locked dependencies, static files collected at build time with content-hashed names. It runs as a non-root user
  (uid 10001); the services run with a read-only file system, no Linux capabilities and a temporary `/tmp`.
- **Files:** uploads (Wagtail images and documents, evidence, letters, report results) are in the `media` volume,
  shared by `web` and `worker`. Caddy serves image renditions (`/media/images/`) straight from the volume; original
  uploads are not served, and documents go through the app, which checks who may read them.
- **Files in a bucket instead (optional, #132):** set `OPEN_AMS_S3_BUCKET` and the lines under it in `env.example`
  (Amazon S3, Backblaze B2, Wasabi, Cloudflare R2, MinIO). Keep the bucket **private**: nothing links to it; the app
  reads files from it and answers image renditions at its own `/media/images/` (Caddy passes on those it does not
  find on the volume), so pages and the Content Security Policy do not change. Give the key rights on that bucket
  only. Switching an install that already has files: copy the volume's contents into the bucket first (for example
  `rclone copy`), then set the variables and run `docker compose up -d --wait`. **Backups:** the nightly backup holds
  the database and the volume only, so with a bucket the files need the bucket's own protection: turn on versioning
  (or object lock) with a lifecycle rule keeping old versions 30 days, or copy it nightly to a second bucket
  (`rclone sync`). A restore then needs the database from the backup and the bucket as it was at that time.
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
checks it answers, makes a backup, test-restores and live-restores it, and removes it and its volumes again. CI runs the same script on every pull request.

Release images are published on GHCR from v0.1.0 on. To run a commit that is not released (or before v0.1.0 is out),
build the images yourself (`docker build -t open-ams:dev .` and `docker build -t open-ams-backup:local backup` in this folder of a
checkout) and set `OPEN_AMS_IMAGE` and `OPEN_AMS_BACKUP_IMAGE` to the tags you built.

## Checking an image

Each release image is scanned for known vulnerabilities, signed with [cosign](https://docs.sigstore.dev) by this
repository's release workflow, and carries its software bill of materials (SBOM, SPDX JSON) as a signed attestation
(D-0147). To check an image before you run it, with cosign installed:

```sh
cosign verify ghcr.io/jeremeybingham/open-ams:0.2.0 \
  --certificate-identity-regexp '^https://github\.com/jeremeybingham/open-ams/\.github/workflows/release\.yml@refs/tags/v' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

The same with `open-ams-backup`. The SBOM: `cosign verify-attestation --type spdxjson` with the same options, or
download it from the release run's files.
