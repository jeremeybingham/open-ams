# People and organizations

Everyday work with people and organizations in the **staff shell**, the back office at `/admin/`: finding someone,
reading and changing their record, inviting them to the portal, notes and tasks, duplicates, and bringing people in
from a file. To follow along on invented data, set up a demo first ([Set up a demo system](01-demo-setup.md)) and log
in as `demo-staff@example.org`.

## Words used here

| Word | Means |
|---|---|
| **Person** | Anyone the association keeps a record of: members, applicants, former members, contacts at firms |
| **Organization** | A firm, a branch office, or another association (the state association above this one, for example) |
| **Member** | A person with a membership. A person may have several memberships, or none |
| **Member number** | The association's number for a person. Not every person has one |
| **Contact point** | An email address, a phone or an address of a person or an organization |
| **Staff shell** | The staff back office at `/admin/` |
| **Portal** | The members' own pages at `/portal/` |

## Who may do what

What you see and may do depends on your **role**. A new install has five starter roles; a superuser gives staff their
roles ([Add colleagues](02-first-run-setup.md#add-colleagues)).

| Role | Sees and does |
|---|---|
| **Executive** | Everything, including sensitive fields (the demo staff login and the first staff login have this role) |
| **Membership** | People, organizations, groups, memberships, applications, imports, duplicates |
| **Accounting** | Invoices, payments and the accounting hand-off (with v0.4) |
| **Education** | Events, courses and credits (with v0.5) |
| **Read-only** | Sees what the other roles see, changes nothing |

A role can also hide single fields (a birth date, for example) or limit you to some people. A column, field or button
missing on your screen usually means your role does not include it, not that something is broken.

## Find your way around

You land on the **dashboard**: tiles such as **Needs attention**, **Members by status and type**, joins and renewals
this year, **Requirements at risk**, **My tasks** and your favourite reports. **Arrange your tiles** at its foot
chooses which you see.

| Sidebar item | What is there |
|---|---|
| **Search** (at the top) | One box for people, organizations and groups: type at least a few letters and press Enter |
| **Needs attention** | The work queue: applications to decide, possible duplicates, evidence to check, overdue tasks |
| **Tasks** | Tasks for you or for everyone |
| **People**, **Organizations** | The lists, and from them each record's page |
| **Members** | **Applications**, **Batches** (status changes for many at once), **Saved lists**, **Groups**, **Duplicates**, **Imports** |
| **Documents** | Letter and certificate batches; the mocked bill run |
| **Reports** | The report builder and the standard reports |
| **Settings** | Membership types, status reasons, application steps, credential types, users and roles, the theme and more |

## Find a person

1. Choose **People** in the sidebar. The list shows **Name**, **Member number**, **Organization** (the person's main
   current one), **Email**, **Phone** and **City or town**, 50 a page, sorted by family name.

   ![The people list](images/g3-01-people.png)

2. **Search** with the box above the list:

   | You type | It finds |
   |---|---|
   | Part of a name, such as `rivera` or `ana riv` | Every person whose given and family name together contain it (capitals do not matter) |
   | A member number, exactly, such as `100057` | The person with that number |
   | A whole email address | The person with that address (any of their addresses) |

3. **Sort** by clicking the **Name** or **Member number** heading; **filter** by **Member number** (has one, or not).
4. Click a **name** to open the member page.

**Add a person** and **Add an organization** are at the top of the list.

## Read the member page

The member page shows one person on one page. Opening it is recorded (who opened which record, when).

![The top of a member page](images/g3-02-member-page.png)

**At the top:** the name, **Edit details**, **Merge with…**, the **member number** and marks such as **Possible
duplicate**.

**Overview tab:** the **Details** (names; the birth date only if your association turned that field on and your role
may see it), **Email addresses**, **Phones** and **Addresses** (each with its type and the preferred one), the
**Organizations** the person works at or is a contact for, and custom fields. Panels follow, each shown only if your
role may see it:

| Panel | Shows, and what you can do there |
|---|---|
| **Memberships** | Each membership with its status, join date and current term: **Renew**, **Add term**, **Edit**, **Add membership**, **Start an application** ([Memberships and applications](04-memberships-and-applications.md)) |
| **Notes**, **Tasks** | Staff notes and open tasks about the person: **Add a note**, **Add a task** |
| **Requirements** | The person's status on each requirement (continuing education, for example): **Add an exemption** |
| **Credentials** | Licences and designations: **Add a credential** |
| **Portal login** | Whether the person can sign in to the portal: **Send an invitation**, or **Disable login** / **Enable login** |
| **Evidence** | Hours and certificates sent in or added by staff: **Add evidence** |
| **Letters and certificates** | Documents issued: **Issue: Letter of good standing** and the others |
| **Groups** | Committees and boards, with positions and terms: **Add to a group** |
| **Member directory** | Whether the person shows in the member directory |

![Further down the member page: organizations, credentials, the portal login and evidence](images/g3-03-member-page-lower.png)

**History tab:** the latest changes to the record: when, who made them (a staff member, the member in the portal, an
import or an API client) and which fields changed from what to what. A field your role may not see shows only its
name.

## Add a person

1. **People → Add a person**.
2. Fill in what you know. Nothing is required, but a person with no name is hard to find again.

   ![The Add a person form](images/g3-04-add-person.png)

   | Field | What to enter |
   |---|---|
   | **Member number** | The number members quote, if the person has one. Two people cannot share one |
   | **Prefix**, **Given name**, **Middle name**, **Family name**, **Suffix** | The legal name, as on a licence |
   | **Preferred name** | The name the person goes by, if different |
   | Custom fields | Any your association added (the demo has **Practice area**) |

3. **Save.** You land on the new member page. If the name or address looks like someone already here, a message
   says so and the pair goes to **Duplicates** ([below](#possible-duplicates)).
4. Add the contact points from the member page.

To change the name or other details later, use **Edit details** at the top of the member page.

## Contact points

Each of **Email addresses**, **Phones** and **Addresses** has an **Add** link below it, and **Edit** and **Remove**
on each row.

![The form for a phone](images/g3-05-add-phone.png)

| Field | Notes |
|---|---|
| **Number** | As written, with the country code if outside the country |
| **Type** | Mobile, Home, Business, Fax or Other (your association may have changed the list) |
| **No calls**, **No text messages** | The person asked not to be called or texted on it |
| **Preferred** | The one to use first. Marking one preferred unmarks the others |

Email addresses and addresses work the same way. An email address can belong to only one person. Members with a
portal login can change their own contact points under **Profile** in the portal; their changes show in the
**History** tab as made by them.

## Organizations and relationships

**Organizations** lists firms, branch offices and other associations; **Add an organization** is at the top. An
organization's page has its details and contact points like a person's, its **Memberships** (a firm membership),
**Notes**, **Tasks**, the **People** linked to it and its **Branches**.

![An organization page with its people](images/g3-07-organization.png)

To link a person to an organization, use **Add a relationship** on the member page (or **Add a person** on the
organization's page): choose the organization, the role (Employee, Owner, Office manager and so on), the start date and
whether it is the person's **primary** organization (the one shown in lists). **End** closes a relationship on a
day you choose; it stays in the list as a past one.

## Invite a person to the portal

A person needs a portal login to keep their details up to date, apply for a membership, send evidence and get their
letters. Nobody can make one for themselves outside the online application ([Join online](04-memberships-and-applications.md#join-online)),
so staff send an **invitation**:

1. On the member page, in the **Portal login** panel, choose **Send an invitation**. The person needs an email
   address that no other login uses.
2. The person gets an email, "Your invitation to the member portal", with a link that works once and for 14 days.
   The panel shows when it was sent and until when it works; **Send the invitation again** replaces it with a new one.
3. The link opens **Set up your login**: the person chooses a password, or **Skip: I will sign in with a code**.
   Either way the address is confirmed and they are in the portal.

![The page an invited person sees](images/g3-06-invitation.png)

When the person has a login, the panel offers **Disable login** (they can no longer sign in) and **Enable login**. A
staff login cannot be disabled here. To invite many people at once, use a saved list's bulk action.

## Notes and tasks

- **Add a note** on a member or organization page keeps a dated staff note (never shown to the member).
- **Add a task** sets a task about the person or organization: what to do, who does it and by when.
- **Tasks** in the sidebar lists **My tasks** or **Everyone's tasks**, open or done; **Done** closes one. Overdue
  tasks also show in **Needs attention** and in the **My tasks** dashboard tile.

![The task list](images/g3-08-tasks.png)

## Possible duplicates

The system looks for people entered twice (a similar name, the same email address or the same phone), when a person
is added by hand, by an import or by an online application, and nightly. Each pair shows in **Needs attention** and
under **Members → Duplicates**, and both member pages show **Possible duplicate**.

![Needs attention filtered to possible duplicates](images/g3-09-attention-duplicates.png)

1. Choose **Members → Duplicates**. It lists the open pairs, oldest first, with why each was flagged.

   ![The list of possible duplicates](images/g3-10-duplicates.png)

2. **Compare and merge** shows the two records side by side.

   ![Comparing two records before a merge](images/g3-11-compare.png)

3. Decide:

   - **Different people:** **Not a duplicate** closes the pair; it is not flagged again.
   - **The same person:** choose the **Record to keep**, and for each detail that differs (a prefix, the member
     number) which value to keep. The table **What moves to the record you keep** says how many contact points,
     memberships and other records move, and how many repeats (the same email address twice) are dropped. Then
     **Merge**.

The other record is gone afterwards: its old address leads to the record you kept, and its history comes along. Two
people who both have a login cannot be merged; the page says so. To merge two records nobody flagged, use **Merge
with…** at the top of a member page and search for the other one.

## Import people from a file

Use an import to bring people in from another system or a spreadsheet, or to correct many records at once. The file
is a CSV (UTF-8) or Excel workbook (`.xlsx`) with column names in the first row. A sample with five invented people,
one of them a duplicate and one with a broken email address, is in [`files/new-people.csv`](files/new-people.csv).

1. **Members → Imports**, then **Upload a file**. Choose **What to import** (**People** here; **Memberships**,
   **Credentials** and **Evidence** work the same way) and the file, then **Upload**.

   ![Uploading a file](images/g3-12-import-upload.png)

2. **Mapping.** Each column of the file is matched to a field by its name (`First name`, `Last name`, `Surname`,
   `Member ID`, `Email address`, `Phone`, `City or town` and so on). Check each choice and set the ones it could not
   match; set a column you do not want to **(do not import)**. **Match rows to existing records on** says how a row
   finds a person already here (member number or email address): a row that matches updates that person, one that
   does not adds a new person; **(always add new records)** never updates. **Save this mapping as** keeps the
   choices for the next file of the same layout.

   ![The mapping of columns to fields](images/g3-13-import-mapping.png)

3. **Save and run the test.** The test run changes nothing: it reports what the import would do, row by row (added,
   updated, unchanged, refused, possible duplicates).

   ![The result of a test run](images/g3-14-import-test.png)

4. If the test looks right, **Run the import**. It runs in the background; the page shows the counts when it is
   done, and **Download the report (CSV)** gives every row with what was done.

   ![A finished import with its counts](images/g3-15-import-done.png)

5. **Row by row** lists each row's outcome and messages, with a filter for the refused ones (`error`). Fix those
   rows in the file and import it again: rows already in are matched and left unchanged.

   ![The rows of an import, with one refused](images/g3-16-import-rows.png)

Each import is listed under **Members → Imports** with its counts. The rows themselves are deleted after the
retention period; the counts stay. From the command line, `manage.py import_file` does the same for scripts.
