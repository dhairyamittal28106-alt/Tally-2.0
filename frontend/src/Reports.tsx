import { useEffect, useState } from "react";
import { Download, CheckCircle2 } from "lucide-react";
import { api, currency, displayDate, today, type Account, type AgingReport, type BudgetVariance, type CashBook, type CashFlowStatement, type CashForecast, type CostCentreReport, type PeriodComparison, type Report, type TaxSummary } from "./api";
import { ErrorBox, Loading } from "./ui";

export default function Reports({
  revision,
  yearStart,
}: {
  revision: number;
  yearStart: string;
}) {
  const [start, setStart] = useState(yearStart);
  const [end, setEnd] = useState(today());
  const [tab, setTab] = useState("Profit & loss");
  const [data, setData] = useState<Report | null>(null);
  const [aging, setAging] = useState<AgingReport | null>(null);
  const [forecast, setForecast] = useState<CashForecast | null>(null);
  const [cashBook, setCashBook] = useState<CashBook | null>(null);
  const [cashFlow, setCashFlow] = useState<CashFlowStatement | null>(null);
  const [cashFlowError, setCashFlowError] = useState("");
  const [cashFlowRevision, setCashFlowRevision] = useState(0);
  const [comparison, setComparison] = useState<PeriodComparison | null>(null);
  const [taxSummary, setTaxSummary] = useState<TaxSummary | null>(null);
  const [taxError, setTaxError] = useState("");
  const [costCentreReport, setCostCentreReport] = useState<CostCentreReport | null>(null);
  const [costCentreError, setCostCentreError] = useState("");
  const [budgets, setBudgets] = useState<BudgetVariance[] | null>(null);
  const [budgetError, setBudgetError] = useState("");
  const [compareEnabled, setCompareEnabled] = useState(false);
  const [agingKind, setAgingKind] = useState("sale");
  const [asOf, setAsOf] = useState(today());
  const [agingError, setAgingError] = useState("");
  const [forecastError, setForecastError] = useState("");
  const [cashBookError, setCashBookError] = useState("");
  const [comparisonError, setComparisonError] = useState("");
  const [error, setError] = useState("");
  const query = new URLSearchParams({
    ...(start ? { start } : {}),
    ...(end ? { end } : {}),
  }).toString();
  useEffect(() => {
    let active = true;
    setError("");
    setData(null);
    api<Report>(`/reports?${query}`)
      .then((value) => {
        if (active) setData(value);
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [query, revision]);
  useEffect(() => {
    if (tab !== "Aging") return;
    let active = true;
    setAging(null);
    setAgingError("");
    api<AgingReport>(`/reports/aging?kind=${agingKind}&as_of=${asOf}`)
      .then((value) => {
        if (active) setAging(value);
      })
      .catch((e) => {
        if (active) setAgingError(e.message);
      });
    return () => {
      active = false;
    };
  }, [agingKind, asOf, revision, tab]);
  useEffect(() => {
    if (tab !== "Cash forecast") return;
    let active = true;
    setForecast(null);
    setForecastError("");
    api<CashForecast>("/reports/cash-forecast")
      .then((value) => {
        if (active) setForecast(value);
      })
      .catch((e) => {
        if (active) setForecastError(e.message);
      });
    return () => {
      active = false;
    };
  }, [revision, tab]);
  useEffect(() => {
    if (tab !== "Profit & loss" || !compareEnabled) return;
    if (!start || !end) {
      setComparison(null);
      setComparisonError("");
      return;
    }
    let active = true;
    setComparison(null);
    setComparisonError("");
    const params = new URLSearchParams({ start, end });
    api<PeriodComparison>(`/reports/comparison?${params}`)
      .then((value) => {
        if (active) setComparison(value);
      })
      .catch((e) => {
        if (active) setComparisonError(e.message);
      });
    return () => {
      active = false;
    };
  }, [compareEnabled, end, revision, start, tab]);
  useEffect(() => {
    if (tab !== "Cash book") return;
    let active = true;
    setCashBook(null);
    setCashBookError("");
    api<CashBook>(`/reports/cash-book?${query}`)
      .then((value) => {
        if (active) setCashBook(value);
      })
      .catch((e) => {
        if (active) setCashBookError(e.message);
      });
    return () => {
      active = false;
    };
  }, [query, revision, tab]);
  useEffect(() => {
    if (tab !== "Budgets") return;
    let active = true;
    setBudgets(null);
    setBudgetError("");
    api<BudgetVariance[]>("/reports/budgets")
      .then((value) => { if (active) setBudgets(value); })
      .catch((e) => { if (active) setBudgetError(e.message); });
    return () => { active = false; };
  }, [revision, tab]);
  useEffect(() => {
    if (tab !== "Cost centres") return;
    let active = true;
    setCostCentreReport(null);
    setCostCentreError("");
    api<CostCentreReport>(`/reports/cost-centres?${query}`)
      .then((value) => { if (active) setCostCentreReport(value); })
      .catch((e) => { if (active) setCostCentreError(e.message); });
    return () => { active = false; };
  }, [query, revision, tab]);
  useEffect(() => {
    if (tab !== "Cash flow statement") return;
    let active = true;
    setCashFlow(null);
    setCashFlowError("");
    api<CashFlowStatement>(`/reports/cash-flow?${query}`)
      .then((value) => {
        if (active) setCashFlow(value);
      })
      .catch((e) => {
        if (active) setCashFlowError(e.message);
      });
    return () => {
      active = false;
    };
  }, [cashFlowRevision, query, revision, tab]);
  useEffect(() => {
    if (tab !== "Tax summary") return;
    let active = true;
    setTaxSummary(null);
    setTaxError("");
    api<TaxSummary>(`/reports/tax-summary?${query}`)
      .then((value) => { if (active) setTaxSummary(value); })
      .catch((e) => { if (active) setTaxError(e.message); });
    return () => { active = false; };
  }, [query, revision, tab]);
  async function updateCashFlowCategory(accountId: string, category: string) {
    setCashFlowError("");
    try {
      await api(`/accounts/${accountId}/cash-flow-category`, {
        method: "POST",
        body: JSON.stringify({ category: category || null }),
      });
      setCashFlowRevision((value) => value + 1);
    } catch (e) {
      setCashFlowError((e as Error).message);
    }
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">UNDERSTAND THE NUMBERS BEHIND THE WORK</div>
          <h1>Financial reports</h1>
          <p className="muted">
            A clear view, calculated directly from your posted books.
          </p>
        </div>
        {tab === "Cash book" ? (
          <a className="secondary" href={`/api/reports/cash-book/export?${query}`}>
            <Download size={16} /> Export cash book
          </a>
        ) : tab === "Cash flow statement" ? (
          <a className="secondary" href={`/api/reports/cash-flow/export?${query}`}>
            <Download size={16} /> Export cash flow
          </a>
        ) : tab === "Tax summary" ? (
          <a className="secondary" href={`/api/reports/tax-summary/export?${query}`}>
            <Download size={16} /> Export tax summary
          </a>
        ) : tab === "Budgets" ? (
          <a className="secondary" href="/api/reports/budgets/export">
            <Download size={16} /> Export budgets
          </a>
        ) : (
          <a className="secondary" href={`/api/reports/export?${query}`}>
            <Download size={16} /> Export trial balance
          </a>
        )}
      </div>
      <section className="panel">
        <div className="report-toolbar">
          <div className="tabs">
            {["Profit & loss", "Balance sheet", "Trial balance", "Aging", "Cash book", "Cash flow statement", "Cash forecast", "Tax summary", "Cost centres", "Budgets"].map((x) => (
              <button
                className={tab === x ? "active" : ""}
                key={x}
                onClick={() => setTab(x)}
              >
                {x}
              </button>
            ))}
          </div>
          {tab !== "Aging" && tab !== "Cash forecast" && <div className="date-range">
            <label>
              From
              <input
                type="date"
                value={start}
                onChange={(e) => setStart(e.target.value)}
              />
            </label>
            <label>
              To
              <input
                type="date"
                value={end}
                onChange={(e) => setEnd(e.target.value)}
              />
            </label>
            {tab === "Profit & loss" && (
              <button
                className="secondary compare-toggle"
                aria-pressed={compareEnabled}
                disabled={!start || !end}
                onClick={() => setCompareEnabled((value) => !value)}
              >
                {compareEnabled ? "Hide comparison" : "Compare prior period"}
              </button>
            )}
          </div>}
        </div>
        <ErrorBox error={error} />
        {!data && !error ? (
          <Loading />
        ) : (
          data && (
            <div className="report-content">
              {tab === "Profit & loss" && (
                <>
                  <div className="report-title">
                    <h2>Profit & loss statement</h2>
                    <span>
                      {start || "Beginning"} — {end || "Latest"}
                    </span>
                  </div>
                  <div className="report-columns">
                    <ReportSection
                      title="Income"
                      rows={data.accounts.filter((x) => x.kind === "income")}
                      sign={-1}
                      total={data.income}
                    />
                    <ReportSection
                      title="Expenses"
                      rows={data.accounts.filter((x) => x.kind === "expense")}
                      total={data.expenses}
                    />
                  </div>
                  <div className="report-result">
                    <div>
                      <span>
                        NET {Number(data.profit) >= 0 ? "PROFIT" : "LOSS"}
                      </span>
                      <p>Income less expenses for the selected period</p>
                    </div>
                    <strong>{currency(data.profit)}</strong>
                  </div>
                  {compareEnabled && (
                    <section className="comparison-sheet">
                      <div className="report-title">
                        <div>
                          <h2>Compared with the preceding same-length period</h2>
                          <span>
                            {comparison
                              ? `${displayDate(comparison.previous_period.start)} — ${displayDate(comparison.previous_period.end)} compared with ${displayDate(comparison.current_period.start)} — ${displayDate(comparison.current_period.end)}`
                              : `${displayDate(start)} — ${displayDate(end)}`}
                          </span>
                        </div>
                      </div>
                      <ErrorBox error={comparisonError} />
                      {comparisonError ? null : !comparison ? (
                        <Loading />
                      ) : (
                        <>
                          <div className="mini-metrics aging-metrics">
                            <div><span>Income change</span><strong>{currency(comparison.change.income)}</strong></div>
                            <div><span>Expense change</span><strong>{currency(comparison.change.expenses)}</strong></div>
                            <div><span>Profit change</span><strong>{currency(comparison.change.profit)}</strong></div>
                          </div>
                          <div className="table-wrap">
                            <table>
                              <thead><tr><th>Account</th><th className="right">Previous</th><th className="right">Current</th><th className="right">Change</th></tr></thead>
                              <tbody>
                                {comparison.accounts
                                  .filter((row) => row.kind === "income" || row.kind === "expense")
                                  .map((row) => (
                                    <tr key={row.account_id}>
                                      <td>{row.account}</td>
                                      <td className="right">{currency(row.previous)}</td>
                                      <td className="right">{currency(row.current)}</td>
                                      <td className="right strong">{currency(row.change)}</td>
                                    </tr>
                                  ))}
                              </tbody>
                            </table>
                          </div>
                        </>
                      )}
                    </section>
                  )}
                </>
              )}
              {tab === "Balance sheet" && (
                <>
                  <div className="report-title">
                    <h2>Balance sheet</h2>
                    <span>
                      Cumulative through {end || "latest entry"} · start filter
                      does not apply
                    </span>
                  </div>
                  <div className="report-columns">
                    <ReportSection
                      title="Assets"
                      rows={data.balance_sheet_accounts.filter(
                        (x) => x.kind === "asset",
                      )}
                      total={data.assets}
                    />
                    <div>
                      <ReportSection
                        title="Liabilities"
                        rows={data.balance_sheet_accounts.filter(
                          (x) => x.kind === "liability",
                        )}
                        sign={-1}
                        total={data.liabilities}
                      />
                      <ReportSection
                        title="Equity"
                        rows={data.balance_sheet_accounts.filter(
                          (x) => x.kind === "equity",
                        )}
                        sign={-1}
                        total={data.equity}
                      />
                      <div className="report-row">
                        <span>Accumulated profit / loss</span>
                        <strong>{currency(data.retained_earnings)}</strong>
                      </div>
                    </div>
                  </div>
                  <div
                    className={`report-check ${Number(data.difference) === 0 ? "positive" : "negative"}`}
                  >
                    <CheckCircle2 size={19} />
                    {Number(data.difference) === 0
                      ? "Balanced · Assets equal liabilities plus equity and accumulated profit."
                      : `Difference: ${currency(data.difference)}`}
                  </div>
                </>
              )}
              {tab === "Trial balance" && (
                <>
                  <div className="report-title">
                    <h2>Trial balance</h2>
                    <span>Movement within the selected period</span>
                  </div>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Account</th>
                          <th>Type</th>
                          <th className="right">Debit movement</th>
                          <th className="right">Credit movement</th>
                          <th className="right">Net balance</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.accounts.map((x) => (
                          <tr key={x.id}>
                            <td className="strong">{x.name}</td>
                            <td className="capitalize">{x.kind}</td>
                            <td className="right">{currency(x.debit)}</td>
                            <td className="right">{currency(x.credit)}</td>
                            <td className="right">
                              {currency(Math.abs(Number(x.balance)))}{" "}
                              {Number(x.balance) >= 0 ? "Dr" : "Cr"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                      <tfoot>
                        <tr>
                          <td colSpan={2}>Total</td>
                          <td className="right">{currency(data.debits)}</td>
                          <td className="right">{currency(data.credits)}</td>
                          <td className="right">
                            {Number(data.debits) === Number(data.credits)
                              ? "Balanced"
                              : "Check required"}
                          </td>
                        </tr>
                      </tfoot>
                    </table>
                  </div>
                </>
              )}
              {tab === "Tax summary" && (
                <>
                  <div className="report-title">
                    <h2>Tax summary</h2>
                    <span>{start || "Beginning"} — {end || "Latest"}</span>
                  </div>
                  <ErrorBox error={taxError} />
                  {!taxSummary && !taxError ? <Loading /> : taxSummary && (
                    <>
                      <div className="mini-metrics aging-metrics">
                        <div><span>Output tax</span><strong>{currency(taxSummary.output_tax)}</strong></div>
                        <div><span>Input tax</span><strong>{currency(taxSummary.input_tax)}</strong></div>
                        <div><span>Net tax position</span><strong>{currency(taxSummary.net_tax)}</strong></div>
                      </div>
                      <div className="table-wrap">
                        <table>
                          <thead><tr><th>Direction</th><th className="right">Rate</th><th className="right">Taxable value</th><th className="right">Tax</th><th className="right">Lines</th></tr></thead>
                          <tbody>{taxSummary.rows.map((row) => <tr key={`${row.direction}-${row.rate}`}><td className="capitalize">{row.direction}</td><td className="right">{row.rate}%</td><td className="right">{currency(row.taxable)}</td><td className="right strong">{currency(row.tax)}</td><td className="right">{row.documents}</td></tr>)}</tbody>
                        </table>
                        {!taxSummary.rows.length && <p className="muted aging-empty">No tax-bearing invoice lines in this period.</p>}
                      </div>
                      <p className="form-note">{taxSummary.note}</p>
                    </>
                  )}
                </>
              )}
              {tab === "Cost centres" && (
                <>
                  <div className="report-title"><h2>Cost-centre report</h2><span>{start || "Beginning"} — {end || "Latest"}</span></div>
                  <ErrorBox error={costCentreError} />
                  {!costCentreReport && !costCentreError ? <Loading /> : costCentreReport && (
                    <>
                      <div className="table-wrap">
                        <table><thead><tr><th>Cost centre</th><th className="right">Debit</th><th className="right">Credit</th><th className="right">Net</th><th className="right">Vouchers</th></tr></thead>
                          <tbody>{costCentreReport.rows.map((row) => <tr key={row.name}><td className="strong">{row.name}</td><td className="right">{currency(row.debit)}</td><td className="right">{currency(row.credit)}</td><td className="right strong">{currency(row.net)}</td><td className="right">{row.vouchers}</td></tr>)}</tbody>
                        </table>
                        {!costCentreReport.rows.length && <p className="muted aging-empty">No voucher lines have been allocated to a cost centre in this period.</p>}
                      </div>
                      <p className="form-note">{costCentreReport.note}</p>
                    </>
                  )}
                </>
              )}
              {tab === "Budgets" && (
                <>
                  <div className="report-title"><h2>Budget variance</h2><span>Planned versus posted debit movement</span></div>
                  <ErrorBox error={budgetError} />
                  {!budgets && !budgetError ? <Loading /> : budgets && <div className="table-wrap"><table><thead><tr><th>Account</th><th>Period</th><th className="right">Budget</th><th className="right">Actual</th><th className="right">Variance</th></tr></thead><tbody>{budgets.map((row) => <tr key={row.id}><td className="strong">{row.account}</td><td>{displayDate(row.period_start)} — {displayDate(row.period_end)}</td><td className="right">{currency(row.budget)}</td><td className="right">{currency(row.actual)}</td><td className="right strong">{currency(row.variance)}</td></tr>)}</tbody></table>{!budgets.length && <p className="muted aging-empty">No budgets have been created yet.</p>}</div>}
                </>
              )}
              {tab === "Aging" && (
                <>
                  <div className="report-title aging-title">
                    <div>
                      <h2>Receivables & payables aging</h2>
                      <span>Open invoice balances grouped by days past due</span>
                    </div>
                    <div className="aging-filters">
                      <label>
                        Type
                        <select value={agingKind} onChange={(e) => setAgingKind(e.target.value)}>
                          <option value="sale">Customer receivables</option>
                          <option value="purchase">Supplier payables</option>
                        </select>
                      </label>
                      <label>
                        As of
                        <input type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} />
                      </label>
                    </div>
                  </div>
                  <ErrorBox error={agingError} />
                  {agingError ? null : !aging ? (
                    <Loading />
                  ) : (
                    <>
                      <div className="mini-metrics aging-metrics">
                        {[
                          ["Not due", "not_due"],
                          ["1–30 days", "1_30"],
                          ["31–60 days", "31_60"],
                          ["61–90 days", "61_90"],
                          ["Over 90 days", "over_90"],
                        ].map(([label, key]) => (
                          <div key={key}>
                            <span>{label}</span>
                            <strong>{currency(aging.buckets[key])}</strong>
                          </div>
                        ))}
                      </div>
                      <div className="report-result">
                        <div>
                          <span>{agingKind === "sale" ? "TOTAL RECEIVABLES" : "TOTAL PAYABLES"}</span>
                          <p>Outstanding invoice amount as of {displayDate(aging.as_of)}</p>
                        </div>
                        <strong>{currency(aging.total)}</strong>
                      </div>
                      <div className="table-wrap">
                        <table>
                          <thead>
                            <tr>
                              <th>{agingKind === "sale" ? "Customer" : "Supplier"}</th>
                              <th>Invoice</th>
                              <th>Due date</th>
                              <th>Days overdue</th>
                              <th>Age bucket</th>
                              <th className="right">Outstanding</th>
                            </tr>
                          </thead>
                          <tbody>
                            {aging.parties.flatMap((party) => party.invoices.map((invoice) => (
                              <tr key={invoice.id}>
                                <td>{party.party}</td>
                                <td className="strong">{invoice.number}</td>
                                <td>{displayDate(invoice.due_date)}</td>
                                <td>{invoice.overdue_days || "—"}</td>
                                <td className="capitalize">{invoice.bucket.replaceAll("_", "–")}</td>
                                <td className="right">{currency(invoice.outstanding)}</td>
                              </tr>
                            )))}
                          </tbody>
                        </table>
                        {!aging.parties.length && <p className="muted aging-empty">No outstanding invoices for this report.</p>}
                      </div>
                    </>
                  )}
                </>
              )}
              {tab === "Cash forecast" && (
                <>
                  <div className="report-title aging-title">
                    <div>
                      <h2>Invoice-based cash forecast</h2>
                      <span>Current liquid balances plus open invoices by due date · as of {displayDate(forecast?.as_of || today())}</span>
                    </div>
                  </div>
                  <ErrorBox error={forecastError} />
                  {forecastError ? null : !forecast ? (
                    <Loading />
                  ) : (
                    <>
                      <div className="mini-metrics aging-metrics">
                        <div><span>Cash & bank today</span><strong>{currency(forecast.opening_cash)}</strong></div>
                        <div><span>Open receivables</span><strong>{currency(forecast.receivables)}</strong></div>
                        <div><span>Open payables</span><strong>{currency(forecast.payables)}</strong></div>
                      </div>
                      <div className="form-note">
                        Each projected balance assumes invoices are paid in full on their due date; overdue invoices are assumed to clear immediately in the first period. The estimate excludes unbilled sales, future expenses, and collection delays, so use it as a planning scenario rather than a prediction.
                      </div>
                      <div className="table-wrap">
                        <table>
                          <thead>
                            <tr><th>Due period</th><th className="right">Receivables</th><th className="right">Payables</th><th className="right">Net change</th><th className="right">Projected balance</th></tr>
                          </thead>
                          <tbody>
                            {forecast.buckets.map((bucket) => (
                              <tr key={bucket.key}>
                                <td className="strong">{bucket.label}</td>
                                <td className="right">{currency(bucket.receivables)}</td>
                                <td className="right">{currency(bucket.payables)}</td>
                                <td className="right">{currency(bucket.net)}</td>
                                <td className="right strong">{currency(bucket.projected_cash)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <div className="report-title aging-title">
                        <div><h2>Open invoices included</h2></div>
                      </div>
                      {forecast.invoice_details_truncated && <p className="muted aging-empty">Showing up to {forecast.invoice_detail_limit} invoices per due period. Totals above include all open invoices.</p>}
                      <div className="table-wrap">
                        <table>
                          <thead><tr><th>Invoice</th><th>Party</th><th>Type</th><th>Due date</th><th className="right">Outstanding</th></tr></thead>
                          <tbody>
                            {forecast.buckets.flatMap((bucket) => bucket.invoices.map((invoice) => (
                              <tr key={`${bucket.key}-${invoice.number}`}>
                                <td className="strong">{invoice.number}</td>
                                <td>{invoice.party}</td>
                                <td className="capitalize">{invoice.kind === "sale" ? "Receivable" : "Payable"}</td>
                                <td>{displayDate(invoice.due_date)}</td>
                                <td className="right">{currency(invoice.outstanding)}</td>
                              </tr>
                            )))}
                          </tbody>
                        </table>
                        {!forecast.buckets.some((bucket) => bucket.invoices.length) && <p className="muted aging-empty">No open invoices to project.</p>}
                      </div>
                    </>
                  )}
                </>
              )}
              {tab === "Cash flow statement" && (
                <>
                  <div className="report-title aging-title">
                    <div>
                      <h2>Cash flow statement</h2>
                      <span>
                        Ledger-based movements · {start ? displayDate(start) : "Beginning"} — {end ? displayDate(end) : "Latest"}
                      </span>
                    </div>
                  </div>
                  <ErrorBox error={cashFlowError} />
                  {cashFlowError ? null : !cashFlow ? (
                    <Loading />
                  ) : (
                    <>
                      <div className="mini-metrics aging-metrics">
                        <div><span>Opening cash & bank</span><strong>{currency(cashFlow.opening_cash)}</strong></div>
                        <div><span>Net cash movement</span><strong>{currency(cashFlow.net_change)}</strong></div>
                        <div><span>Closing cash & bank</span><strong>{currency(cashFlow.closing_cash)}</strong></div>
                      </div>
                      <div className="form-note">
                        Each cash or bank voucher is classified using the activity mapped to its counterpart accounts. Internal cash transfers net to zero. This management report follows your ledger mappings; it is not a statutory cash-flow filing.
                      </div>
                      {(["operating", "investing", "financing"] as const).map((category) => {
                        const section = cashFlow.sections[category];
                        return (
                          <section className="report-section" key={category}>
                            <h3>{category[0].toUpperCase() + category.slice(1)} activities</h3>
                            {section.rows.map((row) => (
                              <div className="report-row" key={row.account_id}>
                                <span>{row.account}</span>
                                <select
                                  value={category}
                                  onChange={(event) => updateCashFlowCategory(row.account_id, event.target.value)}
                                  aria-label={`Classify ${row.account}`}
                                >
                                  <option value="">Unclassify</option>
                                  <option value="operating">Operating</option>
                                  <option value="investing">Investing</option>
                                  <option value="financing">Financing</option>
                                </select>
                                <strong>{currency(row.net)}</strong>
                              </div>
                            ))}
                            {!section.rows.length && <p className="muted small">No classified movements.</p>}
                            <div className="report-row total">
                              <strong>Net {category} cash flow</strong>
                              <strong>{currency(section.net)}</strong>
                            </div>
                          </section>
                        );
                      })}
                      {cashFlow.unclassified.rows.length > 0 && (
                        <section className="report-section">
                          <h3>Unclassified movements</h3>
                          <p className="muted small">Choose an activity for each counterpart account. The statement keeps these amounts visible until they are classified.</p>
                          <div className="table-wrap">
                            <table>
                              <thead><tr><th>Counterpart account</th><th className="right">Receipts</th><th className="right">Payments</th><th className="right">Net</th><th>Activity</th></tr></thead>
                              <tbody>
                                {cashFlow.unclassified.rows.map((row) => (
                                  <tr key={row.account_id}>
                                    <td className="strong">{row.account}</td>
                                    <td className="right">{currency(row.receipts)}</td>
                                    <td className="right">{currency(row.payments)}</td>
                                    <td className="right">{currency(row.net)}</td>
                                    <td>
                                      <select
                                        value=""
                                        onChange={(event) => updateCashFlowCategory(row.account_id, event.target.value)}
                                        aria-label={`Classify ${row.account}`}
                                      >
                                        <option value="">Choose activity</option>
                                        <option value="operating">Operating</option>
                                        <option value="investing">Investing</option>
                                        <option value="financing">Financing</option>
                                      </select>
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                              <tfoot><tr><td>Unclassified total</td><td className="right">{currency(cashFlow.unclassified.receipts)}</td><td className="right">{currency(cashFlow.unclassified.payments)}</td><td className="right">{currency(cashFlow.unclassified.net)}</td><td /></tr></tfoot>
                            </table>
                          </div>
                        </section>
                      )}
                      <div className={`report-check ${Number(cashFlow.reconciliation_difference) === 0 ? "positive" : "negative"}`}>
                        <CheckCircle2 size={19} />
                        {Number(cashFlow.reconciliation_difference) === 0
                          ? `Cash movement reconciles to the cash book.${cashFlow.mapping_required ? ` ${cashFlow.unclassified.rows.length} counterpart accounts need classification.` : " All counterpart accounts are classified."}`
                          : `Cash-flow difference: ${currency(cashFlow.reconciliation_difference)}`}
                      </div>
                    </>
                  )}
                </>
              )}
              {tab === "Cash book" && (
                <>
                  <div className="report-title aging-title">
                    <div>
                      <h2>Cash & bank book</h2>
                      <span>
                        Posted movement across all cash and bank accounts
                        {start || end
                          ? ` · ${start ? displayDate(start) : "Beginning"} — ${end ? displayDate(end) : "Latest"}`
                          : " · All dates"}
                      </span>
                    </div>
                  </div>
                  <ErrorBox error={cashBookError} />
                  {cashBookError ? null : !cashBook ? (
                    <Loading />
                  ) : (
                    <>
                      <div className="mini-metrics aging-metrics">
                        <div><span>Opening balance</span><strong>{currency(cashBook.opening)}</strong></div>
                        <div><span>Received</span><strong>{currency(cashBook.receipts)}</strong></div>
                        <div><span>Paid</span><strong>{currency(cashBook.payments)}</strong></div>
                        <div><span>Closing balance</span><strong>{currency(cashBook.closing)}</strong></div>
                      </div>
                      <div className="form-note">
                        Internal transfers appear as a payment in one account and a receipt in another. Their combined effect on the closing balance is zero.
                      </div>
                      <div className="table-wrap">
                        <table>
                          <thead>
                            <tr><th>Date / Entry</th><th>Cash or bank</th><th>Counterpart</th><th className="right">Received</th><th className="right">Paid</th><th className="right">Account balance</th></tr>
                          </thead>
                          <tbody>
                            {cashBook.rows.map((row, index) => (
                              <tr key={`${row.account_id}-${row.number}-${index}`}>
                                <td><strong>{row.description}</strong><small>{displayDate(row.date)} · {row.number}</small></td>
                                <td>{row.account}</td>
                                <td>{row.counterpart || "—"}</td>
                                <td className="right">{currency(row.received)}</td>
                                <td className="right">{currency(row.paid)}</td>
                                <td className="right">{currency(Math.abs(Number(row.balance)))} {Number(row.balance) >= 0 ? "Dr" : "Cr"}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                        {!cashBook.rows.length && <p className="muted aging-empty">No cash or bank movements in this range.</p>}
                      </div>
                      {cashBook.accounts.length > 1 && (
                        <section className="report-section cash-account-totals">
                          <h3>Account balances</h3>
                          {cashBook.accounts.map((account) => (
                            <div className="report-row" key={account.id}>
                              <span>{account.name}</span>
                              <span>
                                {currency(Math.abs(Number(account.opening)))} {Number(account.opening) >= 0 ? "Dr" : "Cr"}
                                <span className="muted small"> → </span>
                                {currency(Math.abs(Number(account.closing)))} {Number(account.closing) >= 0 ? "Dr" : "Cr"}
                              </span>
                            </div>
                          ))}
                        </section>
                      )}
                    </>
                  )}
                </>
              )}
            </div>
          )
        )}
      </section>
    </>
  );
}

function ReportSection({
  title,
  rows,
  total,
  sign = 1,
}: {
  title: string;
  rows: Account[];
  total: string;
  sign?: number;
}) {
  return (
    <section className="report-section">
      <h3>{title}</h3>
      {rows.map((x) => (
        <div className="report-row" key={x.id}>
          <span>{x.name}</span>
          <span>{currency(Number(x.balance) * sign)}</span>
        </div>
      ))}
      <div className="report-row total">
        <strong>Total {title.toLowerCase()}</strong>
        <strong>{currency(total)}</strong>
      </div>
    </section>
  );
}
