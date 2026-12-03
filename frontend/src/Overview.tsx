import {
  ArrowDownLeft,
  ArrowUpRight,
  ArrowRight,
  Plus,
  Wallet,
  TrendingUp,
  Receipt,
  Landmark,
} from "lucide-react";
import { compact, currency, displayDate, type Dashboard } from "./api";
import { Empty, Status } from "./ui";

export default function Overview({
  data,
  name,
  canWrite,
  onNavigate,
  onCreate,
  onAsk,
}: {
  data: Dashboard;
  name: string;
  canWrite: boolean;
  onNavigate: (page: string) => void;
  onCreate: (kind: string) => void;
  onAsk: (text: string) => void;
}) {
  const maximum = Math.max(
    1,
    ...data.trend.flatMap((x) => [Number(x.income), Number(x.expenses)]),
  );
  const totalExpense = data.expenses_by_account.reduce(
    (sum, x) => sum + Number(x.balance),
    0,
  );
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">YOUR BUSINESS AT A GLANCE</div>
          <h1>
            Good to see you, {name.split(" ")[0]}
            <span className="gold">.</span>
          </h1>
          <p className="muted">Here’s where your business stands today.</p>
        </div>
        {canWrite && (
          <button className="primary" onClick={() => onCreate("voucher")}>
            <Plus size={17} /> New entry
          </button>
        )}
      </div>
      <div className="metrics">
        {[
          {
            title: "Revenue this month",
            value: data.income,
            icon: TrendingUp,
            note: data.month,
          },
          {
            title: "Expenses this month",
            value: data.expenses,
            icon: Receipt,
            note: "From posted expense accounts",
          },
          {
            title: "Net profit this month",
            value: data.profit,
            icon: Landmark,
            note: "Income less expenses",
          },
          {
            title: "Cash & bank",
            value: data.cash,
            icon: Wallet,
            note: "Combined current balance",
          },
        ].map((metric, index) => (
          <section
            className={`metric ${index === 3 ? "dark" : ""}`}
            key={metric.title}
          >
            <div className="metric-top">
              <span>{metric.title}</span>
              <metric.icon size={18} />
            </div>
            <strong>{currency(metric.value)}</strong>
            <span className="metric-note">{metric.note}</span>
          </section>
        ))}
      </div>
      <section className="assistant-banner">
        <div className="brand-symbol-wrap">
          <img className="brand-symbol" src="/audit-logo.png" alt="" />
        </div>
        <div>
          <h3>Your books have answers. Just ask.</h3>
          <p>Check balances, understand performance, or prepare an entry.</p>
        </div>
        <button onClick={() => onAsk("Show my profit and loss")}>
          Ask Audit <ArrowUpRight size={17} />
        </button>
      </section>
      <div className="dashboard-grid">
        <section className="panel cashflow">
          <div className="panel-heading">
            <div>
              <h2>Income & expenses</h2>
              <p className="muted small">A six-month view of your business</p>
            </div>
            <div className="chart-legend">
              <span>
                <i />
                Income
              </span>
              <span>
                <i />
                Expenses
              </span>
            </div>
          </div>
          <div
            className="bar-chart"
            role="img"
            aria-label="Monthly income and expense chart"
          >
            <div className="chart-scale">
              <span>{compact(maximum)}</span>
              <span>{compact(maximum / 2)}</span>
              <span>₹0</span>
            </div>
            <div className="chart-columns">
              {data.trend.map((month, i) => (
                <div className="chart-month" key={`${month.month}-${i}`}>
                  <div className="bars">
                    <div
                      className="bar income"
                      style={{
                        height: `${Math.max(1, (Number(month.income) / maximum) * 100)}%`,
                      }}
                      title={`${month.month} income: ${currency(month.income)}`}
                    />
                    <div
                      className="bar expense"
                      style={{
                        height: `${Math.max(1, (Number(month.expenses) / maximum) * 100)}%`,
                      }}
                      title={`${month.month} expenses: ${currency(month.expenses)}`}
                    />
                  </div>
                  <span>{month.month}</span>
                </div>
              ))}
            </div>
          </div>
          <div className="chart-foot">
            <span>Based on posted entries</span>
            <button
              className="text-button"
              onClick={() => onNavigate("Reports")}
            >
              View reports <ArrowRight size={14} />
            </button>
          </div>
        </section>
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Money to keep an eye on</h2>
              <p className="muted small">Open sales and purchase invoices</p>
            </div>
          </div>
          <div className="outstanding-card">
            <div className="round-icon mint">
              <ArrowDownLeft size={21} />
            </div>
            <div>
              <span className="muted">To receive</span>
              <strong>{currency(data.receivables)}</strong>
            </div>
            <button
              className="icon-button"
              aria-label="View sales invoices"
              onClick={() => onNavigate("Sales")}
            >
              <ArrowUpRight size={18} />
            </button>
          </div>
          <div className="outstanding-card">
            <div className="round-icon sand">
              <ArrowUpRight size={21} />
            </div>
            <div>
              <span className="muted">To pay</span>
              <strong>{currency(data.payables)}</strong>
            </div>
            <button
              className="icon-button"
              aria-label="View purchase bills"
              onClick={() => onNavigate("Purchases")}
            >
              <ArrowUpRight size={18} />
            </button>
          </div>
          <div className="quiet-note">
            <ShieldIcon /> Figures are calculated from your books, not generated
            by AI.
          </div>
        </section>
        <section className="panel transactions">
          <div className="panel-heading">
            <div>
              <h2>Recent activity</h2>
              <p className="muted small">The latest entries in your books</p>
            </div>
            <button
              className="text-button"
              onClick={() => onNavigate("Vouchers")}
            >
              View all <ArrowRight size={14} />
            </button>
          </div>
          {data.recent.length ? (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Transaction</th>
                    <th>Date</th>
                    <th>Type</th>
                    <th className="right">Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {data.recent.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <span className="cell-title">{item.description}</span>
                        <small>{item.number}</small>
                      </td>
                      <td>{displayDate(item.date)}</td>
                      <td>
                        <Status value={item.kind} />
                      </td>
                      <td className="right strong">{currency(item.amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <Empty
              title="A fresh set of books"
              detail="Create your first voucher or invoice to get started."
            />
          )}
        </section>
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Where money went</h2>
              <p className="muted small">Expenses · {data.month}</p>
            </div>
          </div>
          {data.expenses_by_account.length ? (
            <div className="expense-list">
              {data.expenses_by_account.map((item, i) => (
                <div key={item.id}>
                  <div className="expense-label">
                    <span>
                      <i
                        style={{
                          background: [
                            "#233e5c",
                            "#b18b41",
                            "#799a99",
                            "#a9b6c6",
                          ][i % 4],
                        }}
                      />
                      {item.name}
                    </span>
                    <strong>{currency(item.balance)}</strong>
                  </div>
                  <div className="track">
                    <div
                      style={{
                        width: `${(Number(item.balance) / totalExpense) * 100}%`,
                        background: [
                          "#233e5c",
                          "#b18b41",
                          "#799a99",
                          "#a9b6c6",
                        ][i % 4],
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <Empty title="No expenses this month" />
          )}
          <div className="panel-footer">
            <span>Total expenses</span>
            <strong>{currency(data.expenses)}</strong>
          </div>
        </section>
      </div>
    </>
  );
}

function ShieldIcon() {
  return <span className="verified-dot">✓</span>;
}
