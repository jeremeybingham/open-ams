# Memberships and applications

Adding memberships by hand, renewing them, changing their status, and deciding applications, whether the person
applied online or staff started it for them. To follow along on invented data, set up a demo first
([Set up a demo system](01-demo-setup.md)). Who may do what, and the member page, are in
[People and organizations](03-people-and-organizations.md).

## Words used here

| Word | Means |
|---|---|
| **Membership** | One person's (or firm's) membership of one type (Member, Associate, Student…) with one association, with a status and terms |
| **Membership type** | What a membership is: its term rule, whether it takes online applications, its questions and checklist steps (**Settings → Membership types**) |
| **Term** | A period a membership runs for, such as one year. A renewal adds a term |
| **Status** | Where a membership stands: Applied, Provisional, Active, Suspended, Lapsed, Terminated, Resigned, Deceased, Rejected or Withdrawn. Your association may have renamed these (**Settings → Membership status labels**) |
| **Application** | A request for a membership, made online or by staff. It makes a membership in **Applied** status that waits for staff |

## Add a membership by hand

Use this for members who joined on paper, came over from an old system one by one, or need a correction. Many at
once go through an import (**Members → Imports**, **Memberships**; see [Import people from a file](03-people-and-organizations.md#import-people-from-a-file)).

1. On the member page (or an organization's page, for a firm membership), choose **Add membership** under the
   **Memberships** panel.

   ![The Add membership form](images/g4-01-add-membership.png)

   | Field | What to enter |
   |---|---|
   | **Membership type** | The type |
   | **With** | The association it is with. Leave it empty for this one; choose another (the state association, say) to record a membership held elsewhere |
   | **Starting status** | **Active** for a member, **Provisional** while steps are open, **Applied** for an application on paper |
   | **Joined** | The join date |
   | **First term ends** | Leave it empty: the type's term rule gives the end. Fill it in only to override |
   | **Note** | Why it was entered by hand. Needed to go ahead when an eligibility check fails |

2. **Save.** If the person fails one of the type's eligibility checks (no licence, say), the form says which and
   asks for a **Note**; with one, it goes ahead. A check informs you; it never stops you.

The membership shows in the **Memberships** panel with its first term.

## Renew, and edit a term

- **Renew** beside a membership adds the next term. **Granted by** says why (Renewed is the usual one; Joined,
  Reinstated, Entered by staff), **Starts** is filled in after the current term and **Ends** from the term rule.
  Change the start only for a gap, then clear **Ends** for the rule's end. Save.

  ![The renewal form](images/g4-02-renew.png)

- **Add term** adds a term with any dates (an earlier year that was missing, for example).
- **Edit** beside a term changes its dates or reason; **earlier terms** opens the older ones.

Every term added by hand records who added it and the note.

## Change a membership's status

Use this when a member resigns, dies, must be suspended or reinstated, or a lapsed member comes back. Every status
change goes through this one screen (or a batch), so each has a reason, a date and the name of who made it.

1. On the member page, in the **Memberships** panel, click the membership's **status** (a link if your role may
   change statuses).
2. Under **Change the status**, fill in:

   | Field | What to enter |
   |---|---|
   | **Move to** | The new status. Only the moves allowed from the current status are offered (table below) |
   | **Reason** | Why, from your association's list (**Settings → Status change reasons**) |
   | **Takes effect** | Today, a day in the past, or a day ahead |
   | **Note** | Anything worth keeping with the change (staff only) |

   ![The status form filled in](images/g4-03-status-form.png)

3. **Change status.**

   - Dated today or earlier, it is made at once: **The status was changed.**
   - Dated ahead, it is **scheduled**: **The move is scheduled for its day.** The nightly job makes it on that day.
     Until then it shows under **Status history** as **Scheduled**, with a **Cancel** button.

   ![The status history with a scheduled suspension](images/g4-04-status-scheduled.png)

The **Status history** lists every change: when it takes effect, from and to, the reason and note, who made it and
whether it is done or scheduled.

**Allowed moves:**

| From | May move to |
|---|---|
| Applied | Rejected, Withdrawn, Provisional, Active (normally done by deciding the application instead) |
| Rejected, Withdrawn | Applied |
| Provisional | Active, Withdrawn, Suspended, Lapsed, Terminated, Resigned, Deceased |
| Active | Suspended, Lapsed, Terminated, Resigned, Deceased |
| Suspended | Active, Lapsed, Terminated, Resigned, Deceased |
| Lapsed, Terminated, Resigned | Active (a reinstatement) and the other ending statuses |
| Deceased | Nothing: the membership cannot move |

A move to an ending status (Rejected, Withdrawn, Lapsed, Terminated, Resigned, Deceased) sets the membership's end
date; a move back to Applied, Provisional or Active clears it.

Nothing suspends or terminates a membership on its own: the system prepares a **batch** (for example the members
whose grace period is over) and staff check and confirm it under **Members → Batches**.

## Decide an application

1. Choose **Members → Applications** (or the application's item in **Needs attention**). The list shows **Waiting
   for a decision**; **Provisional, steps open** shows approved applicants with checklist steps still to do, and
   **All** everything.

   ![The list of applications](images/g4-05-applications.png)

2. Click an applicant. The page shows the **Answers** to the type's questions, the **Checks** (for example whether
   they hold the licence the type needs) and the type's **checklist steps** (for example "Orientation attended").

   ![One application](images/g4-06-application.png)

3. If something changed since it was sent (a licence was added, say), **Run the checks again**. A failed check is
   for you to weigh; it never rejects the application by itself.
4. Under **Decision**, add a **Note** if useful (kept with the decision and the status change; not sent to the
   applicant), then:

   - **Approve**: the join date is today and the first term is granted. With no open checklist steps the
     membership becomes **Active**; with open steps it becomes **Provisional** until they are done.
   - **Reject**: the membership becomes **Rejected**.

   ![The checklist and the decision](images/g4-07-application-decision.png)

5. For a provisional member, come back as each step is done and click **Mark done** beside it. When the last step
   is done the membership becomes **Active** by itself.

## Start an application for someone

For someone who asked on the phone, sent a paper form, or should be nudged to apply:

1. On the member page (or right after **Add a person**), choose **Start an application** under **Memberships**, then
   the **Membership type**, and **Save**.

   ![Choosing the type for a staff-started application](images/g4-08-start-application.png)

2. Fill in the answers you know (all optional) and choose **What to do**:

   - **Invite the person to review and send it in the portal**: they get an email (with a portal invitation if they
     have no login) and find the form filled in with your answers. It counts as an application when they send it.
   - **Submit it on the person's behalf** (a paper form, for example): it is an application at once, recorded as
     submitted by you. A type that takes no online applications offers only this.

3. **Save.** Either way the same checks and checklist steps apply, and it is decided as above.

## Join online

A newcomer with no record and no login applies at `/join/` (the website can link to it). It lists the membership
types that take online applications.

![The join page](images/g4-09-join.png)

1. The visitor chooses a type and gives **First name**, **Last name** and **Email address**, then **Send me a code**.

   ![The first step of joining](images/g4-10-join-form.png)

2. They enter the six-digit code from the email. Only then is a person record made, with a portal login and the
   confirmed address, and they land in the application form.
3. They answer the questions and send it. They get a "received" email; it shows under **Members → Applications**
   and in **Needs attention**. If they look like someone already here, the pair goes to **Duplicates**: check it
   before deciding.

Someone who already has a login is asked to sign in. Members apply from the portal instead: **Apply** in the portal
menu lists the types they may apply for.

![Applying from the member portal](images/g4-11-portal-apply.png)
