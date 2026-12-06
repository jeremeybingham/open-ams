# People and members: staff basics

Everyday work with people and their memberships in the **staff shell**, the back office at `/admin/`. To follow along
on invented data, set up a demo first ([Set up a demo system](01-demo-setup.md)) and log in as
`demo-staff@example.org`.

**Read this first: what the staff shell cannot do yet.** In this version staff **cannot add a person or edit a
person's details on a screen**, cannot add a membership to someone by hand, and cannot give a person a portal
login. People come in through file imports (run on the server for now); members who have a portal login keep their
own contact details up to date and apply for memberships there. Both are described below ([Adding people](#adding-people-today), [Changing a person's details](#changing-a-persons-details-today)).
Staff screens for adding and editing are planned; until then this page says what to do instead.

## Words used here

| Word | Means |
|---|---|
| **Person** | Anyone the association keeps a record of: members, applicants, former members, contacts at firms |
| **Member** | A person with a membership. A person may have several memberships (for example one here and one with the state association), or none |
| **Member number** | The association's number for a person. Not every person has one |
| **Membership** | One person's membership of one type (for example Member, Associate, Student) with one association, with a status and terms |
| **Term** | A period a membership runs for, such as one year. A renewal adds a term |
| **Status** | Where a membership stands: Applied, Provisional, Active, Suspended, Lapsed, Terminated, Resigned, Deceased, Rejected or Withdrawn. Your association may have renamed these (**Settings → Membership status labels**) |
| **Staff shell** | The staff back office at `/admin/` |
| **Portal** | The members' own pages at `/portal/` |

## Who may do what

What you see and may do depends on your **role**. A new install has five starter roles; an executive (or a superuser)
gives staff their roles and may change what each role holds.

| Role | Sees and does |
|---|---|
| **Executive** | Everything, including roles and sensitive fields (the demo staff login has this role) |
| **Membership** | People, organizations, groups and memberships |
| **Accounting** | Invoices, payments and the accounting hand-off (with v0.4) |
| **Education** | Events, courses and credits (with v0.5) |
| **Read-only** | Sees what the other roles see, changes nothing |

A role can also hide single fields (a birth date, for example) or limit you to some people. A column, field or button
missing on your screen usually means your role does not include it, not that something is broken. If you think you
need it, ask an executive.

## Find your way around the staff shell

Every staff login needs an emailed code or password **and** a second factor (an authenticator app or passkey); see
[Log in as staff](01-demo-setup.md#steps). You land on the **dashboard**: tiles such as **Needs attention**, **Members
by status and type**, joins, drops and renewals this year, **Requirements at risk** and your favourite reports, with
the sidebar on the left.

> **Screenshot G2-01:** the sidebar with the **Members** group open.

| Sidebar item | What is there |
|---|---|
| **Needs attention** | The work queue: applications to decide, possible duplicates, evidence to check and other items waiting for a person |
| **People** | The list of everyone you may see, and from it each person's member page |
| **Members** → **Applications** | Online membership applications waiting for a decision |
| **Members** → **Batches** | Status changes for many memberships at once (for example lapsing those whose grace period ended), checked and confirmed by staff |
| **Members** → **Saved lists** | Lists of people built with filters, for exports and bulk actions |
| **Documents** | Letters and certificates; the mocked bill run |
| **Reports** | The report builder and the standard reports |
| **Settings** | Membership types, status labels and reasons, application steps, credential types, roles, the theme and more |

The sidebar can be collapsed with the button at its top; hover or click an icon to see its label.

## Find a person

1. Choose **People** in the sidebar.

   > **Screenshot G2-02:** the people list.

   The list shows **Name**, **Member number**, **Organization** (the person's main current one), **Email**,
   **Phone** and **City or town**, 50 people a page, sorted by family name.

2. **Search** with the box at the top. It finds:

   | You type | It finds |
   |---|---|
   | Part of a name, such as `rivera` or `ana riv` | Every person whose given and family name together contain it (capitals do not matter) |
   | A member number, exactly, such as `10442` | The person with that number |
   | A whole email address, such as `ana@example.org` | The person with that address (any of their addresses) |

   Part of an email address or a phone number finds nothing yet.

   > **Screenshot G2-03:** the list after a search by family name.

3. **Sort** by clicking the **Name** or **Member number** column heading; click again to reverse.

4. **Filter** with the filter button: **Member number** → **Has a member number** (people with a member number) or
   **No member number** (contacts, applicants and others without one).

   > **Screenshot G2-04:** the **Member number** filter.

5. Click a **name** to open that person's member page.

For lists by membership type, status, group or anything else, use **Members → Saved lists** (a later page of this
guide will cover them).

## Read the member page

The member page shows one person on one page. Opening it is recorded (who opened which record, when), as the
association's privacy rules require.

> **Screenshot G2-05:** the member page, Overview tab.

**At the top:** the person's name, their **member number**, and marks such as **Has a login** (they can sign in to
the portal) and **Possible duplicate** (the system thinks another record is the same person; see
[Possible duplicates](#possible-duplicates)).

**Overview tab, left side:**

- **Details**: prefix, given, middle and family name, suffix, preferred name; the birth date only if your
  association has turned that field on and your role may see it.
- **Email addresses**, **Phones**, **Addresses**: each with its type (home, work and so on) and a mark on the
  preferred one.
- **Relationships**: the organizations the person works at or is a contact for, with the role and dates; current
  ones first, past ones below.
- **Custom fields** your association added, if any.

**Overview tab, right side** (each panel appears only if your role may see it):

| Panel | Shows |
|---|---|
| **Memberships** | Each membership: type, the association it is with, status (a link, if you may change it), join date, the current term and earlier terms, and **Renewal due** when the term has ended and the grace period is running |
| **Groups** | Committees, boards and other groups, with positions and terms |
| **Requirements** | The person's status on each requirement rule (for example continuing education), with any exemptions |
| **Credentials** | Licences and designations, valid ones first, with a link to add one |
| **Evidence** | Hours and certificates the person sent in or staff added, newest first |
| **Letters and certificates** | Documents issued to the person |
| **Member directory** | Whether the person shows in the member directory, and what of theirs shows |

> **Screenshot G2-06:** the panels on the right of the Overview tab.

**History tab:** the latest 50 changes to the person's record: when, who made the change and which fields changed
from what to what. A field your role may not see shows only its name, without the values. Changes to records merged
into this one are listed too.

> **Screenshot G2-07:** the History tab with one change open.

## Change a membership's status

Use this when a member resigns, dies, must be suspended or reinstated, or a lapsed member comes back. Every status
change goes through this one screen (or a batch), so each has a reason, a date and the name of who made it.

1. Open the person's member page.
2. In the **Memberships** panel, click the membership's **status** (it is a link if your role may change statuses).
3. Under **Change the status**, fill in:

   | Field | What to enter |
   |---|---|
   | **Move to** | The new status. Only the moves allowed from the current status are offered (table below) |
   | **Reason** | Why, from your association's list of reasons (**Settings → Status change reasons**) |
   | **Takes effect** | The day it takes effect. Today, a day in the past, or a day ahead |
   | **Note** | Anything worth keeping with the change (optional; staff only) |

   > **Screenshot G2-08:** the form filled in, before saving.

4. Click **Change status**.

   - A change dated today or earlier is made at once: **The status was changed.**
   - A change dated ahead is **scheduled**: the nightly job makes it on its day. Until then it shows under **Status
     history** with a **Cancel** button, if you change your mind.

   > **Screenshot G2-09:** the status history after saving.
   >
   > **Screenshot G2-10:** a scheduled change with its **Cancel** button.

The **Status history** below the form lists every change: when it takes effect, from and to, the reason, who made
it and whether it is done or scheduled. A return to **Active** from Suspended, Lapsed, Terminated or Resigned is
marked **Reinstated**.

**Allowed moves:**

| From | May move to |
|---|---|
| Applied | Rejected, Withdrawn, Provisional, Active (normally done by approving the application instead) |
| Rejected, Withdrawn | Applied |
| Provisional | Active, Withdrawn, Suspended, Lapsed, Terminated, Resigned, Deceased |
| Active | Suspended, Lapsed, Terminated, Resigned, Deceased |
| Suspended | Active, Lapsed, Terminated, Resigned, Deceased |
| Lapsed, Terminated, Resigned | Active (a reinstatement) and the other ending statuses |
| Deceased | Nothing: the membership cannot move |

A move to an ending status (Rejected, Withdrawn, Lapsed, Terminated, Resigned, Deceased) sets the membership's **end
date** to the day it takes effect; a move back to Applied, Provisional or Active clears it.

Nothing suspends or terminates a membership on its own: the system prepares a **batch** (for example the members
whose grace period is over) and a staff member checks and confirms it under **Members → Batches**. A later page of
this guide covers batches.

## Decide an application

People with a portal login apply for membership online (see [Online application](#online-application-the-applicant)).
Each application makes a membership in **Applied** status and waits for staff.

1. Choose **Members → Applications** (or the application's item in **Needs attention**). The list shows
   **Waiting for a decision** by default; switch to **Provisional, steps open** for approved applicants with
   checklist steps still to do.

   > **Screenshot G2-11:** the list of applications.

2. Click an application. It shows the applicant, the answers to the type's questions, the results of the
   **checks** (for example whether they hold the licence the type needs), and the type's **checklist steps** (for
   example "Orientation attended").

   > **Screenshot G2-12:** one application.

3. If something changed since it was sent (a licence was added, say), click **Run the checks again**. A failed
   check informs you; it never rejects the application by itself.
4. Decide, with a note if useful (kept with the decision, not sent to the applicant):

   - **Approve**: the join date is today and the first term is granted. With no open checklist steps the membership
     becomes **Active**; with open steps it becomes **Provisional** until they are done.
   - **Reject**: the membership becomes **Rejected**.

5. For a provisional member, come back as each step is done and click **Mark done** beside it (**Mark open** undoes
   it). When the last step is done the membership becomes **Active** by itself.

## Adding people today

There is no **Add person** button yet. A person gets into the system in one of these ways:

| Way | Who does it | When to use it |
|---|---|---|
| **File import** | Staff with a server login (command line for now) | Bringing in people from another system or a spreadsheet; adding one or many people |
| **Demo data** | Whoever sets up a demo | Demo and training systems only |

An **online application** adds a membership, not a person: the applicant must already be in the system with a portal
login.

### Online application (the applicant)

Nobody can sign up for a login by themselves, and in this version there is no staff screen to give a person a portal
login either (logins are linked to person records by the demo data, or by a developer). So today this works for
the demo member and for people given a login that way. In the demo:

1. Sign in to the portal, `/portal/`, as `demo-member@example.org` with an emailed code.
2. **Apply** in the portal menu (**Apply for membership**) lists the membership types they may apply for; they choose one, answer its questions and
   send it.
3. They get a "received" email; the application appears under **Members → Applications** and in **Needs
   attention**.

> **Screenshot G2-13:** the list of membership types in the portal.

### File import (staff, command line for now)

Imports read a CSV or Excel file with one row per person: names, member number, email, phone and address columns
(and custom fields). Each run is first a **test run** that changes nothing and reports what it would do; only then
the import. Rows are matched to people already in the system (by member number, email or another field you name),
so the same file can add new people and update existing ones.

The staff screen for imports is not built yet. Until it is, someone with access to the server runs the import as a
named staff user, with that user's permissions:

```sh
# Test run: which columns match which fields, and what would happen
manage.py import_file people members.csv --user you@example.org --suggest
# The import itself, with a report of every row
manage.py import_file people members.csv --user you@example.org --suggest --match-on member_number --run --report report.csv
```

On the server install, `manage.py` is `docker compose exec web django-admin`, and the file must be inside the
container. Columns named like the fields (**Given name**, **Family name**, **Member number**, **Email address**,
**Phone**, **City or town** and so on) or by common names (**First name**, **Last name**, **Surname**, **Member ID**,
**DOB**) are matched by `--suggest`; others are named with `--column "File column=field key"`.

> **Screenshot G2-16:** the output of a test run.

The demo writes a sample file to try this with: `manage.py demo_data --members 200 --files /tmp/demo` writes
`/tmp/demo/people.csv` (on an empty database; the dev database after `just reset`).

## Changing a person's details today

There is no **Edit** button on the member page yet. Until there is:

- **Members with a portal login change their own contact details** in the portal, under **Profile**: preferred name, email addresses,
  phones (with "no calls" and "no texts" choices) and addresses; they can add, change, remove and choose the
  preferred one. Each change is in the member page's **History** tab, as made by the member.

  > **Screenshot G2-14:** the member's profile page in the portal.
  >
  > **Screenshot G2-15:** the form for a phone in the portal.

- **Staff change details in bulk with an import**: a file with the member number (or another matching column) and
  the corrected columns, run as above. Use this for name corrections too, which members cannot make themselves.
- **Membership status**: on the status screen ([above](#change-a-memberships-status)).
- **Credentials and evidence**: from their panels on the member page (links to add and to open each one).

## Possible duplicates

The system looks for people entered twice (a similar name, the same email address or the same phone) and lists
each pair in **Needs attention** under **Possible duplicates**; both member pages show a **Possible duplicate** mark.

> **Screenshot G2-17:** **Needs attention** filtered to possible duplicates.

1. Choose **Needs attention** and filter by **Kind** → **Possible duplicates**. Each item names the two record
   numbers and why they look alike.
2. Click the item to open the first person's member page; compare it with the other record.
3. If they are different people, mark the item **Done**. **Snooze** puts it aside for now; **Assign** gives it to a
   colleague.

Merging two records into one is built (a merged record's old address leads to the one it was merged into, and its
history comes along), but there is no merge button on the staff screens yet.

## Not covered yet

Later pages of this guide: groups and committees, membership batches, saved lists and reports, requirements,
credentials and evidence, letters and certificates, roles and permissions, imports in full, organizations.
