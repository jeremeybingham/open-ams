# Money: questions for the accountant

Prepared 2026-11-28 for the accountant's review of the money part of open-ams (milestone v0.4). The full design is in
[`07-money.md`](07-money.md); this document puts each decision in one place so it can be approved or changed item by
item. Nothing in the money part is built until this review is back.

## How to use this document

- Each item has a number (A1, A2, B1, ...). It states the question, **what we propose**, and **why** in a few lines.
- Items marked **INPUT NEEDED** are ones where we do not have a good answer and need your guidance, not just a yes or
  no. The specific questions are listed under "We need from you".
- Every item ends with an answer line. Tick **Approve** to accept the proposal as written, or tick **Change** and write
  what should be different. A short note is enough; we will follow up on anything unclear.
- The answer sheet at the end lists every item in one table, if that is easier to fill in.
- If something is missing that an association's books need, add it under section M.

## Background in brief

- **What open-ams is:** software that runs a membership association: members, renewals, events, the member website.
  It is meant for associations of about 100 to 10,000 members, in the US at first, paid in US dollars. We have no
  pilot association yet, so please answer for a **typical small to mid-size US trade or professional association**
  (often a 501(c)(6)), and say where the answer depends on the association.
- **What it is not:** it is not an accounting package. It keeps track of what each member was billed and paid, and
  hands summaries to the association's accounting package (QuickBooks or similar), where the books are kept.
- **Federated associations:** some associations collect dues for others. The first industry we support is real
  estate: a local association of REALTORS® bills its members for local, state and national dues on one invoice and
  passes the state and national parts on. The design treats this as a general feature, not a real-estate special.

A few terms used below:

| Term | Meaning here |
|---|---|
| Bill run | Producing the yearly dues invoices for many members at once |
| Bill-to | Who an invoice is addressed to and who pays it (a person, or a company paying for several people) |
| Membership term | The period a membership is paid for (a calendar year, or a year from the join date) |
| Product | Anything the association charges for: dues, an application fee, an event ticket, a donation, a store item |
| Posting | A summary entry the AMS sends to the accounting package (for example one journal entry per day) |
| Processor | The card and bank payment company (Stripe first) |

## Index

| # | Item | Kind |
|---|---|---|
| **A** | **What the AMS records** | |
| A1 | Member balances in the AMS, the general ledger in the accounting package | Approve |
| A2 | Issued invoices are never edited | Approve |
| A3 | Who an invoice is for and who pays it | Approve |
| A4 | Invoice numbering | Approve |
| A5 | Rounding | Approve |
| A6 | Cash or accrual basis | INPUT NEEDED |
| **B** | **Handing off to the accounting package** | |
| B1 | Which accounting packages | INPUT NEEDED |
| B2 | A file export first, then a live QuickBooks Online connection | Approve |
| B3 | What the postings look like | INPUT NEEDED |
| B4 | Customers in the accounting package | Approve |
| B5 | How often postings are made | Approve |
| B6 | Sent postings are locked; late changes go into the next one | Approve |
| B7 | Closed periods | INPUT NEEDED |
| B8 | Fiscal year | Approve |
| **C** | **Chart of accounts mapping** | |
| C1 | Each product maps to accounts | Approve |
| C2 | Classes, departments or locations | INPUT NEEDED |
| C3 | Unmapped items | Approve |
| **D** | **Dues and money collected for other bodies** | |
| D1 | State and national dues are a liability until passed on | Approve |
| D2 | Recording what is passed on (remittances) | Approve |
| D3 | Payments split by the processor at the time of payment | Approve |
| D4 | Refunds of amounts already passed on | INPUT NEEDED |
| D5 | Political action committee contributions | Approve |
| **E** | **Dues paid ahead (deferred revenue)** | |
| E1 | Whether to defer dues paid before the membership year starts | INPUT NEEDED |
| E2 | How deferred dues are recognised | Approve |
| **F** | **Billing** | |
| F1 | Bill runs: draft, review, then issue | Approve |
| F2 | When a renewal invoice counts as money owed | INPUT NEEDED |
| F3 | Proration for members who join mid-year | Approve |
| F4 | Late fees | Approve |
| F5 | Payment plans | Approve |
| F6 | Paying with an application | Approve |
| F7 | Overpayments and credit on account | Approve |
| **G** | **Payments and deposits** | |
| G1 | Card and bank (ACH) payments through a processor | Approve |
| G2 | Who pays the card fees | Approve |
| G3 | How processor payouts appear in the books | INPUT NEEDED |
| G4 | Cheques and cash: deposit batches | Approve |
| G5 | Failed bank payments and card disputes | Approve |
| G6 | Daily check against the processor | Approve |
| **H** | **Refunds, credits, write-offs and voids** | |
| H1 | Each correction is its own permission, with a reason | Approve |
| H2 | Refunds go back to the original payment method | Approve |
| H3 | Voids | Approve |
| H4 | Write-offs and bad debt | INPUT NEEDED |
| H5 | Second approval for large refunds and write-offs | INPUT NEEDED |
| **I** | **Sales tax** | |
| I1 | Which items are taxable | INPUT NEEDED |
| I2 | Where a sale is taxed | INPUT NEEDED |
| I3 | Own rate tables or a tax service | INPUT NEEDED |
| I4 | Tax is fixed when the invoice is issued | Approve |
| I5 | Prices exclude tax | Approve |
| I6 | Exemption certificates | INPUT NEEDED |
| I7 | Tax on refunds and credits | Approve |
| I8 | The tax report and filing | INPUT NEEDED |
| **J** | **Tax-related notices on invoices and receipts** | |
| J1 | Non-deductible part of dues (lobbying) | INPUT NEEDED |
| J2 | Donation receipts | INPUT NEEDED |
| **K** | **Reports for the bookkeeper** | |
| K1 | Monthly reports | INPUT NEEDED |
| **L** | **Records and audit** | |
| L1 | Who changed what, and why | Approve |
| L2 | How long money records are kept | INPUT NEEDED |
| L3 | A member asks to be deleted | Approve |
| **M** | **Anything we missed** | INPUT NEEDED |

---

## A. What the AMS records

### A1. Member balances in the AMS, the general ledger in the accounting package

**Proposed:** The AMS keeps a **customer ledger**: for each person or company, what they were billed, what they paid,
credits, refunds and their balance. The **general ledger** (all accounts, bank, expenses, payroll) stays in the
accounting package. The AMS sends summaries to the accounting package and never reads the books back.

**Why:** Members pay through the AMS, so it is the natural place to know who owes what. Keeping the general ledger in
a real accounting package means the bookkeeper keeps the tools they know, and we do not write accounting software.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### A2. Issued invoices are never edited

**Proposed:** A **draft** invoice can be changed freely. Once **issued**, an invoice is never edited or deleted; a
mistake is corrected by a **void** (only before any payment), a **credit note**, a **refund** or a **write-off**, each
its own record pointing at what it corrects. Totals and balances are always computed from the lines and payments,
never typed in.

**Why:** This keeps a clean audit trail and means a total sent to the accounting package can always be traced back to
the lines behind it.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### A3. Who an invoice is for and who pays it

**Proposed:** Each invoice has a **bill-to** (the person or company that pays). Each line may name the **member** it is
for, the **period** it covers and, for dues, the **membership term** it pays for. A company or a broker can receive one
invoice covering several people. Balances are kept per bill-to.

**Why:** Companies paying for their staff is common, and the member still needs to show as paid for their own
membership.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### A4. Invoice numbering

**Proposed:** One sequence of invoice numbers for the whole association, assigned when an invoice is issued (drafts
have no number), never reused, with no gaps except voided invoices, which keep their number. Credit notes have their
own sequence.

**Why:** A single unbroken sequence is the simplest thing to audit.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### A5. Rounding

**Proposed:** Amounts to the cent, rounded half up, on each invoice line (not on the invoice total).

**Why:** Rounding per line means every line on an invoice adds up exactly to the total, and a line refunded on its own
gives back exactly what was charged.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### A6. Cash or accrual basis — INPUT NEEDED

**Proposed:** The AMS sends **accrual** postings (invoices when issued, payments when received). For associations that
keep cash-basis books, the AMS also offers **cash-basis reports** built from payment dates, and the accountant can
post from those instead.

**Why:** Accrual postings carry the most information, and a cash view can always be built from payment dates. Doing
both in the postings themselves would double the work and the room for error.

**We need from you:**
1. Do the associations you see keep their books on a cash or accrual basis, or a mix (for example cash during the
   year, adjusted at year end)?
2. If cash: should the AMS send cash-basis postings directly (only payments and refunds, no invoices), so the
   bookkeeper does not need to adjust anything? That is a setting we can add.

**Your answer:** ☐ Approve ☐ Change: ______________________________

---

## B. Handing off to the accounting package

### B1. Which accounting packages — INPUT NEEDED

**Proposed:** Plan for **QuickBooks Online** first, with a general file export that other packages can import.

**Why:** QuickBooks Online is the most common package for small organizations in the US; a file export covers the rest
until there is demand for a direct link.

**We need from you:**
1. Which packages do the associations you work with use? (QuickBooks Online, QuickBooks Desktop, Sage 50, Xero,
   Aplos, Sage Intacct, other.)
2. Which one should we support first, and which second?

**Your answer:** ☐ Approve ☐ Change: ______________________________

### B2. A file export first, then a live QuickBooks Online connection

**Proposed:** First a **file export** (a general journal file: date, account, debit, credit, memo, reference, laid out
for each target package's import), plus a customer detail file. Then a **live connection to QuickBooks Online** that
sends the same entries automatically. QuickBooks Desktop gets the file export only.

**Why:** The file export works with any package and lets the bookkeeper check every entry before it goes in. A live
Desktop connection needs software installed on the association's own computer, which we want to avoid; Intuit is also
winding down Desktop sales.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### B3. What the postings look like — INPUT NEEDED

**Proposed:** **One summary journal entry per day, by account**: for example "dues income $4,200, state dues held
$1,800, card clearing $5,750, card fees $250". The detail (which member paid what) stays in the AMS and its reports.

Typical lines:

| Activity | Debit | Credit |
|---|---|---|
| Invoices issued | Accounts receivable | Income, or a liability for amounts collected for others, or deferred revenue |
| Sales tax charged | (part of the invoice) | Sales tax payable, per jurisdiction |
| Payments received | Clearing account for the payment method | Accounts receivable |
| Processor fees | Card fee expense | Clearing account |
| Refunds | Accounts receivable or income | Clearing account |
| Write-offs | Bad debt expense | Accounts receivable |

**Why:** Summaries keep the accounting package small and readable. Intuit itself advises using journal entries
sparingly, which is why the alternatives below are on the table.

**We need from you:** which of these do you prefer?
1. Daily summary journal entries by account (our proposal).
2. One sales receipt and one deposit per day (closer to how QuickBooks expects sales to arrive).
3. Every invoice and payment sent as its own transaction (most detail, largest file, customers needed in QuickBooks,
   see B4).

**Your answer:** ☐ Approve ☐ Change: ______________________________

### B4. Customers in the accounting package

**Proposed:** Members are **not** created as customers in the accounting package. The customer detail stays in the
AMS; the accounting package sees totals only.

**Why:** Keeping thousands of members in step in two systems is a common source of errors, and the bookkeeper can
always look up a member in the AMS. If you choose option 3 in B3, this changes to "yes".

**Your answer:** ☐ Approve ☐ Change: ______________________________

### B5. How often postings are made

**Proposed:** One posting per day. Cheques and cash are posted per **deposit batch** (G4), so each bank deposit is one
entry. Days with no activity have no posting.

**Why:** Daily is frequent enough to reconcile against the bank, and a deposit batch matches what appears on the bank
statement.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### B6. Sent postings are locked; late changes go into the next one

**Proposed:** Every invoice line, payment, refund and fee is posted **exactly once**. Once a posting is sent it is
locked. A later change (a void, a back-dated cheque) goes into the **next** posting, dated the day it was made, never
back into one already sent. A posting must balance before it can be sent; a failed send stays queued and shows to
staff.

**Why:** The accounting package and the AMS can always be matched entry for entry, and nothing changes behind the
bookkeeper's back.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### B7. Closed periods — INPUT NEEDED

**Proposed:** A **closed-through date** setting. When the bookkeeper closes a month, staff set the date, and the AMS
then refuses to date any money entry on or before it: a back-dated payment is posted on the first open day, with its
real date kept in the AMS for the member's record.

**Why:** It stops the AMS from sending entries into a month the bookkeeper has already reconciled.

**We need from you:**
1. Is a single "closed through" date enough, or do you need to reopen a period now and then (with what control)?
2. Should a back-dated cheque be posted on the first open day (our proposal), or refused until someone with the right
   permission reopens the period?

**Your answer:** ☐ Approve ☐ Change: ______________________________

### B8. Fiscal year

**Proposed:** The fiscal year is the association's **operating year**, already a setting in open-ams (its start month
and day). Membership years and fiscal years can differ (for example a calendar-year membership in a July-to-June
fiscal year); the reports can use either.

**Why:** One setting avoids two dates that drift apart.

**Your answer:** ☐ Approve ☐ Change: ______________________________

---

## C. Chart of accounts mapping

### C1. Each product maps to accounts

**Proposed:** Staff map each **product** to an income account (or a liability account for money collected for
others, D1), and a deferred revenue account if E1 is used. Sales tax maps to a liability account per jurisdiction.
Each payment method maps to a clearing account; card fees and write-offs to expense accounts. Account codes are typed
in, or picked from the connected package's list. The AMS does not manage the chart of accounts.

**Why:** The chart of accounts belongs to the bookkeeper; the AMS only needs to know where each kind of money goes.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### C2. Classes, departments or locations — INPUT NEEDED

**Proposed:** Each product may also carry an optional **class** (or department, or program), sent with its posting
lines.

**Why:** Associations often track income by program (education, events, membership) for budgets and the Form 990.

**We need from you:**
1. Do the associations you see use classes, locations or departments in QuickBooks? Which?
2. Is one per product enough, or does an event or a program need its own class regardless of product?

**Your answer:** ☐ Approve ☐ Change: ______________________________

### C3. Unmapped items

**Proposed:** A **default account** catches anything not mapped, and staff see a list of unmapped products before a
posting is sent, so they can fix it first.

**Why:** A posting is never blocked by one missing mapping, and nothing lands silently in the wrong account.

**Your answer:** ☐ Approve ☐ Change: ______________________________

---

## D. Dues and money collected for other bodies

### D1. State and national dues are a liability until passed on

**Proposed:** Money the association collects **for another body** (state and national dues, a political action
committee contribution) is **held for others**, a liability, not income. Each such product names the body it is
collected for and its liability account.

**Why:** It is not the local association's money, and treating it as income would overstate revenue.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### D2. Recording what is passed on (remittances)

**Proposed:** A **remittance** records money paid out to the other body: date, amount, method, reference, and which
collected lines it covers. A report per body shows collected, remitted and still owed, by period and by member.
Remittance deadlines (for example "national dues to the national body by a set date") are settings per body.

**Why:** The other body needs to know which members a payment covers, and the association needs to see what it still
owes at any time.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### D3. Payments split by the processor at the time of payment

**Proposed:** Some processors (the national REALTOR® association's own payment system, for example) split a member's
payment at the moment it is made, sending each body's share straight to that body's bank account, with each body
paying the card fee on its own share. The AMS records those shares as **remittances already settled by the
processor**, so the liability clears without a cheque. Only the local share reaches the local association's bank.

**Why:** The books then show the full invoice, the full liability and its settlement, rather than only the net amount
that reached the bank.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### D4. Refunds of amounts already passed on — INPUT NEEDED

**Proposed:** Refunding a member reduces what is owed to the other body. If that body has already been paid, the
remittance report shows the amount as **owed back to the association**, and staff recover it (usually by deducting it
from the next remittance).

**Why:** The association refunds the member in full, then settles with the other body as usual.

**We need from you:**
1. Is "deduct from the next remittance" the normal practice, or should the AMS expect a separate refund from the
   other body?
2. Which account should hold the amount owed back in the meantime: the same liability account (going negative), or a
   receivable from that body?

**Your answer:** ☐ Approve ☐ Change: ______________________________

### D5. Political action committee contributions

**Proposed:** A contribution to a PAC (for example the state REALTORS® PAC) is a separate, clearly voluntary line on
the dues invoice; it is held for the PAC (a liability, never income), may be paid only from **personal funds** (never
on a company's invoice or payment), and is forwarded on a schedule (weekly by default) with a report of what has not
been forwarded yet. Donor details required for the PAC's reports (name, address, employer and occupation above a
threshold) are kept with it.

**Why:** These are the rules the national association describes for its PAC; the exact federal and state rules are
checked again before building.

**Your answer:** ☐ Approve ☐ Change: ______________________________

---

## E. Dues paid ahead (deferred revenue)

### E1. Whether to defer dues paid before the membership year starts — INPUT NEEDED

**Proposed:** Every invoice line records the period it covers, so either treatment is possible. A setting, **off by
default**: when on, dues for a period that has not started yet post to **deferred revenue** and move to income as the
period passes.

**Why:** Most dues are billed in the autumn for the next calendar year. If the fiscal year is the calendar year and the
association does not defer, December's renewals show as this year's income. Whether that matters depends on the
association's size, its basis (A6) and whether it is audited.

**We need from you:**
1. Should deferral be **on** or **off** by default for a typical association?
2. Does it apply only to dues, or also to other prepaid items (event registrations paid months ahead, multi-year
   memberships)?

**Your answer:** ☐ Approve ☐ Change: ______________________________

### E2. How deferred dues are recognised

**Proposed:** When deferral is on, income is recognised **evenly by month** over the period the line covers (a $240
annual line moves $20 a month), by one posting at each month's end.

**Why:** Monthly straight-line recognition is simple, matches monthly closes, and is how most associations treat a
one-year membership.

**Your answer:** ☐ Approve ☐ Change: ______________________________

---

## F. Billing

### F1. Bill runs: draft, review, then issue

**Proposed:** Staff choose the membership types, the term and the issue and due dates. The AMS builds a **draft** run
(one invoice per bill-to, a line per member and product). Staff review the totals and any exceptions, then **issue**
it: the invoices get their numbers and are emailed. Members on anniversary terms (a year from their join date) are
billed by a daily job a set number of days before their term ends.

**Why:** A draft lets staff catch mistakes before anything is sent or posted.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### F2. When a renewal invoice counts as money owed — INPUT NEEDED

**Proposed:** An issued renewal invoice is a **receivable** from the day it is issued (accrual, A6). If the member does
not renew and their membership lapses, the unpaid renewal invoice is **voided**, not written off, because the member
never received the membership.

**Why:** This follows accrual accounting, and voiding at lapse keeps receivables from filling up with renewals nobody
intends to pay. The other common practice is to treat renewal invoices as **notices** that post nothing until paid.

**We need from you:**
1. Post renewal invoices as receivables when issued (our proposal), or only when paid?
2. If posted when issued: is a void at lapse right, or should they be written off (H4)?
3. Does the answer differ for new-member invoices and event invoices (where a service has been delivered)?

**Your answer:** ☐ Approve ☐ Change: ______________________________

### F3. Proration for members who join mid-year

**Proposed:** A setting per membership type: no proration, **by month (default)**, by quarter, or by day; optional
rounding to whole dollars; and a cut-off date after which a new member's first term runs to the end of the following
year. Dues set by another body (national dues) may follow that body's own proration rule.

**Why:** These are the options competing systems offer and associations ask for.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### F4. Late fees

**Proposed:** Per membership type, a fixed amount or a percentage, applied a set number of days after the due date.
The AMS prepares the late fees as a batch and **staff confirm** them before they are added; each fee is its own
invoice line mapped to a late-fee income account.

**Why:** Late fees are sensitive with members; a person checks the list before they go out.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### F5. Payment plans

**Proposed:** If the membership type allows it, an invoice may be paid in **2 to 12 instalments** on a schedule,
charged to a saved payment method. The invoice stays one invoice; each instalment is a payment against it.

**Why:** Some competitors offer this and some members need it. Keeping one invoice keeps the receivable and the
membership term simple.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### F6. Paying with an application

**Proposed:** Submitting a membership application creates its invoice (application fee and first dues) and takes
payment. If the application is rejected or withdrawn, staff choose a **refund** or a **credit on account**.

**Why:** Associations want payment up front; rejection is rare and handled case by case.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### F7. Overpayments and credit on account

**Proposed:** A payment larger than what it is applied to leaves an **unapplied credit** on the payer's account. It is
used against the next invoice, or refunded on request. A report lists unapplied credits.

**Why:** Overpayments and duplicate payments happen; they should be visible and never lost.

**Your answer:** ☐ Approve ☐ Change: ______________________________

---

## G. Payments and deposits

### G1. Card and bank (ACH) payments through a processor

**Proposed:** Online payments go through a payment processor, **Stripe** first (others can be added). Members pay by
**card** or **bank transfer (ACH)**. An ACH payment stays **pending** until it clears (a few days) and can still fail.
Card numbers never touch the association's systems; only the processor's references are stored. Members may save a
payment method (stored at the processor) and opt in to **autopay**, with their consent recorded.

**Why:** This is the safest and cheapest way to take payments and keeps the association's card security obligations
at the lightest level.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### G2. Who pays the card fees

**Proposed:** The **association pays** the processing fees by default. Adding a surcharge or convenience fee is an
option, **off by default**, because card network rules and some states restrict it.

**Why:** It is the usual practice and avoids legal risk; associations that want a surcharge can turn it on once its
rules are checked.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### G3. How processor payouts appear in the books — INPUT NEEDED

**Proposed:** Card and ACH payments are recorded **gross** into a **clearing account** for the processor (like
"undeposited funds"). Fees are recorded as an **expense**. When the processor pays out to the bank, the payout is
posted from the clearing account to the bank account, so the clearing account empties and the bank entry matches the
statement. A **payout report** lists each payout's payments, refunds, fees and disputes.

**Why:** Recording income gross and fees as an expense shows the true income and the true cost of taking cards, and
the payout report lets the bookkeeper match each bank line in seconds.

**We need from you:**
1. One clearing account per processor, or one per payment method (cards, ACH)?
2. Should the AMS post the payout itself (clearing to bank), or leave that to the bookkeeper's bank feed in the
   accounting package? Doing both would count it twice.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### G4. Cheques and cash: deposit batches

**Proposed:** Staff enter cheques and cash with the payer, cheque number and the invoices they pay. Payments go into a
**deposit batch** (bank account, date, expected total). When the batch matches the deposit slip it is closed, locked,
and posted as one entry.

**Why:** One posting per bank deposit is what the bank statement shows.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### G5. Failed bank payments and card disputes

**Proposed:** If an ACH payment fails or a card payment is disputed (a chargeback), the payment is **reversed**, the
invoice is **open again**, and the case shows to staff. A dispute fee charged by the processor is an expense. If the
association wins the dispute, the payment is restored.

**Why:** The member's balance must reflect what was actually collected; a reversal is clearer than editing the payment.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### G6. Daily check against the processor

**Proposed:** Each night the AMS compares the processor's records with its own and lists any difference for staff.

**Why:** It catches missed or duplicated payments before the month is closed.

**Your answer:** ☐ Approve ☐ Change: ______________________________

---

## H. Refunds, credits, write-offs and voids

### H1. Each correction is its own permission, with a reason

**Proposed:** Issuing an invoice, voiding, issuing a credit note, refunding, writing off, changing a price on a draft
and closing a deposit batch are **separate permissions**. Each correction needs a reason (from a list) and a note, and
shows on the member's record.

**Why:** The association can decide who may do what (for example front-desk staff record cheques but cannot refund).

**Your answer:** ☐ Approve ☐ Change: ______________________________

### H2. Refunds go back to the original payment method

**Proposed:** A refund goes back to the original card or bank account through the processor where possible; otherwise
it is recorded as a refund by cheque.

**Why:** Card rules expect it, and it avoids sending money to the wrong place.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### H3. Voids

**Proposed:** An invoice can be voided only while **nothing has been paid** on it. A void of an invoice already posted
appears as a reversal in the next posting (B6), on the day of the void. Once anything is paid, corrections use credit
notes and refunds.

**Why:** A void undoes an invoice that should not have existed; once money has moved, the money trail must stay
visible.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### H4. Write-offs and bad debt — INPUT NEEDED

**Proposed:** A write-off closes an unpaid balance to **one bad-debt expense account**. It can be undone (if the member
later pays) by a reversal, not by editing.

**Why:** It is the simplest arrangement and the one most small associations use.

**We need from you:**
1. One bad-debt account, or a different account per kind of item (dues, events)?
2. For dues, is a write-off ever right, or should unpaid dues always be voided at lapse (F2)?

**Your answer:** ☐ Approve ☐ Change: ______________________________

### H5. Second approval for large refunds and write-offs — INPUT NEEDED

**Proposed:** An optional second approval for refunds and write-offs above an amount the association sets. **Off by
default.**

**Why:** Small associations often have one or two staff, and a required second approver would block them.

**We need from you:**
1. Should it be **on** by default? If so, at what amount would you suggest for a small association?
2. Should any other action need a second approval (voids, manual credits)?

**Your answer:** ☐ Approve ☐ Change: ______________________________

---

## I. Sales tax

The owner has decided that sales tax is **in scope**: the AMS calculates and records it, because it is where taxable
sales happen (store items, some events, publications). The details below are proposals.

### I1. Which items are taxable — INPUT NEEDED

**Proposed:** Each product has a **tax category** ("dues", "donation", "general goods", "admission", "digital
product", and others staff can add). Dues and donations are **not taxable** by default.

**We need from you:**
1. For associations in the states you work in, which kinds of items are usually taxable: store goods, event admission,
   meals at events, courses and continuing education, publications, digital downloads, advertising, sponsorships?
2. Are membership dues ever taxable where you work (some states tax dues that buy goods or services)?

**Your answer:** ☐ Approve ☐ Change: ______________________________

### I2. Where a sale is taxed — INPUT NEEDED

**Proposed:** A setting per tax category: taxed at the **association's own location** (the default, for most sales), at
the **event venue** (admission), or at the **ship-to address** (goods shipped to members).

**We need from you:**
1. Is this split right for the associations you see?
2. Do any of them sell into other states enough to have to collect tax there?

**Your answer:** ☐ Approve ☐ Change: ______________________________

### I3. Own rate tables or a tax service — INPUT NEEDED

**Proposed:** The AMS has its own **rate tables** (state, county, city and district rates per category, with the date
each rate starts), maintained by staff. An association that sells in many places can connect an outside **tax
service** (Stripe Tax, Avalara or similar) instead.

**Why:** A small association selling in one place needs only a handful of rates, and should not have to pay for a tax
service; the outside service is there for the ones that need it.

**We need from you:** is staff-maintained rates a realistic default for a small association, or should we recommend a
tax service from the start?

**Your answer:** ☐ Approve ☐ Change: ______________________________

### I4. Tax is fixed when the invoice is issued

**Proposed:** Tax is calculated on a draft and **frozen when the invoice is issued**: each line keeps its category, the
taxable amount and one tax line per jurisdiction (rate and amount). A later rate change never alters an issued
invoice. Tax is rounded per line (A5), with per-invoice rounding as a setting.

**Why:** What the member was charged must never change after the fact.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### I5. Prices exclude tax

**Proposed:** Prices are entered **before tax**, and tax is added on the invoice. Tax-inclusive prices are a setting for
countries that use them.

**Why:** This is the US norm.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### I6. Exemption certificates — INPUT NEEDED

**Proposed:** A person or company can be **tax-exempt** in given jurisdictions with a **certificate on file** (a stored
document with its number and expiry date). When a certificate expires, the exemption stops and staff are told. Staff
with a permission can exempt a single line, with a reason.

**We need from you:**
1. What must be kept with a certificate (copy of the form, issuing state, number, expiry, buyer type)?
2. Are certificates that never expire common, and how should the AMS treat them?

**Your answer:** ☐ Approve ☐ Change: ______________________________

### I7. Tax on refunds and credits

**Proposed:** Credit notes, refunds and write-offs reverse tax **in proportion** to the amount they reverse, against
the same jurisdictions as the original invoice.

**Why:** It keeps the tax liability correct without staff working out tax by hand.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### I8. The tax report and filing — INPUT NEEDED

**Proposed:** Tax collected is a liability per jurisdiction (C1) in the postings. A **tax report** per jurisdiction and
period gives taxable sales, exempt sales and tax collected, net of refunds. **Filing returns and paying the tax
authority stay outside the AMS**; a payment to the authority can be recorded like a remittance (D2).

**We need from you:**
1. What filing periods should the report support (monthly, quarterly, yearly)?
2. What figures does a typical state return ask for that the report should show?

**Your answer:** ☐ Approve ☐ Change: ______________________________

---

## J. Tax-related notices on invoices and receipts

These were not in the earlier plan; we added them for your view.

### J1. Non-deductible part of dues (lobbying) — INPUT NEEDED

**Proposed:** A setting for the **percentage of dues that is not deductible** as a business expense because it is
spent on lobbying or political activity, with wording printed on dues invoices and receipts. Set by the association
each year; empty by default.

**Why:** A 501(c)(6) that lobbies must tell members the non-deductible share of their dues (or pay a proxy tax
instead). The AMS is where the invoices are produced, so it should be able to print the notice.

**We need from you:**
1. Is a single percentage per year enough, or can it differ by membership type or by the body the dues are collected
   for (local, state, national each publish their own)?
2. Is there standard wording you recommend?

**Your answer:** ☐ Approve ☐ Change: ______________________________

### J2. Donation receipts — INPUT NEEDED

**Proposed:** Donation products (to a foundation or scholarship fund run by the association) can carry receipt wording:
the organization's name and tax status, the amount, and whether anything was received in return. A yearly donation
summary per donor is a report.

**Why:** Donors need a written acknowledgement for larger gifts, and a gift that buys something (a dinner ticket) must
say what the donor received.

**We need from you:**
1. Do the associations you see take tax-deductible donations through the association, or only through a separate
   foundation with its own books?
2. If a separate foundation: should the AMS treat its donations as collected for another body (D1)?

**Your answer:** ☐ Approve ☐ Change: ______________________________

---

## K. Reports for the bookkeeper

### K1. Monthly reports — INPUT NEEDED

**Proposed:** These reports, by any date range:

| # | Report | Shows |
|---|---|---|
| K1.1 | Receivables aging | Open balances by bill-to: current, 30, 60, 90+ days |
| K1.2 | Payments and deposits | Payments by method and day; deposit batches; processor payouts with fees |
| K1.3 | Revenue by product and by account | Billed, credited and refunded, by product, account and class |
| K1.4 | Collected for others | Collected, remitted and owed, per body and member |
| K1.5 | Sales tax | Taxable, exempt and tax collected, per jurisdiction |
| K1.6 | Unapplied credits | Credits on account not yet used or refunded |
| K1.7 | Posting history | Each posting sent, its lines and the records behind them |
| K1.8 | Deferred revenue (if E1 is on) | Balance deferred and recognised each month |

**We need from you:** which of these would you use, which are missing (for example a month-end reconciliation report,
a year-end audit pack), and what columns matter most?

**Your answer:** ☐ Approve ☐ Change: ______________________________

---

## L. Records and audit

### L1. Who changed what, and why

**Proposed:** Every money action goes through one place in the software, which records **who** did it, **when** and
**why**. A full change history is kept beside it and cannot be edited.

**Why:** An auditor can trace any figure back to the person and the reason behind it.

**Your answer:** ☐ Approve ☐ Change: ______________________________

### L2. How long money records are kept — INPUT NEEDED

**Proposed:** Invoices, payments, postings and their history are kept **indefinitely** by default; an association can
set a retention period, but never below **seven years**.

**Why:** Money records are small, and deleting them early can harm an audit or a tax enquiry.

**We need from you:** is seven years the right minimum, or should it be longer for some records (for example
donation records)?

**Your answer:** ☐ Approve ☐ Change: ______________________________

### L3. A member asks to be deleted

**Proposed:** The member is **anonymised** (name, contact details and free text cleared), but their invoices, payments
and remittance records stay, linked to the anonymised record.

**Why:** Privacy law allows records to be kept where the law or the books need them; removing them would break the
totals already sent to the accounting package and to other bodies.

**Your answer:** ☐ Approve ☐ Change: ______________________________

---

## M. Anything we missed — INPUT NEEDED

Is there anything an association's books need from its membership system that is not covered above? For example:
grants, sponsorship invoicing, advertising sales, multi-year memberships, lifetime members, budget figures, year-end
close steps, Form 990 support, or anything your clients have struggled with in other systems.

Notes: ____________________________________________________________

---

## Answer sheet

Tick or note each item here if you prefer a single page. "A" = approve as recommended; anything else, write the
change.

| # | Item | Answer (A, or the change) |
|---|---|---|
| A1 | Member balances in the AMS, general ledger in the accounting package | |
| A2 | Issued invoices are never edited | |
| A3 | Who an invoice is for and who pays it | |
| A4 | Invoice numbering | |
| A5 | Rounding | |
| A6 | Cash or accrual basis | |
| B1 | Which accounting packages | |
| B2 | File export first, then QuickBooks Online | |
| B3 | What the postings look like | |
| B4 | Customers in the accounting package | |
| B5 | How often postings are made | |
| B6 | Sent postings are locked | |
| B7 | Closed periods | |
| B8 | Fiscal year | |
| C1 | Each product maps to accounts | |
| C2 | Classes, departments or locations | |
| C3 | Unmapped items | |
| D1 | Dues for other bodies are a liability | |
| D2 | Remittances | |
| D3 | Payments split by the processor | |
| D4 | Refunds of amounts already passed on | |
| D5 | PAC contributions | |
| E1 | Whether to defer dues paid ahead | |
| E2 | How deferred dues are recognised | |
| F1 | Bill runs | |
| F2 | When a renewal invoice counts as money owed | |
| F3 | Proration | |
| F4 | Late fees | |
| F5 | Payment plans | |
| F6 | Paying with an application | |
| F7 | Overpayments and credit on account | |
| G1 | Card and ACH payments | |
| G2 | Who pays the card fees | |
| G3 | How processor payouts appear | |
| G4 | Cheques and cash: deposit batches | |
| G5 | Failed bank payments and disputes | |
| G6 | Daily check against the processor | |
| H1 | Permissions and reasons for corrections | |
| H2 | Refunds to the original method | |
| H3 | Voids | |
| H4 | Write-offs and bad debt | |
| H5 | Second approval | |
| I1 | Which items are taxable | |
| I2 | Where a sale is taxed | |
| I3 | Own rate tables or a tax service | |
| I4 | Tax fixed at issue | |
| I5 | Prices exclude tax | |
| I6 | Exemption certificates | |
| I7 | Tax on refunds and credits | |
| I8 | Tax report and filing | |
| J1 | Non-deductible part of dues | |
| J2 | Donation receipts | |
| K1 | Monthly reports | |
| L1 | Who changed what, and why | |
| L2 | How long money records are kept | |
| L3 | A member asks to be deleted | |
| M | Anything we missed | |

## Where these come from

For the project: each item maps to the provisional decisions in [`../decisions.md`](../decisions.md) and the sections
of [`07-money.md`](07-money.md). The accountant's answers become new decisions that supersede the provisional ones.

| Items | Decisions | `07-money.md` |
|---|---|---|
| A1-A5 | D-0044 | 5.1 |
| A6, F2 | D-0044, D-0051 | question 6 |
| B1-B6 | D-0046, D-0047 | 5.2, 5.3 |
| B7, B8 | D-0177 (operating year) | question 10 |
| C1-C3 | D-0048 | 5.4 |
| D1-D4 | D-0049, D-0089 | 5.5, 5.13 |
| D5 | D-0091 | `10-realtor-layer.md` 8.11 |
| E1, E2 | D-0050 | 5.6 |
| F1-F7 | D-0051, D-0052 | 5.7, 5.8 |
| G1-G6 | D-0052 | 5.8-5.10 |
| H1-H5 | D-0053 | 5.11 |
| I1-I8 | D-0055 | 5.12 |
| J1, J2 | new | new |
| K1 | D-0074, D-0174 (standard reports) | question 11 |
| L1-L3 | D-0044, D-0101 | `11-operations.md` 9.8, 9.15 |
