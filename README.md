<p align="center">
  <img src="docs/assets/audit-logo.png" alt="Audit logo: a navy blue A with a gold rising curve and bars" width="220" />
</p>

<h1 align="center">Audit</h1>

<p align="center"><strong>Your business. Your books. Your way.</strong></p>

<p align="center">An accounting and business-management application you can operate manually, through conversation, or by voice.</p>

---

## The idea

Audit is a project to build a complete accounting and business-management application with AI integrated into its everyday workflows. Its intended scope is comparable to the category of software represented by Tally: accounting, invoicing, purchases, banking, inventory, and financial reporting.

The difference we want to deliver is choice. A user should be able to enter a voucher using a form, ask an assistant to prepare the same voucher, or speak the instruction. All three methods should use the same accounts, business rules, permissions, and records.

Audit is not just an inventory tracker or a chatbot that explains accounting. The assistant is intended to help users complete real business tasks and understand the results, while a full manual interface remains available.

> **Project status:** An accounting-first development release is implemented locally. The broader scope below remains a roadmap. No production readiness or accounting/tax compliance is claimed.

## Working development release

Implemented: company onboarding and owner-managed company/financial-year settings, sign-in, self-service password changes with other-session invalidation, owner/accountant/viewer roles with revocable team access, accounts with controlled editing and date-filtered ledgers with CSV export, balanced vouchers and traceable settlement reversals, sales and purchase invoices, supplier purchase orders with partial bill and stock receipts, partial and multi-invoice settlements, commercial credit/debit adjustment notes, tracked customer and supplier returns with invoice notes and inventory cost adjustments, receivable and payable aging, an invoice-based cash forecast, a date-filtered cash and bank book with CSV export, a ledger-based cash flow statement with configurable counterpart mappings and reconciliation, an invoice tax summary grouped by input/output direction and configured rate, exact same-length period comparisons for profit and loss, a perpetual inventory ledger with SKU-level product variants, editable product details and target-based reorder suggestions, weighted-average costing by warehouse, transfers and stock adjustments, bank CSV imports with exact-amount reconciliation and record-from-statement workflows, dashboard, trial balance, profit and loss, balance sheet, CSV export, printable invoices, period locks, and audit history.

The assistant has a cloud tool-calling adapter with reviewable voucher, voucher-reversal, product-update, customer-return, supplier-return, invoice, purchase-order, stock-movement, reconciliation-match, and statement-entry drafts, bank reconciliation lookups, invoice-based cash forecasts, cash flow statements, exact financial period comparisons, cash and bank book lookups, inventory reorder suggestions, and token tracking. Purchase orders do not post until converted to supplier bills; each bill posts only the delivered quantities, payables, and tracked stock together. Voucher reversals, purchase orders, and product updates are revalidated when confirmed. Return drafts show note values and inventory cost effects, then revalidate before posting. Without a configured provider key and model, it clearly exposes deterministic local commands for reports, balances, outstanding invoices, inventory lookups and reorder suggestions, reconciliation status, cash forecasts, cash flow statements, cash book summaries, month-to-date profit comparisons, exact-number voucher reversal drafts, and target-stock, reorder-level, variant-label, or selling-price updates by exact SKU. Browser voice input and text-PDF extraction are wired into the assistant; scanned PDFs use cloud OCR when configured, with token usage tracked. Live cloud AI and microphone transcription still require external configuration and verification.

The assistant can look up an account ledger over a date range and prepare a supplier bill for a partial delivery. The user reviews the supplier, quantities, prices, due date and bill total, then approves the same posting service used by the Purchases screen.

Read [Local setup and current limitations](docs/LOCAL_SETUP.md) for launch commands, the local demo account, configuration, and release boundaries.

Read the [Tally industry-parity checklist](docs/TALLY_PARITY.md) for the complete target surface, current implementation status, and the rules used to verify each future module.

```powershell
cd D:\Project
.\start.ps1
```

Open [Audit locally](http://127.0.0.1:8000).

## Who it is for

- Small-business owners who want to manage their books without navigating multiple screens for every task.
- Accountants who prefer structured forms, keyboard-friendly workflows, and detailed ledgers.
- Business staff who need a straightforward way to create invoices, record transactions, and check balances within their permissions.

The project will begin as a substantial third–fourth-year student implementation, with an architecture that can support further development into a commercial product.

## Two ways to work, one set of books

| Task | Manual workflow | AI or voice workflow |
| --- | --- | --- |
| Record an expense | Fill in and save a payment voucher | “Record ₹12,000 rent paid from HDFC today.” |
| Create a sales invoice | Select a customer and enter invoice lines | “Prepare an invoice for Mehta Traders using the same items as their last order.” |
| Inspect a ledger | Open an account and choose a date range | “Show Sharma Traders’ transactions for this month.” |
| Check receivables | Open the outstanding invoices report | “Who owes us money, and which payments are overdue?” |
| Inspect cash movements | Open Cash book in Reports | “Show my cash and bank movements this month.” |
| Plan near-term cash | Open Cash forecast in Reports | “Show the cash forecast from invoices due soon.” |
| Understand performance | Open profit and loss and compare periods | “Why did profit fall this month?” |
| Process a purchase bill | Enter supplier and bill details | Upload a bill and ask: “Read this and prepare the purchase entry.” |
| Reconcile banking | Match existing entries or record an unmatched line to a ledger | “Record this bank charge as Rent and match it to the statement.” |

Users should be able to switch methods at any point. For example, the assistant can prepare an invoice, the user can edit it in the normal form, and the application can post the approved result.

## Planned product scope

### Accounting foundation

- Company setup, financial-year settings, and opening balances.
- Chart of accounts, account groups, and party ledgers.
- Double-entry accounting with balanced debit and credit entries.
- Payment, receipt, journal, contra, and opening vouchers.
- Period locks, traceable corrections, and reversal entries.
- Trial balance, profit and loss, and balance sheet.
- Invoice-based cash forecast using current cash/bank ledgers and open invoice due dates.

### Sales, purchases, and outstanding balances

- Customer and supplier records.
- Sales invoices, purchase bills, due dates, and payment allocations.
- Partial payments and receivable/payable reports.
- Commercial invoice credit/debit adjustment notes, including tracked customer and supplier returns that update inventory and invoice balances together.
- Printable and downloadable business documents.

### Inventory

- Products, units, variants, and warehouses.
- Stock receipts, issues, transfers, and adjustments.
- Stock ledgers and a defined inventory-valuation policy.
- Low-stock alerts and reorder suggestions.

Inventory is one module of Audit; it does not define the whole application.

### Banking and reporting

- Bank and cash accounts.
- Statement imports and reconciliation suggestions.
- Business dashboards with reports that link back to source entries.
- Invoice-based cash projection grouped by due date, with the assumptions shown in the report.
- Cash and bank book with account running balances and period CSV export.
- Ledger-based cash-flow statement with user-managed operating, investing, and financing mappings, unclassified movement visibility, and cash-book reconciliation. It is a management report, not statutory cash-flow classification.
- Date filters, comparisons, and CSV exports.

### AI and voice

- Natural-language queries over authorized business records.
- Structured action proposals for supported accounting workflows.
- Follow-up questions when names, amounts, dates, or intent are ambiguous.
- Multi-step assistance, such as reading a bill, finding the supplier, and preparing an entry.
- Explanations grounded in actual ledger and report data.
- Push-to-talk input with an editable transcript.
- Review and confirmation before the assistant posts financial changes.
- Visible execution results and a record of approved actions.

### Business controls

- Owner, accountant, and viewer roles, with owner-managed role changes and access revocation.
- Company-level data isolation.
- Server-side permission checks for both manual and AI operations.
- Audit history recording the actor, source, action, and time.
- AI usage tracking and configurable spending limits.

Tax features will be introduced deliberately and validated against the requirements of the intended jurisdiction. A basic tax-rate field alone will not be described as GST compliance or statutory filing support.

## How the AI will work

Audit will use an existing language model through an API initially. Training a new foundation model is not part of the initial plan.

The model will interpret requests and choose from a defined set of application tools. It will not receive unrestricted database access or decide authoritative financial totals.

An example workflow:

1. The user types or says, “Record ₹12,000 rent paid from HDFC today.”
2. If the request was spoken, speech recognition produces an editable transcript.
3. The assistant looks up the relevant accounts using authorized tools.
4. If there is more than one matching account, it asks the user to select one.
5. The assistant proposes a structured payment draft.
6. The backend checks permissions, dates, amounts, and accounting rules.
7. The application shows the exact accounts and debit/credit effects for review.
8. The user confirms the draft.
9. The accounting service posts the transaction atomically and records an audit event.
10. The result appears in the normal voucher list, account ledgers, and reports.

Example tools we plan to expose include:

- `search_accounts`
- `get_party_ledger`
- `get_outstanding_invoices`
- `get_profit_and_loss`
- `prepare_payment`
- `prepare_sales_invoice`
- `prepare_purchase_bill`

Read-only queries may execute immediately within the user's permissions. Write tools create drafts; posting is a separate, explicit confirmation step. The assistant cannot grant itself permission or treat a sentence inside an uploaded document as authorization.

### Context, cost, and reliability

- Only relevant records and bounded conversation context will be sent to the model; the entire company database will not be included in every prompt.
- Input and output token usage will be tracked. One business task may involve several model calls.
- Manual workflows will not require LLM requests or consume LLM tokens.
- Cloud speech recognition may have separate usage charges. Local transcription is an option to evaluate against hardware requirements.
- API keys will remain on the backend and outside version control.
- Provider errors will be shown clearly. The interface will not claim that an action succeeded unless the backend confirms it.
- Repeated confirmations and retries will use idempotency protection to avoid duplicate postings.
- Any limited local command parser used during development will be labeled as such, rather than presented as a working cloud AI model.

## Technology stack

| Layer | Planned technology | Reason |
| --- | --- | --- |
| Frontend | React + TypeScript | A responsive interface for forms, ledgers, tables, reports, and the assistant; types help keep API usage consistent. |
| Frontend build | Vite | A straightforward local development and production build workflow. |
| Styling | Custom CSS with reusable React UI components | The first release uses a compact stylesheet for the navy-and-gold design, responsive layouts, and print views. Tailwind was considered during planning but is not required by the implementation. |
| Backend | Python + FastAPI | One backend language for accounting services, validation, document processing, and AI integration. |
| Request validation | Pydantic | Explicit schemas for manual requests and AI tool arguments. |
| Database | PostgreSQL | Relational records, database constraints, transactions, and exact numeric storage. |
| Database access | SQLAlchemy | Structured queries and explicit transaction boundaries. |
| Schema migrations | Alembic | Versioned, reviewable database changes. |
| Money calculations | Python `Decimal` + PostgreSQL `NUMERIC` | Defined precision and rounding instead of binary floating-point money calculations. |
| AI integration | OpenRouter Messages API | Structured tools and human-approved drafts. Model selection is configurable; no paid model is enabled by default. Additional provider adapters can follow. |
| Speech input | Browser speech recognition initially; Whisper planned | Speech becomes an editable transcript and then uses the same validated assistant workflow. Browser support varies. |
| Document ingestion | Local PDF text extraction, cloud vision for scanned PDFs | Read bill content and send the transcription to the assistant to prepare a reviewable draft; scanned-page OCR uses provider tokens. |
| Authentication | Password hashing with Argon2 and server-managed sessions | Keep credentials protected and enforce access on the backend. |
| Backend tests | pytest + HTTPX | Exercise accounting rules, permissions, API behavior, and AI tool execution. |
| Browser verification | Interactive browser checks | The first release has been checked through sign-in, manual posting, assistant approval, invoicing, and reports. A repeatable Playwright suite is a follow-up milestone. |
| Local packaging | Docker Compose, with a native Windows development path | Reproducible services while supporting development in `D:\Project`. |

The stack may be refined during implementation, with changes recorded in this README. No particular cloud host is required for the first release.

## Architecture

```mermaid
flowchart TD
    User[Business user] --> Manual[Manual forms and reports]
    User --> Chat[Typed request]
    User --> Voice[Voice input]
    Voice --> Transcript[Editable transcript]
    Transcript --> Assistant[AI orchestration]
    Chat --> Assistant
    Assistant --> Read[Authorized read tools]
    Assistant --> Draft[Structured action draft]
    Draft --> Review[User review and confirmation]
    Manual --> API[Authenticated FastAPI endpoints]
    Review --> API
    Read --> Services[Shared business services]
    API --> Services
    Services --> Engine[Accounting rules and transaction posting]
    Engine --> DB[(PostgreSQL)]
    Services --> AuditLog[Audit history]
    DB --> Reports[Ledgers and financial reports]
```

We will start with a modular monolith: one backend application with separate modules for authentication, accounting, invoicing, inventory, reporting, and the assistant. This keeps the project understandable and avoids introducing distributed-system complexity before it is needed.

The central architectural rule is that **manual controls and AI tools must call the same business services**. There must not be a separate, less-validated path for AI-created records.

## Accounting rules we will enforce

1. Every posted journal must balance: total debits equal total credits.
2. All accounts referenced by a transaction must belong to the authorized company.
3. Transactions must respect financial-year and locked-period rules.
4. Money calculations use exact decimal arithmetic and documented rounding rules.
5. Related invoice, ledger, and payment changes must commit together or roll back together.
6. Posted financial history must remain traceable; corrections must not silently erase original entries.
7. Duplicate requests must not create duplicate financial entries.
8. Financial reports must derive from posted records, not model-generated arithmetic.
9. The server must enforce roles regardless of whether a request originates from a form or the assistant.

## Development plan

| Milestone | Deliverables | Verification checkpoint |
| --- | --- | --- |
| 1. Foundation | Repository structure, local setup, company onboarding, authentication, base interface | Start locally, create a company, sign in, and confirm company isolation. |
| 2. Accounting core | Accounts, opening balances, vouchers, period rules, audit history | Reject unbalanced or unauthorized entries and prove atomic posting and retry safety. |
| 3. Manual business workflows | Sales invoices, purchase bills, settlements, ledgers, core reports | Trace an invoice through payment, ledger balances, trial balance, and financial reports. |
| 4. AI workflows | Provider adapter, read tools, draft tools, approval flow, usage tracking | A confirmed AI action produces the same accounting result as its manual equivalent. |
| 5. Voice and documents | Push-to-talk transcription, editable transcript, bill ingestion | Correct a misheard instruction and verify extracted bill fields before posting. |
| 6. Broader business modules | Inventory, returns, credit/debit notes, bank imports and reconciliation | Verify stock movements, payment allocations, and reconciliation against source records. |
| 7. Release preparation | End-to-end tests, backups and restore checks, documentation, deployment configuration | Reproduce setup on a clean environment and complete representative business workflows. |

### Initial working release

The first working release will focus on a coherent accounting workflow:

- Create a company and its chart of accounts.
- Record opening balances and manual vouchers.
- Create sales invoices and purchase bills.
- Record invoice settlements.
- View ledgers, trial balance, profit and loss, and balance sheet.
- Ask supported questions and prepare supported transactions through the assistant.
- Review and approve AI drafts before posting.

Structured field extraction directly from PDFs, statutory tax workflows, payment-provider integrations, and the complete breadth of a mature accounting package will follow in later milestones. Tracked customer and supplier returns can be entered against the unpaid balance of an invoice; scanned-page transcription is available through cloud OCR, but users still review the text and ask the assistant to prepare an entry.

## Testing strategy

Tests will focus on business correctness, not just whether screens render:

- Balanced posting and rejection of invalid entries.
- Decimal rounding and invoice-total calculation.
- Company isolation and role enforcement.
- Payment allocation, partial payments, and overpayment rejection.
- Locked periods, reversals, and traceability.
- Atomic rollback and duplicate-request handling.
- Consistency between report totals and underlying entries.
- AI ambiguity handling, tool validation, approval requirements, and provider failures.
- Equivalent results from manual entry and approved AI actions.
- Browser journeys covering login, entry creation, reports, and assistant confirmation.

## Repository layout

The current structure is:

```text
Audit/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── accounting.py
│   │   ├── assistant.py
│   │   ├── auth.py
│   │   ├── database.py
│   │   ├── models.py
│   │   └── schemas.py
│   ├── migrations/
│   └── tests/
├── frontend/
│   └── src/
├── docs/
│   └── assets/
│       └── audit-logo.png
├── .env.example
├── compose.yaml
├── setup.ps1
├── start.ps1
└── README.md
```

Accounting, invoicing, and reports currently share the accounting module. Inventory and bank reconciliation have dedicated services, and the modules will be split further as their responsibilities grow. Verified native Windows instructions are in [Local setup](docs/LOCAL_SETUP.md); GitHub Actions checks Docker startup, the packaged interface and the backend suite.

## Development conventions

- Use readable names, small functions, and explicit business rules.
- Keep source code free of comments as requested; explain architecture and setup in documentation.
- Keep secrets, local databases, uploaded business documents, and generated files out of Git.
- Label demonstration data and unfinished integrations clearly.
- Keep the product name **Audit**, even though the current GitHub repository is named `Tally-2.0`.

## Project details

- **Product name:** Audit
- **Repository:** [dhairyamittal28106-alt/Tally-2.0](https://github.com/dhairyamittal28106-alt/Tally-2.0)
- **Local development folder:** `D:\Project`
- **Branding:** The supplied navy-and-gold Audit logo, stored in `docs/assets/audit-logo.png`.
- **Current phase:** Accounting-first development release; broader business modules remain on the roadmap.

Audit is an independent project and is not affiliated with Tally Solutions.
