# Set up a new install

A new install, with no demo data, starts empty: it does not know which association it serves and has no staff login.
The **first-run setup** fills in both. Do it once, right after installing; a demo made with `demo_data` (or `just
demo`) has done it already ([Set up a demo system](01-demo-setup.md)).

There are two ways, and they mix:

| | On the setup screen | In the server's environment |
|---|---|---|
| How | Open the one-time link the install prints and fill in a form | Set `OPEN_AMS_ASSOCIATION_*` and `OPEN_AMS_ADMIN_*` in `.env` before the first start |
| Good for | A first install by hand | Installs made by a script, or several alike |
| Changing a detail later | On the association's organization page | In `.env`, then restart; the screen shows it locked |

What the environment sets wins: it is written again at every start, and the screen shows it with a lock. You can
set some details in the environment and type the rest on the screen.

## On the setup screen

1. **Find the setup link.** Until setup is done, every `migrate` prints a one-time link. On the one-server install
   it is in the `migrate` service's log:

   ```sh
   docker compose logs migrate        # the line with https://<your domain>/setup/?token=...
   ```

   From a checkout, `manage.py migrate` prints it (`just dev` runs `migrate` first). Lost it, or did a later
   `migrate` replace it? `manage.py setup_link` prints a fresh one (on the server:
   `docker compose exec web django-admin setup_link`).

2. **Open the link and fill in the form.**

   ![The first-run setup screen](images/g2-01-setup.png)

   | Field | What to enter |
   |---|---|
   | **Association name** | The name members know it by. The only required detail of the association |
   | **Email address**, **Phone**, **Website** | The association's own (the office, not yours) |
   | **Address line 1** to **Country** | The office's postal address. **Country** is the two-letter code, such as `US` |
   | **Your email address** | Your login. You get the Executive role and a person record |
   | **Given name**, **Family name** | Yours, as colleagues should see it |
   | **Password**, **Password again** | Optional. Leave both blank to sign in with a code sent to your email address (email must be set up on the server) |

   The association's address, phone and email also fill the website's footer while it is blank.

3. **Save.** You are logged in and sent to set up a second factor, as every staff login is: **Activate** under
   **Authenticator App**, or **Add** under **Security Keys** for a passkey. The steps are in
   [Set up a demo system](01-demo-setup.md#steps), step 6.

   ![The second-factor page right after setup](images/g2-02-setup-done.png)

Once setup is done the link stops working and `/setup/` answers "not found". The association's details are then
changed on its organization page: **Organizations**, then the association, then **Edit details**.

If you made a login with `createsuperuser` before setup, enter the same email address on the screen: setup finishes
that login instead of making a second one.

## In the environment

On the one-server install, the "First-run setup" block in `env.example` lists the lines; copy the ones you want
into `.env` before the first `docker compose up`:

| Variable | Sets |
|---|---|
| `OPEN_AMS_ASSOCIATION_NAME` | The association's name. With it, the association is made at start |
| `OPEN_AMS_ASSOCIATION_EMAIL`, `_PHONE`, `_WEBSITE`, `_ADDRESS_...` | Its other details (the full list is in `env.example`) |
| `OPEN_AMS_ADMIN_EMAIL`, `OPEN_AMS_ADMIN_GIVEN_NAME`, `OPEN_AMS_ADMIN_FAMILY_NAME` | The first staff login (no password: it signs in with an emailed code) |
| `OPEN_AMS_SETUP_TOKEN` | Fixes the setup link's token, for scripted installs |

With both the association and the staff login set, setup is done at the first start and no link is printed. The
install guide has the details: [Install, step 5](../../deploy/compose/README.md#install).

## Add colleagues

Each colleague needs a staff login with a role. The first staff login is a **superuser**, and only a superuser can
add staff logins for now:

1. Choose **Settings → Users**, then **Add a user**.
2. Enter the colleague's email address, name and a starting password, and tick their role (the roles are listed as
   **Groups** on this form; see [Who may do what](03-people-and-organizations.md#who-may-do-what)).
3. Save, and tell the colleague the address and password. At their first login they confirm the address with an
   emailed code and set up their own second factor.

The login is not linked to a person record by this form; that, and letting an executive add staff, is a known gap.

## Next

- [People and organizations](03-people-and-organizations.md): add the first people, or import them from a file.
- [Memberships and applications](04-memberships-and-applications.md): the membership types come with the install
  (**Settings → Membership types**); check them before adding memberships.
