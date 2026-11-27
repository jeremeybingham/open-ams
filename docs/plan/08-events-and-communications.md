# Events, education and communications

Session 6, 2026-11-27. The event and class model, credits, and how the system talks to people. Questions are from
[`00-plan-for-the-plan.md`](00-plan-for-the-plan.md) section "Session 6". The owner accepted every proposed answer as
refined during the session, with one change: **every message, transactional ones included, can be handed to an
outside sending system**, with the message kept in the application as a JSON record (6.8). Decisions D-0056 to
D-0067 in [`../decisions.md`](../decisions.md).

Builds on D-0024 (modules depend downward), D-0026 (custom fields), D-0032 (one import framework), D-0033 (code
lists), D-0039 and D-0040 (requirement rules and evidence), D-0043 (templates, check codes), D-0044 (ledger service)
and D-0052 (verified, idempotent webhooks; money decisions are provisional).

Read for this session: research areas 4 (events and education) and 7 (communication), Appendix C education reports;
the M1 `MEMBER` stop-email flag, the office stop-mail flags and the `MEMBER_EDUCATION` / `MEMBER_COE` tables.

## Module order (6.0)

Left open in sessions 3 and 5. Settled:

```
                 events
                    |
                 billing ── accounting
                    |
               requirements
                    |
               memberships
                    |
                  groups
                    |
                  people
   ---------------------------------------------------------------
   platform: core, jobs, import, history, payments, notifications
```

- **events** sits above billing: registrations create invoice lines through the billing (ledger) service and
  evidence through the requirements service. Neither imports events; they link back through a generic source
  reference.
- **Communications is a platform piece, `open_ams.notifications`**, below every module, so billing (invoices,
  reminders), requirements (reminders, notices), memberships (renewals, applications) and events (confirmations) all
  send through it. It knows nothing about the modules: each sender registers its message kinds and merge fields.
  (Built in #23: it sits just above people rather than below it, because a message record points at the person
  and email address it went to; D-0139.)

## Events and courses (6.1)

- One **Event** model with a **type** (code list, D-0033: class, meeting, conference, social, orientation and so on).
  A class is an event that offers credits.
- A **course** is a catalogue record: title, description, **credit hours per credit type**, the approving body and
  approval number, approval dates, whether partial credit is allowed. Each run of a course is an Event linked to it,
  so credits and approval numbers are kept once.
- An event has a status (draft, published, cancelled, finished), a venue address or "online", visibility (public,
  members, a group), registration open and close dates, and custom fields (D-0026).
- Committee and board meetings are events linked to the group (D-0028 left group attendance to this session):
  attendance is recorded the same way.

## Sessions (6.2)

- An event has **one or more sessions**, each with date, start and end time (stored in UTC, shown in the
  association's time zone, D-0021), room or online link.
- **Attendance and credits are recorded per session.** A course may allow partial credit: someone at three of four
  sessions gets the hours of those three.
- **Tracks and recurring events come later.** "Copy event" covers repeat classes for now.

## Registration (6.3)

In the first events release:

- **Ticket types:** each is a **billing product** (kind "event", D-0044) with dated prices. A price can be limited to
  holders of given membership types: that is how **member and non-member prices** work (the type's "member prices"
  benefit flag, D-0034). Taxable admission follows D-0055 (sourced at the venue).
- **Capacity** per event and per ticket type.
- **Waitlist:** when full, people can join a waitlist; when a seat opens the next person gets an **offer** that
  expires after a set time (a setting per event), then passes to the next.
- **Questions** asked at registration are custom fields on the registration (D-0026).
- **Cancellation** by the registrant up to a cutoff; the **refund policy** is set per event: full refund, partial, a
  cancellation fee, or credit on account only. Refunds and credits go through the ledger service (D-0044, D-0053).
  Staff can cancel any registration, and cancelling an event offers a refund or credit to everyone in one batch that
  staff confirm.
- **Group registration:** a broker or company registers several people on one invoice (one bill-to, lines per
  member, D-0044).
- **Non-members** register for themselves: they get a Person record without a membership (or are matched to an
  existing one, D-0030 duplicate rules).
- **Later:** guests added to someone else's registration.

## Credits (6.4)

- **Credit types** are a code list (CE, ethics, fair housing; layers add their own, the REALTOR® layer adds COE).
- When a class is finished, staff **close the roster**: confirm who attended which sessions. Closing it creates one
  **evidence** record (D-0040) per person and credit type with source "event attendance", the hours earned and a link
  to the registration. The requirement engine (D-0039) recalculates from there.
- A correction after closing (a missed check-in) reopens that person's attendance; the evidence record is updated
  through the requirements service and the change is in the history (D-0021).
- **Completion certificates** from templates with a check code, and a **transcript** (every credit, from events and
  from other sources) in the portal and for staff: the D-0043 template system.
- Reports from Appendix C: class roster, credits by member, course revenue, instructor activity (session 7 builds the
  reports). *(Settled in session 7, D-0074.)*

## Check-in (6.5)

- Each registration has a **QR code** (in the confirmation email and the portal) that carries a random token, not an
  ID. Staff scan it with a phone camera in the staff UI (responsive, D-0017).
- A **staff list** per session with search and one-tap check-in, which also works for walk-ins (register and check in
  at once).
- **Later:** self check-in (a kiosk or a session code).

## Virtual events (6.6)

- A **meeting link** per session (Zoom, Teams, anything), shown only to registered people, in the portal and the
  reminder email.
- **Attendance import** through the one import framework (D-0032): the platform's attendee CSV, matched by email,
  with a **minimum minutes** setting per session for attendance to count.
- **Later:** a live connection to Zoom or Teams, as an adapter.

## Instructors and sponsors (6.7)

- An **instructor** is a Person with a role on the event or session (code list: instructor, moderator, speaker).
  If a regulator approves instructors, that is a credential (D-0042) and the course can require it.
- A **sponsor** is an Organization with a sponsor level (code list) on the event, shown on the event page; sponsorship
  fees are billing products.
- **Later:** instructor pay rates.

## Sending email (6.8)

### The message record

Every message the system sends is first stored as a **message record**: kind (registered by the sender), topic
(6.10), recipient (Person and EmailAddress), the template key and version, and the **merge data as JSON**, plus the
rendered subject and body when we render it ourselves. Records sent together share a **batch**. The record is what
the staff see in a person's communication history, what can be resent, and what an outside system receives. Its
status is updated from delivery events: queued, handed off, delivered, bounced, complained, failed.

Old message bodies can be pruned after a retention period (a setting; session 9 sets the defaults); the record and
its status stay.

### Delivery backends (owner's change)

**Owner's change:** at scale even transactional email can be large (a renewal bill run, an event cancellation to
thousands of people), so **all email, transactional included, can be sent through an adapter to an outside system**.
The proposal had us sending transactional email ourselves. `open_ams.notifications` has a **delivery backend
interface**, chosen in settings, with three kinds:

| Backend | What it does | For |
|---|---|---|
| Direct (default) | renders each message and sends it through Django's email backend: **django-anymail** for provider APIs (Postmark, Amazon SES, SendGrid, Mailgun, Brevo and others) or plain SMTP | small and medium associations |
| Provider templates | sends the **template ID and JSON merge data** per recipient in **batches** to a provider that renders and sends (anymail's batch sending with merge data), so we render nothing per recipient | large sends through a provider |
| Hand-off | delivers the **message records as JSON** (one document per batch: recipients, template key, merge data, topic, unsubscribe links) to an outside system, by webhook POST or a file in storage; the outside system sends and reports status back by webhook | associations with their own messaging platform or marketing tool doing transactional sends |

- The backend can differ **per message kind or topic** (for example invoices direct, event mail through hand-off).
- Sending is always a **background job** (D-0019), throttled to a rate set per backend; a large batch is split into
  chunks and resumed after a failure, never sent twice (each record is handed off once; retries are idempotent by
  record UUID).
- The JSON shape of a message record and of a batch is **documented and versioned** like the API (D-0018), because
  outside systems depend on it.
- Delivery events (delivered, bounced, complained, opened if the provider reports it) arrive by **webhook**, verified,
  stored and processed idempotently (same rules as D-0052). anymail normalises them for the providers it supports; the
  hand-off backend defines its own small status payload.
- A **hard bounce or complaint** marks that EmailAddress **undeliverable** and puts it in the staff queue; the next
  message goes to the person's other address if one exists.

### Domain setup

A staff page checks the sending domain's **SPF, DKIM and DMARC** records and says what is missing; the install guide
(session 9) walks through it. Gmail and Yahoo require bulk senders to authenticate their domain, publish DMARC and
offer one-click unsubscribe, so this is checked before the first send, not after mail starts bouncing.

### Templates

- **Message templates** are edited by staff in the admin: subject, HTML body and a plain-text body, per message kind.
  Defaults ship with the code; layers add their own templates.
- **Merge fields:** each sender registers the fields its message kind offers (invoice number and amount, event name
  and date, requirement and deadline). The editor lists them, and a template is checked against them on save.
- Templates are Django templates run with a **restricted set of tags and filters** (no template loading or includes
  outside the message templates), the same engine as the PDF documents (D-0043). The provider-template backend
  instead names a template stored at the provider; the merge data is the same JSON.

## Bulk email and newsletters (6.9)

- Newsletters and campaigns stay in the association's email marketing tool (D-0006, D-0010). The AMS **syncs saved
  lists** (session 7's saved searches; settled as saved lists, D-0071) to **Mailchimp or Constant Contact** through an adapter: one way for members,
  with **unsubscribes coming back** into the preference model (6.10).
- Staff can send **small messages** from the AMS (an email to a committee, an event's registrants): the recipient
  limit is a setting, default **500**. These go through the same message records, backends and preference checks as
  everything else.

## Preferences and unsubscribe (6.10)

- One **subscription topic** model (code list: newsletter, events, education, advocacy and so on; layers add theirs).
  Each topic is either **required** (invoices, receipts, requirement and membership notices, password resets: cannot
  be turned off) or **optional** (the person can opt out).
- **Every sender checks the same model**: our backends, staff messages and the list sync. A message kind always has a
  topic.
- Each optional message carries a **one-click unsubscribe** link and the `List-Unsubscribe` and `List-Unsubscribe-Post`
  headers (RFC 8058). The hand-off JSON includes the link so the outside system can do the same.
- The footer carries the **association's postal address** (CAN-SPAM), a setting.
- Opt-out is per person and topic, recorded with when and how (link, portal, staff, sync, import). The contact-point
  flags from D-0027 (no mail, no calls, no texts) stay for post, phone and SMS.
- The REALTOR® layer maps M1's `STOP_EMAIL_FLAG` and the office stop-mail flags onto these topics (session 8).

## SMS (6.11)

Later, as another backend kind of the same notification interface. Until then the "no texts" flag on Phone (D-0027)
is kept so imported opt-outs are not lost.

## Calendar feeds (6.12)

- A **public iCal feed** of published public events, and a feed per group for its meetings if the group is visible.
- A **personal feed** of the member's own registrations, at a secret URL the member can reset.
- A **.ics download** for each event and in the confirmation email.

## What this means for the REALTOR® layer

| REALTOR® need | Core piece |
|---|---|
| COE classes (COEC, COEN) and Fair Housing training | courses with credit types; roster close creates evidence |
| CE for state license renewal | credit type CE, course approval number per state |
| Education records to M1 | evidence with source "event attendance"; a signal queues the M1 update |
| `STOP_EMAIL_FLAG`, office stop-mail | layer maps them onto subscription topics |
| Business email required for R and RA | layer validation (D-0034); the notification system sends to the preferred address |

## Open questions

None left open by the owner in this session. Carried to later sessions:

| Question | Session | Proposed default |
|---|---|---|
| Event pages on the website, the portal's registration and transcript screens, saved searches for list sync | 7 | Wagtail pages fed by the events module; portal screens |
| Education and communication reports | 7 | Appendix C list |
| COE course codes and M1 education mapping | 8 | in the REALTOR® layer |
| Retention of message bodies, who may see communication history, webhook secrets | 9 | defaults set in session 9 |
| Guests, self check-in, recurring events, tracks, live Zoom/Teams, SMS, instructor pay | 12 (roadmap) | later releases |
