# Money: billing, payments and the accounting hand-off

Session 5, 2026-11-27. What the AMS records about money, and what it hands to the accounting package. Questions are
from [`00-plan-for-the-plan.md`](00-plan-for-the-plan.md) section "Session 5".

**This session is provisional.** The owner's accountant has not reviewed it yet. The owner accepted the proposed
answers below as working decisions, with one change: **sales tax is in scope and handled by the core** (5.12) so later sessions can build on them; building the money modules waits until the
accountant has reviewed this document, and the plan expects changes. Every decision from this session (D-0044 to
D-0055 in [`../decisions.md`](../decisions.md)) has the status **provisional**. The questions for the accountant are
at the end; their answers become new decisions that supersede these where they differ.

Builds on D-0006 (accounting is a thin layer), D-0010 (no general ledger), D-0021 (Decimal money, UTC, one currency),
D-0024 (modules depend downward), D-0029/D-0035 (federation, other associations), D-0037 (terms as rows), D-0038
(payment with the application) and D-0039 (the "paid" rule type).

Read for this session: research C-04 (dues billing automation), C-05 (NAR eCommerce / payment gateway), I-12
(QuickBooks), I-13 (proration); session 4 output.

## What the research asks for

- **C-04 dues billing:** bill runs for all or selected members; three-tier dues (national + state + local, often on
  one bill); proration for mid-year joins; late fees after a grace period; autopay; matching payments to invoices.
  Competitors: Tangilla has a bill run with draft review, reminders, late fees and RPAC; Rapattoni offers 2 to 12
  payments a year. Estimate given: 6 to 8 weeks.
- **C-05 NAR eCommerce:** "integration with NAR's payment network for dues splits" (RAMCO, Rapattoni, Tangilla). No
  more detail in the research; checked below (5.13).
- **I-12 QuickBooks:** export, or direct sync (iMIS syncs directly; others export).
- **I-13 proration:** prorated dues for mid-year joins.

## Modules

Two core modules and one platform piece:

| Piece | Holds | Sits |
|---|---|---|
| `billing` | products and fees, prices, invoices, payments, credits, refunds, balances, bill runs, deposits, remittances | above `requirements` |
| `accounting` | account mapping, postings (journals) to the accounting package, exports and connectors | above `billing` |
| `open_ams.payments` (platform) | the payment gateway interface and its adapters (Stripe first) | below the modules |

Proposed stack, to confirm in session 6: people → groups → memberships → requirements → billing → events and
accounting. *(Confirmed in session 6, D-0056.)* Events sit above billing because registrations create invoice lines; billing never imports events and
links back to what was sold through a generic source reference.

## Where the AMS stops (5.1)

The AMS keeps a **customer ledger**: what each person or organization was billed, paid, credited and refunded, and
their balance. The **general ledger** stays in the accounting package (D-0010). The AMS **posts** summaries of its
activity to the accounting package (5.3); it never reads the general ledger back.

Records in `billing`:

- **Account holder:** a Person or an Organization. Every invoice has a **bill-to** (who pays) and each line may name a
  **member** (who it is for), so a company or broker can pay for several people (session 8 details the broker case).
- **Product (fee item):** code, label, kind (dues, application fee, late fee, event, donation, store, other), the
  account mapping (5.4), its tax category (5.12), and whether it is collected for another body (5.5). Products are data (D-0033); layers add
  their own (NAR and state dues).
- **Price:** dated price rows per product, so next year's dues can be set before the bill run without touching this
  year's. A membership type links to its dues products (D-0034); one type can carry several lines (local, state,
  national).
- **Invoice:** number (sequential, never reused), bill-to, issue date, due date, status (draft, open, paid, part paid,
  void, written off), source (bill run, application, registration, staff), PDF from a template (D-0023).
- **Invoice line:** product, description, quantity, unit price, amount, the member it is for, the **service period**
  (start and end date), the **membership term** it pays for (D-0037), the body it is collected for, if any, and its
  **tax lines** (5.12).
- **Payment:** amount, date, method (card, ACH, cheque, cash, other), gateway reference, status, deposit batch.
- **Allocation:** a payment applied to one or more invoices; an unapplied amount stays as **credit** on the account.
- **Credit note, refund, write-off:** separate records that reference what they correct.

**Issued records are never edited.** A draft invoice can change; once issued, corrections are made by a void (before
any payment), a credit note, a refund or a write-off. Every money change goes through one **ledger service** (the
same pattern as the membership lifecycle, D-0036), which records who did it and why. The full change history
(pghistory, D-0021) sits beside it.

Totals are computed from lines and allocations, never typed in; a balance is the sum of the ledger rows. Rounding:
two places, half-up, per line.

## Which packages, file or connection (5.2)

**Proposed, for the accountant to decide:** start with a **file export** that any package can import, then a **live
connection to QuickBooks Online**. Both sit behind one **posting connector** interface in `accounting`, so more
packages (Xero, Sage) are adapters.

- **Export file:** a general journal CSV (date, account, debit, credit, memo, reference) plus a customer-level detail
  file. The exact layout for each target package (QuickBooks Online journal import, QuickBooks Desktop IIF, Sage 50
  general journal import) is taken from that package's documentation when we build it; the accountant names the
  packages that matter.
- **QuickBooks Online connection:** OAuth 2.0 to the Intuit Accounting API, posting **journal entries**; customers in
  QuickBooks are not created by default (the customer detail stays in the AMS). Intuit's own guidance is to use
  journal entries sparingly, which is one of the accountant questions: summary journals, or sales receipts and
  deposits per day.
- QuickBooks Desktop gets only the file export; Intuit has been winding down Desktop sales, and a live Desktop
  connection needs a local connector (Web Connector) we do not want to run.

## Detail sent (5.3)

**Daily summary journals by account**, one posting per day (or per deposit batch, 5.9), with the detail kept in AMS
reports. A posting:

- covers a closed date range and lists its source rows, so every invoice line, payment, refund and fee is posted
  **exactly once**; a row's posting is recorded on the row;
- is **locked** once sent: a late change (a void, a back-dated payment) goes into the next posting, never back into a
  sent one;
- balances (debits equal credits) before it can be sent; a failed send stays queued with the error shown to staff
  (job through `open_ams.jobs`, D-0019).

Typical journal lines: invoices issued (debit receivables, credit income, liability or deferred revenue per line),
sales tax (credit the tax liability per jurisdiction), payments (debit the undeposited funds or clearing account per method, credit receivables), processor fees (debit fee
expense, credit clearing), refunds and write-offs.

## Chart of accounts mapping (5.4)

Staff map each **product** to accounts: income (or liability for other bodies, 5.5), deferred revenue (if used, 5.6)
and an optional class or department. Sales tax maps to a liability account per jurisdiction. Payment methods map to clearing accounts; processor fees and write-offs to
expense accounts. A default account catches anything unmapped, and the staff queue lists unmapped products before a
posting runs. Account codes are typed in (or picked from the connected package's list); the AMS does not manage the
chart of accounts.

## Dues collected for other bodies (5.5)

**Proposed, to confirm with the accountant:** money collected for another body (state and national dues, a PAC
donation passed on) is **held for others**, a liability, not income.

- A product names the **body it is collected for** (an Organization of kind association, D-0029) and a liability
  account.
- A **remittance** records money paid out to that body: date, amount, method, reference, and which collected lines it
  covers. Remittance reports per body show collected, remitted and owed, by period and by member.
- When a processor **splits the payment at source** (NAR eCommerce, 5.13), the remittance is recorded from the
  processor's report instead of a manual payment; the liability clears the same way.
- Refunds of lines collected for others reduce what is owed to that body; if already remitted, the report shows the
  amount to recover.

This is a general feature: any federated industry uses it, and the REALTOR® layer mostly adds products and dates.

## Deferred revenue (5.6)

Every invoice line records its **service period**, so the accounting can be done either way. **Proposed:** a setting,
off by default. When on, a line paid before its service period starts posts to deferred revenue, and a monthly
posting moves it to income as the period passes. The accountant decides whether the association wants this.

## Bill runs, proration and late fees (5.7)

- **Bill runs:** a staff member chooses the membership types, the term and the issue and due dates; a job builds a
  **draft** run (one invoice per bill-to, lines per member and product). Staff **review** it (totals, exceptions,
  members skipped and why), then **issue** it; issuing numbers the invoices and sends them through the notification
  system (session 6). A draft can be rebuilt or deleted; an issued run cannot.
- **Renewal invoices** for anniversary terms come from a daily job on the same pattern, a set number of days before
  each term ends.
- **Proration** is a setting per membership type: none, by month (default), by quarter or by day; with an option to
  round to whole dollars and a "join after this date, the first term runs to the end of next year" setting. Layers
  may register their own proration rule (NAR's own proration of national dues, session 8).
- **Late fees** per type: an amount or a percentage, applied a set number of days after the due date. Following
  D-0041, a job **prepares** the late fees as a batch and **staff confirm** it.
- **Reminders** before and after the due date are automatic (session 6), like requirement reminders.
- The **"paid" requirement rule type** (D-0039) is registered by billing: met when the invoice for the term is paid.
  **Good standing** (D-0043) checks for an **overdue balance**: open invoices past their due date, minus credits.
- **Payment with an application** (D-0038): submitting the application creates its invoice and takes payment. If the
  application is rejected or withdrawn, staff refund or credit it; the application screen offers both.

## Payments (5.8)

- A **gateway interface** in `open_ams.payments` with **Stripe** as the first adapter. Others (and NAR eCommerce, if
  it is a gateway, 5.13) are adapters.
- **Card data never touches our servers:** Stripe's hosted payment page or its embedded payment fields only, keeping
  the association at the lightest PCI self-assessment (to check against the current PCI DSS guidance in session 9).
  We store only Stripe's IDs.
- **Methods:** cards and **ACH** bank payments (Stripe offers both; ACH settles in days, so a payment stays pending
  until it clears and can still fail).
- **Saved methods and autopay:** a member may save a method (stored at Stripe) and opt in to autopay; renewal
  invoices are charged on the due date. Consent is recorded with date and wording. Failed charges retry on a schedule
  and land in the staff queue.
- **Payment plans:** an invoice may be split into 2 to 12 instalments (research: Rapattoni) on a schedule, if the
  type allows it; each instalment is charged to the saved method.
- **Who pays processing fees:** the association, by default. A convenience fee or surcharge is an option, off by
  default, because card network rules and some states restrict surcharges; check the rules before building it.
- **Gateway events** (webhooks) are verified, stored and processed idempotently (the same event twice changes
  nothing); a nightly job compares recent gateway activity with the ledger and flags differences.

## Cheques, cash and deposits (5.9)

Staff enter cheques and cash with the payer, cheque number and allocation. Payments go into a **deposit batch**
(bank account, date, expected total); a closed batch is locked, its total matches the bank deposit slip, and it is
posted as one entry.

## Processor payouts and bank deposits (5.10)

The Stripe adapter fetches **payouts** and their balance transactions: each payout lists the payments, refunds, fees
and disputes it contains. A **payout report** per payout shows the gross, the fees and the net that reached the bank,
so staff and the bookkeeper can match it to the bank statement. Fees are posted as expense (5.3), so the clearing
account empties when the payout is posted.

## Refunds, credits, write-offs and voids (5.11)

- Each action is its own **permission** (issue invoice, void, credit note, refund, write-off, change a price on a
  draft, close a deposit batch). Staff roles bundle them (session 9).
- Refunds go back to the **original method** through the gateway where possible; otherwise they are recorded as a
  cheque refund.
- All of them go through the ledger service with a reason code and note, and show on the member page.
- Optional second approval for refunds and write-offs above an amount: a setting, off by default.

## Sales tax (5.12)

**Owner's change:** sales tax is **in scope and handled by the core** (D-0055), not left for later or to a layer. The
proposal was "out of scope at first". Associations sell taxable things (store items, some events, publications), and
the AMS is where the sale happens, so it is the place that must charge the tax.

What the core does:

- **Tax categories** (a code list, D-0033): each product has one (for example "exempt dues", "general goods",
  "admission", "digital"). Dues and donations default to a non-taxable category. Layers add categories through data
  migrations.
- **Tax jurisdictions and rates:** tables of jurisdictions (state, county, city, district; any country, D-0014) with
  **dated rates per category**, so a rate change takes effect on its date and old invoices keep the old rate. Staff
  maintain them, or a rate source fills them (below).
- **Where a sale is taxed:** a setting per tax category: at the **association's location** (default; most dues-paying
  sales), at the **event's venue** (admission), or at the **ship-to address** (goods shipped). The engine picks the
  jurisdictions from that address and adds up their rates.
- **Tax calculation interface:** the built-in engine uses the rate tables; an **adapter** can hand the calculation to
  an outside tax service (Stripe Tax, Avalara and similar) for associations that sell in many places. Same pattern as
  the payment gateway (5.8); the built-in engine needs no outside service (D-0020).
- **On the invoice:** tax is calculated when a draft is built and **frozen when the invoice is issued**: each line
  keeps its category, taxable amount, and one **tax line per jurisdiction** (rate and amount). Rounding per line or per
  invoice is a setting (per line by default). Prices are tax-exclusive by default; tax-inclusive pricing is a setting
  for countries that use it.
- **Exemptions:** a person or organization can be **tax-exempt** for given jurisdictions with a certificate on file
  (a document with number and expiry, as in D-0039's "document on file"); an expired certificate stops the exemption
  and shows in the staff queue. Staff with a permission can exempt a single invoice line, with a reason.
- **Corrections:** credit notes, refunds and write-offs reverse tax in proportion to the amount they reverse, against
  the jurisdictions of the original invoice.
- **Accounting:** tax collected is a **liability** per jurisdiction (mapped like other accounts, 5.4) and goes into the
  daily postings (5.3). A **tax report** per jurisdiction and period gives taxable sales, exempt sales and tax
  collected, net of refunds, for filing.
- **Not done by the core:** filing returns and paying the tax authority (the bookkeeper or the tax service does that;
  the AMS can record the payment like a remittance, 5.5), and keeping a nationwide rate database up to date (staff
  tables or the adapter).

## NAR eCommerce (5.13)

**Checked 2026-11-27** (NAR pages, some archived; state association pages; one AMS vendor help page). These details
must be confirmed against current NAR policy in session 8.

- NAR eCommerce is NAR's own online dues payment and transfer system. Local associations collect national, state and
  local dues together; NAR and the state set their amounts, which the member sees with the local fees.
- With eCommerce the payment can be **split at payment** into the local, state and national bank accounts, each body
  paying the card fee on its share. Payments outside the split (cheques, other gateways) must be **remitted** by the
  local association, through eCommerce transfers (by association ID, with the dues year and breakdown) or by cheque
  with a transmittal form.
- Remittance deadlines exist (one state association example: national dues due to NAR January 1, locals remit to the
  state by February 14, the state remits national dues by March 31; new-member dues within a set time after
  collection). These are layer settings, not core.
- AMS vendors expose the split as configuration (for example "update NAR eCommerce dues split" in one vendor's help).

**Proposal:** NAR eCommerce **adds to** Stripe rather than replacing it. The core handles it with two general
features: products collected for other bodies (5.5) and remittances, including remittances settled by the processor.
The REALTOR® layer adds the dues products, the remittance dates and, once we know how vendors connect to it, an
eCommerce adapter (as a gateway or as a remittance channel). How a vendor or an association connects to eCommerce is
a question for session 8, alongside M1 access.

**Session 8 update:** eCommerce is a payment gateway adapter beside Stripe, built when access exists (D-0089,
which supersedes D-0054); see [`10-realtor-layer.md`](10-realtor-layer.md).

## Questions for the accountant

These decide whether the provisional decisions stand. Each has the proposal in brackets. The version to send to
the accountant, in plain language with one numbered item per decision and an answer line for each, is
[`07-money-accountant-review.md`](07-money-accountant-review.md) (2026-11-28).

1. Which accounting packages do the associations we expect use, and which first? [file export, then QuickBooks
   Online]
2. Daily summary journals, or one sales receipt / deposit per day, or every invoice and payment as its own
   transaction? [daily summary journals by account]
3. Should customers exist in the accounting package, or only in the AMS? [only in the AMS]
4. Dues collected for state and national: liability until remitted? [yes]
5. Deferred revenue for dues paid ahead of the service period: needed, and recognised monthly? [setting, off by
   default; monthly when on]
6. Cash or accrual basis, and does the AMS need to support both? [accrual postings; cash-basis reports from payment
   dates]
7. Undeposited funds / clearing accounts per payment method and processor fees as expense: how do you want payouts
   to appear? [clearing account per method, fees as expense, payout report per deposit]
8. Write-offs and bad debt: which account, and is a second approval needed? [one expense account; second approval
   off by default]
9. Sales tax (in scope, owner's decision): which items are taxable where the associations operate; origin or
   destination sourcing; own rate tables or a tax service; how exemption certificates are kept; filing frequency for
   the tax report. [non-taxable dues and donations; association location by default; staff rate tables with an
   optional tax service adapter]
10. Fiscal year and period close: should the AMS lock periods the bookkeeper has closed? [postings are locked once
    sent; a closed-period date is a setting; the fiscal year is the operating year setting,
    `OPEN_AMS_OPERATING_YEAR_START` read through `open_ams.years` (D-0177), not a setting of its own]
11. Reports the bookkeeper needs each month. [receivables aging, deposits, remittances per body, revenue by product,
    unapplied credits]

## Open questions

| Question | Session | Proposed default |
|---|---|---|
| All accountant questions above | accountant review | as proposed |
| Module order of events and billing | 6 | billing below events |
| Event pricing, registration refunds | 6 | event products and prices in billing |
| Notification sending for invoices and reminders | 6 | one notification system |
| Member page money panel, staff queue (failed payments, unmapped products), financial reports | 7 | as listed in 7.1, 7.2, 7.4 |
| Broker or office paying for agents; NAR, state and local dues products; NAR proration; eCommerce connection | 8 | layer products and settings on core billing |
| Roles for money actions; PCI self-assessment level | 9 | permissions per action; hosted fields only |
| Taxable store and event items, ship-to address for goods | 6, 7 | categories and sourcing as in 5.12 |
