# Audit development verification

Verified locally on Windows with PostgreSQL 18, Python 3.13, and Node.js 24. Latest check: 19 November 2026, Asia/Calcutta.

## Results

| Boundary | Result | Evidence |
| --- | --- | --- |
| Frontend compile | Passed | TypeScript compilation and Vite production build completed. |
| Voucher reversal assistant | Draft workflow passed | Signed into the local demo, prepared a reversal draft by exact voucher number, verified it was pending, then cancelled it; no accounting entry was posted. |
| API and database | Passed | `/api/health` returned HTTP 200 with application `Audit`. |
| Accounting/API tests | Passed | 20 tests covering posting, rejection, retries, period locks, invoices, settlement, reversals, isolation, roles, reports, PDF rejection, export, and assistant approval. |
| Cloud protocol tests | Passed | 3 tests with simulated provider responses: tool round-trip and approval, provider failure, and token allowance rejection. |
| Fresh migrations | Passed | Upgrade from an empty temporary PostgreSQL schema to revision `0014`, including integrity constraints. |
| Current migration | Passed | Local development database is at revision `0014`; revision `0013` adds supplier purchase orders and `0014` adds partial bill tracking. |
| Browser sign-in | Passed | Signed into the local fictional demo company. |
| Manual voucher | Passed | Posted a ₹250 rent payment; expenses increased and bank balance decreased by ₹250. |
| Assistant draft | Passed | Prepared a ₹125 rent payment in explicitly labeled local command mode, then approved it in the UI. |
| Invoice and settlement | Passed | Created an invoice for ₹200 plus ₹36 tax, posted a ₹236 receipt, and observed `Paid` with ₹0 outstanding. |
| Tracked sales return | Passed through service flows | Created a demo invoice for two units, returned each unit separately through the manual API and assistant tool approval path, verified a ₹236 credit, two units restored at ₹80 recorded cost, zero invoice balance, and a ₹0 balance-sheet difference. |
| Tracked supplier return | Passed through manual API | Created purchase bill `BILL-77AF2924`, returned one unit in debit note `DN-9D2B13C9` for ₹70.80 including tax, removed ₹43.33 at moving weighted-average cost, showed zero remaining returnable quantity and a ₹0.00 balance-sheet difference. |
| Cash-flow statement | Passed through API, mapping, export, and local assistant command | The report reconciled to combined cash and bank movement with a ₹0.00 difference; mapping Rent as operating moved ₹12,375 of month-to-date payments into operating cash flow, seven other counterpart accounts remained visibly unclassified, CSV export returned HTTP 200, and the local assistant reported the sections and unmapped amount. |
| Account editing | Passed through API | Renamed a new ledger account and saved its operating cash-flow mapping; attempted type/category changes on the active Rent account and a rename of the reserved Sales account were rejected with HTTP 422. |
| Company and financial-year settings | Passed through API | Saved the current company settings and confirmed that a future financial-year start is rejected with HTTP 422. |
| Team access management | Passed through API | Created a fictional accountant, changed the role to viewer and confirmed account creation was denied with HTTP 403; revocation invalidated the existing session and login with HTTP 401. Restored access and verified sign-in, confirmed owner access cannot be changed (HTTP 422), then left the demo member revoked. |
| Inventory product editing | Passed through API | Edited the name, selling price, and reorder level after recording three units at ₹12.50 each; quantity and ₹37.50 stock value remained unchanged, while changing the product unit after movement history was rejected with HTTP 422. |
| Inventory reorder suggestions | Passed through API and local assistant | With 3 units at ₹12.50 weighted-average cost, reorder level 5, and target stock 10, the API returned a suggested order of 7 units; the local command estimated a purchase cost of ₹87.50. A target below the reorder level was rejected with HTTP 422. CSV export was not browser-checked. |
| Assistant product updates | Passed through local command and API | An exact-SKU target-stock request prepared a pending draft and left the product unchanged. Approval changed the target from 4 to 6 while quantity and stock value stayed the same. A second draft was rejected with HTTP 409 after the product changed manually, proving stale drafts cannot overwrite newer edits. |
| Inventory variants | Passed through API and local assistant | Created two SKUs for the same product name with separate Blue/Medium and Red/Large labels and independent quantities. A sale invoice used the selected variant description and reduced only that SKU's stock. An approved assistant variant-label change preserved quantity and stock value. |
| Supplier purchase orders | Passed through local API | Created a three-unit order without changing stock, billed and received one unit at a time, and observed `partially_billed` with remaining quantity after the first delivery and `billed` with three bill links at completion. Retrying the same bill returned the same invoice without increasing stock twice. |
| Reporting | Passed | Profit and loss rendered source totals; balance sheet showed equal assets and liabilities/equity/profit. |
| Persistence | Passed | Demo entries and paid invoice remained after service restart and PostgreSQL recovery. |
| Browser errors | Passed for checked flows | No console errors during the completed posting and report workflows. |
| Layout | Checked | Desktop dashboard and narrow-screen layout inspected; small-screen monetary text sizing corrected. |

Total backend coverage in this verification: **24 passing tests**. A third-party Starlette warning recommends migrating its test transport from HTTPX to HTTPX2 in a future dependency update; it did not fail the tests.

## Verification boundaries

- Cloud tests use simulated responses. No live model call was made because no provider key/model is configured.
- The voucher-reversal draft and cancellation were checked through the local API. Confirmation posting and a live provider conversation have not been exercised.
- Sales-return calculations, manual API posting, and assistant tool preparation/confirmation were exercised against the local database. A live provider conversation and interactive browser submission of the return form have not been checked.
- Supplier-return calculations and manual API posting were exercised against the local database. The supplier-return assistant draft and interactive browser submission have not been checked.
- Cash-flow categories are user-managed and the report reconciles to the combined cash/bank ledger. Account classification choices and totals have been checked through the local API and assistant command, but no statutory reporting or jurisdiction-specific cash-flow rules have been validated.
- Microphone permissions and speech transcription were not exercised.
- PDF validation and the cloud OCR path are implemented; real-world invoice transcription accuracy has not been benchmarked. Scanned-page OCR requires provider configuration and consumes tracked tokens.
- Docker deployment was checked in GitHub Actions on 3 December 2026. See the release check below.
- No load test, concurrent-user benchmark, formal security review, or statutory accounting/tax validation has been completed.
- The browser delivery check uses Playwright to onboard a fictional workspace, prepare a delivery via chat, approve it in the UI and verify the linked purchase order. Other browser journeys were checked interactively.

The development database contains fictional demo records, tracked sales-return and supplier-return examples, an operating cash-flow mapping for Rent, account and product editing verification, reorder and assistant product-update verification products, a two-variant inventory example with a sale, and a revoked team-member verification account. Automated tests run in isolated temporary schemas and clean up only those schemas.

On 3 December 2026, 25 backend tests passed against PostgreSQL, including a fresh upgrade to migration 0014 and a supplier delivery split between assistant approval and manual billing. Duplicate approval left stock unchanged and a stale draft was rejected. The frontend built successfully. A backup of the local development database restored with 23 invoices and balanced journals. The new delivery command was exercised through the chat API. An Edge browser session also signed in, prepared a delivery by typed command, confirmed it on screen and checked the partially billed order. The GitHub clean-install job built and started the Docker stack, served the frontend and passed the backend suite. Live provider and physical microphone checks are still outstanding.

The browser check also injects a speech recognition result for two units, edits the transcript to one unit, checks that the draft created zero bills, then approves the corrected amount. This covers the app from transcript arrival through posting. It does not measure microphone or speech service accuracy.
