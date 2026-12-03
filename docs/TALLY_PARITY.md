# Audit industry-parity checklist

Audit is an independent accounting application. This checklist defines the product surface required for a serious Tally-style business platform. It is intentionally broader than the current accounting-first release so future work can be tracked without presenting partial features as complete.

TallyPrime's official capability areas include accounting, inventory, payroll, banking, taxation and compliance, analysis, security, data management, and cloud access. The checklist below also includes the operational modules commonly required for parity: manufacturing, point of sale, cost centres, job costing, budgets, multi-currency, and group-company reporting.

## Accounting and company management

- [x] Companies, financial-year start, chart of accounts, double-entry journals
- [x] Payment, receipt, journal, contra, opening, invoice, adjustment and reversal workflows
- [x] Bill-wise receivables/payables, partial and batch settlements
- [x] Period locks, role permissions, audit trail, idempotent posting
- [x] Trial balance, profit and loss, balance sheet, ledgers and cash book
- [x] Cost centres and cost categories on vouchers
- [x] Cost-centre allocations on voucher lines and cost-centre reports
- [x] Budgets and variance reports
- [ ] Spending controls and approval thresholds
- [ ] Interest calculation on overdue receivables/payables
- [ ] Multi-currency accounts, exchange rates and realised/unrealised gains
- [ ] Group companies, branch books and consolidated reports

## Sales, purchases and operations

- [x] Sales invoices, purchase bills, credit/debit adjustments and printable invoices
- [x] Sales and purchase orders with partial supplier billing
- [x] Receivable/payable aging and invoice-based cash forecast
- [ ] Quotations, delivery notes, receipt notes and order fulfilment status
- [ ] Price lists, discount rules, schemes and customer-specific pricing
- [ ] Salesperson/territory tracking and commission reports
- [ ] Point-of-sale mode, barcode scanning, receipt printing and cash drawer closing
- [ ] Service contracts, recurring invoices and subscription billing

## Inventory and manufacturing

- [x] Products, SKU variants, warehouses, transfers, adjustments and weighted-average cost
- [x] Reorder suggestions, stock ledger, inventory valuation and tracked returns
- [ ] Batches, serial numbers, expiry dates and quarantine stock
- [ ] Multiple units, alternate units and unit conversions
- [ ] Godown/bin hierarchy and stock ageing
- [ ] Bill of materials and production vouchers
- [ ] Material consumption, by-products, scrap and manufacturing cost
- [ ] Job work sent/received and subcontractor stock
- [ ] Landed cost allocation and purchase cost components

## Banking and payments

- [x] Bank CSV import, reconciliation suggestions and statement-entry workflow
- [ ] Bank API/OAuth connectors with consent, token rotation and provider adapters
- [ ] Payment requests, approval queues and payout status tracking
- [ ] Cheque printing, post-dated instruments and cheque reconciliation
- [ ] Payment gateway settlement imports and fee reconciliation
- [ ] Multi-bank dashboards and bank-wise cash forecasts

## Tax and statutory compliance

- [x] Configurable line tax rates and management tax summary
- [ ] GST registration profile, place of supply and tax-component rules
- [ ] CGST/SGST/IGST/UTGST calculation and reverse charge
- [ ] GST returns, purchase reconciliation/ITC matching and exception workflows
- [ ] E-invoice and e-way bill provider adapters
- [ ] TDS/TCS ledgers, certificates and return preparation
- [ ] VAT/excise profiles for jurisdictions that require them
- [ ] Statutory audit exports and immutable edit-log controls

These items require jurisdiction-specific validation and external government/provider credentials. Audit must not label management tax summaries as statutory filings.

## Payroll and people

- [ ] Employee master, departments, designations and salary structures
- [ ] Attendance, leave, overtime and payroll calendar
- [ ] Payroll voucher posting, payslips and payroll registers
- [ ] India PF, ESI, professional tax, income-tax/TDS and Form 16 workflows
- [ ] Payroll approvals, locked runs and correction trail

## Reporting and data management

- [x] Financial reports, comparisons, aging, cash flow, cash forecast and CSV exports
- [x] Invoice, purchase-bill and audit-trail CSV exports
- [ ] Saved report views, drill-down navigation and scheduled reports
- [ ] Excel/CSV import mapping with preview, validation and rollback
- [ ] JSON/XML import/export and migration tooling
- [ ] Automated backups, restore testing, retention policies and off-site storage
- [ ] Data archival, company copy and year-end close/opening-balance carry-forward

## Security, collaboration and platform

- [x] Owner/accountant/viewer roles, revocation, password changes and audit trail
- [ ] Multi-company memberships and safe company switching
- [ ] Email invitations, verified email and password recovery
- [ ] MFA enrollment, challenge, recovery codes and session management
- [ ] Fine-grained permissions by report, ledger, warehouse and action
- [ ] Approval workflows for vouchers, payments, payroll and tax submissions
- [ ] Production deployment, monitoring, rate-limit storage, secret management and incident recovery
- [ ] Offline-first sync and conflict resolution
- [ ] Provider integrations for email, banking, GST, payments and document storage

## AI differentiation

- [x] Read-only financial, inventory, reconciliation and cash-flow tools
- [x] Human-approved drafts for vouchers, invoices, returns, purchase orders and settlements
- [x] Editable voice transcripts and PDF extraction/OCR review
- [ ] Explainable citations to source vouchers and report rows
- [ ] Batch workflows with per-step approval and rollback
- [ ] Policy-aware assistant permissions and organisation-specific terminology
- [ ] AI evaluation set for accounting accuracy, refusal behaviour and stale-context prevention

## Delivery rule

An item is complete only when the manual workflow, API permissions, accounting service, audit event, error handling, tests and user-facing documentation agree. External compliance or banking integrations are not marked complete until they pass provider sandbox verification.
