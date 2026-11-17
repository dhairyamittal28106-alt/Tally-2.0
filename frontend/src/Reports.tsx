import { useEffect, useState } from "react";
import { Download, CheckCircle2 } from "lucide-react";
import { api, currency, today, type Account, type Report } from "./api";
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
        <a className="secondary" href={`/api/reports/export?${query}`}>
          <Download size={16} /> Export trial balance
        </a>
      </div>
      <section className="panel">
        <div className="report-toolbar">
          <div className="tabs">
            {["Profit & loss", "Balance sheet", "Trial balance"].map((x) => (
              <button
                className={tab === x ? "active" : ""}
                key={x}
                onClick={() => setTab(x)}
              >
                {x}
              </button>
            ))}
          </div>
          <div className="date-range">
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
          </div>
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
