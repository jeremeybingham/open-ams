# Set up a demo system

A demo system runs open-ams on an **invented association**: made-up people, organizations, groups, memberships,
applications, requirements and a small public website. Use it to try the system, train staff or take screenshots.
**Never put real member data in a demo system.**

There are two ways to run one:

| | On your own computer (from a checkout) | On a server (Docker Compose) |
|---|---|---|
| Good for | Trying it alone, development, screenshots | Showing it to others over the internet |
| You need | Linux, macOS or Windows with WSL; Docker; `uv`; optionally `just` | A Linux server with Docker, a domain name, ports 80 and 443 open |
| Address | `http://localhost:8000` | `https://<your domain>` |
| Email | Caught by Mailpit at `http://localhost:8025` | Caught by Mailpit, reached through an SSH tunnel |
| Time | About 10 minutes | About 30 minutes |

Both ways send no real email: every message, including the sign-in codes, lands in **Mailpit**, a mail catcher with
a web inbox. That is how you log in to a demo, because the demo logins have no password.

## On your own computer

### What you need

- **Docker** with the Compose plugin (`docker compose version` works). It runs the database (PostgreSQL 18) and
  Mailpit.
- **uv**, which installs Python 3.14 and every package the app needs: see
  [docs.astral.sh/uv](https://docs.astral.sh/uv/).
- **git**, to get the code.
- **just** (optional): a command runner. Each `just` command below is a short line you can also type by hand; the
  table in [Without `just`](#without-just) gives the long forms.
- Ports **5432** (database), **1025** and **8025** (Mailpit) and **8000** (the app) free on your computer.

### Steps

1. **Get the code and its packages.**

   ```sh
   git clone https://github.com/jeremeybingham/open-ams.git
   cd open-ams
   uv sync
   ```

2. **Fill a fresh database with the demo association.**

   ```sh
   just demo
   ```

   This starts the database and Mailpit, empties the dev database, applies the migrations and builds an association
   with 200 members. For more, give a number: `just demo 1000`. It takes about a minute and ends by listing what it
   made, then the association and the two demo logins:

   ```text
   ...
   website pages: 15
   work queue items assigned: 7
   association: Riverbend Area Association (stored as this install's, D-0206)
   staff user: demo-staff@example.org (no password; log in with an emailed code)
   member user: demo-member@example.org (no password; log in with an emailed code at /portal/)
   ```

   The demo association is stored as this install's, so the first-run setup ([Set up a new install](02-first-run-setup.md))
   is already done: there is nothing to set in the environment.

   **`just demo` deletes everything in the dev database.** That is what you want for a demo; it is also how you start
   again later.

3. **Start the app.**

   ```sh
   just dev
   ```

   This runs the web server and the background worker together. The worker sends the email (including sign-in codes),
   so keep it running. Leave this terminal open; **Ctrl-C** stops both.

4. **Open the inbox** at `http://localhost:8025` in a browser tab. Keep it open: the sign-in codes arrive there.

5. **Log in as staff.**

   1. Go to `http://localhost:8000/admin/`. You are sent to the login page.
   2. The demo logins have no password, so do not use the password form. Choose **Send me a sign-in code**, enter
      `demo-staff@example.org` and send.

      ![The login page, with the link to send a sign-in code](images/g1-02-login.png)

   3. In the Mailpit tab, open the newest message and copy the code (it looks like `ABCD-EFGH`).

      ![Mailpit with the sign-in code message open](images/g1-03-mailpit.png)

   4. Back in the first tab, enter the code. Use the same browser: the code works only there.

      ![The page asking for the emailed code](images/g1-04-code.png)

6. **Set up a second factor.** Every staff login needs one, even in a demo. The first time, you land on a page that
   says so: **Activate** under **Authenticator App**, or **Add** under **Security Keys** for a passkey (your computer's
   fingerprint reader, PIN or a security key).

   ![The page asking a new staff login to set up a second factor](images/g1-05-second-factor.png)

   For an authenticator app:

   1. Choose **Activate** under **Authenticator App**.
   2. You are asked to confirm it is you: a second code is emailed (it is in Mailpit, like the first). Enter it.
   3. Scan the QR code with an app such as Google Authenticator, Microsoft Authenticator, 1Password or Bitwarden, and
      type the six-digit code the app shows.

      ![The authenticator app set-up page with its QR code](images/g1-06-authenticator.png)

   4. Save the recovery codes offered next somewhere you can find them: each lets you in once if the phone is lost.

   You then land on the staff home page: the dashboard, with the sidebar on the left.

   ![The staff home page after the first login](images/g1-07-staff-home.png)

7. **Log in as a member** (optional). Use a second browser, or a private window, so the staff login stays open. Go to
   `http://localhost:8000/portal/` and sign in the same way with `demo-member@example.org`. Members need no second
   factor.

   ![The member portal home page](images/g1-08-portal-home.png)

8. **See the public website** (optional) at `http://localhost:8000/`. `just dev` turns the website on; without it,
   `/` goes to the member portal.

   ![The demo website's home page](images/g1-09-website.png)

### Your own staff login

To log in with an address of your own instead of the demo one:

```sh
DATABASE_URL=postgres://open_ams:open_ams@localhost:5432/open_ams DEBUG=1 \
  uv run python manage.py createsuperuser --email you@example.org
```

It asks for a password. Log in at `/admin/` with the address and password; you are asked to confirm the address with
an emailed code (in Mailpit) and to set up a second factor, as above. A superuser may do everything. To give the
login a person record and a role like any other staff member, see [Add colleagues](02-first-run-setup.md#add-colleagues).

### Start again, stop, come back

| To | Run |
|---|---|
| Throw everything away and make a fresh demo | `just demo` (or `just demo 1000`) |
| Stop the app | **Ctrl-C** in the terminal running `just dev` |
| Start the app again (data kept) | `just dev` |
| Stop the database and Mailpit (data kept) | `just down` |
| An empty database without demo data | `just reset` |
| A big demo in a database of its own, next to the dev one | `just scratch-db open_ams_demo 10000`, then remove it with `just drop-db open_ams_demo` |

Mailpit keeps messages in memory only: after `just down` the inbox is empty. The second factor you set up is in the
database, so after `just demo` you set it up again (and remove the old entry from your authenticator app).

### Without `just`

Each recipe is a short command; these are the ones this page uses (from the repository folder):

| `just` | By hand |
|---|---|
| `just up` | `docker compose -f compose.dev.yaml up -d --wait` |
| `just reset` | `just up`, then drop and create the `open_ams` database (see the `justfile`), then `manage.py migrate` |
| `just demo 200` | `just reset`, then `manage.py demo_data --members 200` |
| `just dev` | `manage.py migrate`, then `manage.py worker` and `manage.py runserver` side by side |
| `just down` | `docker compose -f compose.dev.yaml down` |

`manage.py` here means `uv run python manage.py` with these settings in front:
`DATABASE_URL=postgres://open_ams:open_ams@localhost:5432/open_ams DEBUG=1 OPEN_AMS_WEBSITE=1
OPEN_AMS_LAYERS=open_ams_realtor EMAIL_BACKEND=smtp EMAIL_HOST=localhost EMAIL_PORT=1025`. The `justfile` is the
reference.

### When something goes wrong

| What you see | Why, and what to do |
|---|---|
| `the database has data already` from `demo_data` | Demo data goes only into an empty database. Use `just demo`, which empties it first. |
| `port is already allocated` when the database or Mailpit starts | Something else uses 5432, 1025 or 8025. Stop it, or move ours: `OPEN_AMS_DB_PORT=5433 just demo` (and the same variable for every later `just` command); `OPEN_AMS_MAILPIT_PORT` and `OPEN_AMS_SMTP_PORT` move Mailpit. |
| No sign-in code arrives | The worker sends email: is `just dev` running? Check the Mailpit tab at `http://localhost:8025`. |
| The code is refused | Use the newest code, in the same browser that asked for it, within a few minutes. Ask for a new one if needed. |
| The password form says the login is wrong | The demo logins have no password: use **Send me a sign-in code**. |
| After logging in, staff are sent to a second-factor page | Expected on every first staff login: set up an authenticator app or passkey. |

## On a server

The one-server install with Docker Compose has a demo setting: it adds Mailpit on the server and fills the database
with the demo association. The full steps are in the install guide, [Demo install](../../deploy/compose/README.md#demo-install),
after its [Install](../../deploy/compose/README.md#install) section. In short:

1. Do steps 1 to 3 of **Install** (files, settings, start), with `COMPOSE_PROFILES=db,demo`, the demo email lines from
   `env.example`, and `OPEN_AMS_WEBSITE=true` to show the demo website.
2. Fill the database before anything else writes to it:
   `docker compose exec web django-admin demo_data --members 1000`. It stores the demo association as the install's
   and finishes the first-run setup, so ignore the setup link `migrate` printed and leave the
   `OPEN_AMS_ASSOCIATION_*` and `OPEN_AMS_ADMIN_*` lines in `.env` unset.
3. Open the inbox through an SSH tunnel from your own computer, `ssh -L 8025:localhost:8025 you@server`, then
   `http://localhost:8025`.
4. Log in at `https://<your domain>/admin/` as `demo-staff@example.org` (or at `/portal/` as
   `demo-member@example.org`) with **Send me a sign-in code**, exactly as on your own computer (steps 5 to 7 above).

**Anyone who can open the server's inbox can log in as anyone**, since it holds every sign-in code. The inbox is
reachable only through SSH for that reason; keep it that way. To have your own account's codes reach your real
mailbox, see [Sending some messages to your real address](../../deploy/compose/README.md#sending-some-messages-to-your-real-address-optional).

To start the server's demo again, remove the database volume and repeat step 2:
`docker compose down -v` deletes **every** volume of the install (database, uploaded files, the inbox), then
`docker compose up -d --wait`.

## What the demo contains

Everything is invented and the same each time (seed 1; `demo_data --seed 7` gives a different association).

| | |
|---|---|
| The association | One association, its membership types and a small public website with pages, news, a contact form and the member directory |
| People | The members asked for, plus people who are not members (contacts at organizations, applicants, lapsed members) |
| Organizations | The state association above this one, firms the members work at and their branch offices |
| Memberships | Several years of terms; mostly active, some lapsed, ended, provisional or in their grace period; firm memberships; open applications waiting for staff |
| Other records | Groups and committees, credentials, requirement rules and statuses, evidence, letters, saved lists, reports, possible duplicates |
| Logins | `demo-staff@example.org`: staff, in the Executive role (sees and may do everything). `demo-member@example.org`: a member with a portal login. Neither has a password |
