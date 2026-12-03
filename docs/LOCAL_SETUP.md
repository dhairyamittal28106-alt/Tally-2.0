# Running Audit

## On this computer

The project is installed in `D:\Project`. A separate PostgreSQL cluster lives in `D:\Project\data\postgres`, listening only on `127.0.0.1:55432`. It does not use or modify other PostgreSQL databases on this machine.

From PowerShell:

```powershell
cd D:\Project
.\start.ps1
```

Open [Audit locally](http://127.0.0.1:8000). If the preview is already running, use that URL instead of starting a second server on the same port.

The local demonstration workspace has these deliberately public development credentials:

| Field | Value |
| --- | --- |
| Email | `demo@audit.local` |
| Password | `AuditDemo2026!` |
| Company | Audit Demo Studio |

This account contains fictional sample entries and browser verification transactions. Do not use it for real business data. Use **Create a workspace** on the sign-in page to create your own company and credentials. Demo login is not automatically created in fresh installations.

## Fresh Windows setup

Requirements: Python 3.13, Node.js 24, npm, and a running PostgreSQL instance. PostgreSQL 18 is used for local verification.

```powershell
git clone https://github.com/dhairyamittal28106-alt/Tally-2.0.git Audit
cd Audit
.\setup.ps1
```

Edit the generated `.env` and set `DATABASE_URL` to a database you own. Create the database first; migrations create the tables. Then run `start.ps1`.

`setup.ps1` installs dependencies and builds the interface. It does not install PostgreSQL or overwrite an existing `.env`. `start.ps1` can restart the existing project-local cluster on this computer; on a fresh machine, configure your own PostgreSQL connection.

## Development mode

In one terminal:

```powershell
.\start.ps1 -Dev
```

In a second terminal:

```powershell
cd frontend
npm.cmd run dev
```

The frontend is served on port 5173 and proxies `/api` to port 8000. Backend changes reload automatically. The normal production-build preview uses port 8000 for both UI and API.

## Connect the cloud assistant

Configure these values in the backend `.env` file:

```dotenv
OPENROUTER_API_KEY=your-provider-key
AI_MODEL=openrouter/auto
AI_TOKEN_LIMIT=1000000
```

Restart the backend after changing them. Use a model identifier available to your provider account. No API key is committed, and no cloud model is selected or billed automatically.

`openrouter/auto` lets OpenRouter select an available model that supports the assistant's tool calls. Pin a specific OpenRouter model only after checking that it supports the Anthropic Messages API and tool use.

The assistant sends cloud requests to OpenRouter's Messages endpoint. Cloud tools can search accounts and vouchers, read financial reports and same-length period comparisons, cash and bank movements, invoice-based cash forecasts, mapped cash-flow statements, outstanding invoices, receivable/payable aging, inventory and reorder suggestions, and bank reconciliation suggestions. It can prepare voucher, voucher-reversal, product-update, tracked customer-return, tracked supplier-return, invoice, purchase-order, multi-invoice settlement, stock-movement, reconciliation-match, or statement-entry drafts. Reversals, purchase orders, product updates, and returns are revalidated when confirmed; invoice postings, stock movements, and invoice adjustment notes use dedicated correction workflows. Posting or matching requires a separate UI confirmation. The five-step cap and token allowance bound usage, but the allowance is not an exact billing cap: an in-flight request or concurrent requests can finish beyond it.

Without an API key and model, the app explicitly displays **Local commands · no AI key**. Supported deterministic commands include:

- `Show my profit and loss`
- `Who owes us money?`
- `Show account balances`
- `Show receivables aging` or `Show supplier payables aging`
- `Show cash book` or `Show cash forecast`
- `Compare this month` or `Why did profit fall this month?`
- `Show inventory` or `How much stock do we have?`
- `Show reorder suggestions` or `What should I restock?`
- `Set target stock for SKU-123 to 25`
- `Set variant for SKU-123 to Blue / Large`
- `Record 12000 Rent from HDFC Bank today`
- `Reverse voucher V-123 on 2026-11-18`

Local mode is not a language model and does not support arbitrary conversation or document understanding.

## Voice and documents

The first release uses browser speech recognition, not a bundled Whisper model. Users must enable voice in the assistant and grant microphone access. Availability depends on the browser and its speech service. Audio may be processed by that service; the transcript can be edited before sending. Microphone recognition has not been verified on this computer.

Text-based PDF text extraction runs locally. If a PDF has no readable text, a configured cloud model receives the PDF for scanned-page transcription; OCR input and output tokens are recorded against the company allowance. The user reviews and edits the transcription before sending it to the assistant. Files are limited to 5 MB and 20 pages, and only the first 4,500 extracted characters are returned. PDFs are processed in memory and are not saved as an attachment archive. OCR accuracy on real invoices has not been benchmarked.

## Verification commands

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest tests -q
cd ..\frontend
npm.cmd run build
```

Backend tests use temporary, uniquely named PostgreSQL schemas and remove only their own schemas. The database role must have permission to create schemas. Tests do not delete the normal application tables or data.

## Docker alternative

Set a strong, URL-safe `POSTGRES_PASSWORD` in `.env`, then run:

```text
docker compose up --build
```

The app binds to localhost port 8000. PostgreSQL is private to the Compose network and persists in a named volume. The release workflow builds and starts this stack in GitHub Actions and checks the published application.

## Boundaries of this release

- Inventory tracks products, SKU-level size/color variants, warehouses, opening stock, adjustments, transfers, purchase receipts, and sale issues using moving weighted-average cost per warehouse. Each variant has independent stock and its own SKU. Product names, variant labels, SKUs, selling prices, reorder levels, and target stock can be edited; a unit is locked after stock history exists. The reorder list suggests the quantity needed to reach each low-stock product's target and estimates its cost using the current weighted-average cost; a zero-stock item has no cost estimate. Tracked sale lines post cost of goods sold automatically. Non-stock service lines continue to post to Sales/Purchases. A movement cannot be backdated before that warehouse's latest movement; historical recosting is not implemented.
- Bank reconciliation imports UTF-8 CSV statements using the provided template, suggests exact-amount ledger entries within five days, and lets a user confirm or undo matches. A user can record an unmatched line against a selected account; customer receipts and supplier payments require an eligible invoice allocation. The new voucher and statement match commit together. It does not connect to banks directly.
- Sales credit and supplier debit adjustment notes reduce an open invoice and post an accounting voucher. A tracked sales return creates a credit note, restores the returned quantity to its original warehouse at recorded cost, and reverses the corresponding cost of goods sold. A tracked supplier return creates a debit note and removes available stock at current weighted-average cost; any difference from the supplier invoice value is recorded through Purchase Returns. Both are transactional, limited by the invoice's unpaid balance, and cannot be backdated before later stock movements. These workflows use configured tax amounts for internal books only; they do not issue statutory GST documents or file returns.
- Invoice tax uses a single configurable rate per line. Reports now include an input/output tax summary grouped by configured rate for management review. This is not a GST-compliant invoice, GST return, or e-invoicing implementation.
- Vouchers and invoice settlements support traceable reversal. Reversing a single or batch settlement restores each invoice's paid balance and retains both the original and reversal entries. Invoice postings themselves must be corrected with a credit/debit adjustment note.
- Supplier purchase orders are commitments only: creating or approving one does not post a liability or stock. An order can be converted into multiple partial bills by entering the quantities delivered on each bill. Each bill and tracked stock receipt post together, retrying a bill is safe, and the order remains open for its unbilled quantities. Users can cancel an open order or close the unbilled remainder after partial billing. Order editing and a separate goods-received note are not implemented.
- Trial balance shows period debit/credit movements and net movement. Balance sheet uses cumulative balances through the end date.
- Cash and bank book reports exact posted receipts, payments, counterpart accounts, and running balances.
- Cash-flow statement groups cash and bank voucher movements using user-managed counterpart account mappings, shows unmapped balances, and reconciles to cash and bank closing balances. It is a ledger-based management report and does not assert statutory cash-flow compliance.
- Accounts can be renamed and their contact or cash-flow mapping updated. Type and accounting category are locked after the account has posted ledger entries; reserved accounting-system accounts keep their workflow names and Inventory Control cannot be reclassified.
- Owners can update the company name and earliest allowed posting date (financial year start) in Settings. Future start dates are rejected; period locks remain a separate control.
- Date handling currently follows the backend's local date. Production deployments should configure the business timezone consistently.
- Each login belongs to one company; creating a separate company uses a separate owner account. In-session company switching is not implemented.
- Owners can change a team member between accountant and viewer, revoke access, and restore access. Revoking access invalidates all of that member's sessions; owner accounts cannot be demoted or revoked here. Signed-in users can change their password from Settings, which invalidates their other active sessions. Email-based password reset, MFA, invitation email, and account recovery are not implemented.
- Cloud provider calls and browser microphone transcription need live credentials/permissions for full verification. Provider protocol behavior is tested with simulated responses.
- This is a local development release, not a production accounting service. Production work includes backup/restore verification, deployment security, accounting review, performance testing, and jurisdiction-specific validation.

## Supplier delivery approval and recovery

In Purchases, select an open order and enter the quantities received. In Assistant, local mode accepts `Receive 1 on PO-12345678 line 1 due 2026-12-31`. Substitute the order number, line (starting at 1), quantity and due date. The bill date is today. Cloud mode can look up an exact order and propose multiple delivered lines. Review the supplier, quantities, rates and payable before confirming. If someone bills the order meanwhile, prepare a fresh draft.

To exercise recovery on a PostgreSQL installation, run the following from the project root with the app offline or online. The database role needs permission to create a temporary database. Supply a new archive filename in a private directory. Keep the archive protected like the original database, since it contains financial and authentication records.

```powershell
.\.venv\Scripts\python scripts/verify_backup.py work/audit-backup.dump --pg-bin "C:/Program Files/PostgreSQL/18/bin"
```

The command retains the backup, restores it into a newly generated database, checks the migration revision and journal balances, and removes the temporary database. The backup covers the configured database. Store deployment credentials and configuration separately.
