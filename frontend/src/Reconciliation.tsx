import { useEffect, useRef, useState } from "react";
import { ArrowDownToLine, ArrowRightLeft, Upload } from "lucide-react";
import {
  api,
  currency,
  displayDate,
  type Account,
  type Invoice,
  type Reconciliation,
  type StatementTransaction,
} from "./api";
import { Empty, ErrorBox } from "./ui";

export default function ReconciliationPage({
  accounts,
  canWrite,
  onChanged,
}: {
  accounts: Account[];
  canWrite: boolean;
  onChanged: () => void;
}) {
  const [accountId, setAccountId] = useState("");
  const [data, setData] = useState<Reconciliation | null>(null);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [version, setVersion] = useState(0);
  const fileInput = useRef<HTMLInputElement>(null);
  const banks = accounts.filter((x) => ["bank", "cash"].includes(x.category));

  useEffect(() => {
    if (!accountId && banks.length) setAccountId(banks[0].id);
  }, [accountId, banks]);

  useEffect(() => {
    if (!accountId) {
      setData(null);
      return;
    }
    let active = true;
    setError("");
    api<Reconciliation>(`/reconciliation?account_id=${accountId}`)
      .then((result) => {
        if (active) setData(result);
      })
      .catch((e) => {
        if (active) setError((e as Error).message);
      });
    api<Invoice[]>("/invoices")
      .then((result) => {
        if (active) setInvoices(result);
      })
      .catch((e) => {
        if (active) setError((e as Error).message);
      });
    return () => {
      active = false;
    };
  }, [accountId, version]);

  async function importFile(file?: File) {
    if (!file || !accountId) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const body = new FormData();
      body.append("account_id", accountId);
      body.append("file", file);
      const result = await api<{
        imported: number;
        duplicates: number;
        already_imported: boolean;
      }>("/reconciliation/import", { method: "POST", body });
      setVersion((x) => x + 1);
      onChanged();
      if (result.already_imported)
        setNotice("This exact statement file was already imported.");
      else if (result.duplicates)
        setNotice(
          `Imported ${result.imported} transactions. Skipped ${result.duplicates} duplicate references.`,
        );
      else setNotice(`Imported ${result.imported} statement transactions.`);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      if (fileInput.current) fileInput.current.value = "";
    }
  }

  async function match(lineId: string, entryId: string) {
    setBusy(true);
    setError("");
    try {
      await api(`/reconciliation/${lineId}/match`, {
        method: "POST",
        body: JSON.stringify({ entry_id: entryId }),
      });
      setVersion((x) => x + 1);
      onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function unmatch(lineId: string) {
    setBusy(true);
    setError("");
    try {
      await api(`/reconciliation/${lineId}/unmatch`, { method: "POST" });
      setVersion((x) => x + 1);
      onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function record(
    lineId: string,
    payload: {
      counterpart_account_id: string;
      description: string;
      invoice_id?: string;
    },
  ): Promise<boolean> {
    setBusy(true);
    setError("");
    try {
      await api(`/reconciliation/${lineId}/record`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setVersion((x) => x + 1);
      onChanged();
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  function downloadTemplate() {
    const content = "date,description,debit,credit,reference\n";
    const url = URL.createObjectURL(new Blob([content], { type: "text/csv" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "audit-bank-statement-template.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">STATEMENT IMPORT & MATCHING</div>
          <h1>Bank reconciliation</h1>
          <p className="muted">
            Match statement transactions to posted entries in your books.
          </p>
        </div>
        <div className="inventory-actions">
          <button className="secondary" onClick={downloadTemplate}>
            <ArrowDownToLine size={16} /> CSV template
          </button>
          {canWrite && accountId && (
            <>
              <input
                ref={fileInput}
                type="file"
                accept=".csv,text/csv"
                hidden
                onChange={(event) => importFile(event.target.files?.[0])}
              />
              <button
                className="primary"
                disabled={busy}
                onClick={() => fileInput.current?.click()}
              >
                <Upload size={16} /> Import statement
              </button>
            </>
          )}
        </div>
      </div>
      <ErrorBox error={error} />
      {notice && <div className="success-note" role="status">{notice}</div>}
      {!banks.length ? (
        <Empty
          title="Create a bank or cash account first"
          detail="Add an account with the Bank or Cash category before importing a statement."
        />
      ) : (
        <>
          <section className="panel reconciliation-toolbar">
            <label>
              Bank or cash account
              <select
                value={accountId}
                onChange={(event) => setAccountId(event.target.value)}
              >
                {banks.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
            </label>
            <p className="form-note">
              CSV columns: date, description, debit, credit, and optional reference.
              Debits are money out; credits are money in.
            </p>
          </section>
          {data && (
            <div className="mini-metrics">
              <div>
                <span>Matched</span>
                <strong>{data.totals.matched}</strong>
              </div>
              <div>
                <span>Needs review</span>
                <strong>{data.totals.unmatched}</strong>
              </div>
              <div>
                <span>Account</span>
                <strong>{data.account.name}</strong>
              </div>
            </div>
          )}
          <section className="panel">
            {data?.transactions.length ? (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Statement transaction</th>
                      <th>Money in / out</th>
                      <th>Status</th>
                      <th>Ledger match</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.transactions.map((line) => (
                      <StatementRow
                        key={line.id}
                        line={line}
                        accounts={accounts}
                        bankAccountId={data.account.id}
                        invoices={invoices}
                        busy={busy}
                        canWrite={canWrite}
                        onMatch={(entryId) => match(line.id, entryId)}
                        onUnmatch={() => unmatch(line.id)}
                        onRecord={(payload) => record(line.id, payload)}
                      />
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <Empty
                title="No statement transactions yet"
                detail="Download the CSV template, fill it with a bank statement, and import it to see exact amount and date suggestions."
              />
            )}
          </section>
        </>
      )}
    </>
  );
}

function StatementRow({
  line,
  accounts,
  bankAccountId,
  invoices,
  busy,
  canWrite,
  onMatch,
  onUnmatch,
  onRecord,
}: {
  line: StatementTransaction;
  accounts: Account[];
  bankAccountId: string;
  invoices: Invoice[];
  busy: boolean;
  canWrite: boolean;
  onMatch: (entryId: string) => void;
  onUnmatch: () => void;
  onRecord: (payload: {
    counterpart_account_id: string;
    description: string;
    invoice_id?: string;
  }) => Promise<boolean>;
}) {
  const [recording, setRecording] = useState(false);
  const [counterpartId, setCounterpartId] = useState("");
  const [invoiceId, setInvoiceId] = useState("");
  const [description, setDescription] = useState(line.description);
  const counterpart = accounts.find((item) => item.id === counterpartId);
  const partyInvoices = invoices.filter(
    (invoice) =>
      invoice.party_id === counterpartId &&
      invoice.kind === (Number(line.amount) > 0 ? "sale" : "purchase") &&
      Number(invoice.outstanding) >= Math.abs(Number(line.amount)) &&
      invoice.date <= line.date,
  );

  return (
    <tr>
      <td>
        <strong>{displayDate(line.date)}</strong>
        <small>{line.description}</small>
        {line.reference && <small>Ref · {line.reference}</small>}
      </td>
      <td className={Number(line.amount) >= 0 ? "positive" : "negative"}>
        {Number(line.amount) >= 0 ? "+" : "−"}
        {currency(Math.abs(Number(line.amount)))}
      </td>
      <td>
        <span className={`badge ${line.status}`}>{line.status}</span>
      </td>
      <td>
        {line.matched ? (
          <div className="reconciliation-match">
            <strong>{line.matched.voucher_number}</strong>
            <small>
              {displayDate(line.matched.date)} · {line.matched.description}
            </small>
            {canWrite && (
              <button
                className="text-button"
                disabled={busy}
                onClick={onUnmatch}
              >
                Undo match
              </button>
            )}
          </div>
        ) : (
          <div className="reconciliation-actions">
            {line.suggestions.length ? (
              <div className="reconciliation-suggestions">
                {line.suggestions.map((suggestion) => (
                  <div className="reconciliation-match" key={suggestion.entry_id}>
                    <div>
                      <strong>{suggestion.voucher_number}</strong>
                      <small>
                        {displayDate(suggestion.date)} · {suggestion.description}
                      </small>
                      <small>{suggestion.days_apart} days from statement</small>
                    </div>
                    {canWrite && (
                      <button
                        className="secondary compact-button"
                        disabled={busy}
                        onClick={() => onMatch(suggestion.entry_id)}
                      >
                        <ArrowRightLeft size={14} /> Match
                      </button>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <span className="muted small">
                No exact amount match within five days.
              </span>
            )}
            {canWrite && (recording ? (
              <form
                className="statement-entry-form"
                onSubmit={async (event) => {
                  event.preventDefault();
                  const saved = await onRecord({
                    counterpart_account_id: counterpartId,
                    description,
                    ...(counterpart?.category === "customer" || counterpart?.category === "supplier"
                      ? { invoice_id: invoiceId }
                      : {}),
                  });
                  if (saved) setRecording(false);
                }}
              >
                <label>
                  Offset account
                  <select
                    value={counterpartId}
                    required
                    onChange={(event) => {
                      setCounterpartId(event.target.value);
                      setInvoiceId("");
                    }}
                  >
                    <option value="">Choose an account</option>
                    {accounts
                      .filter((item) => item.id !== bankAccountId)
                      .filter((item) =>
                        Number(line.amount) > 0
                          ? item.category !== "supplier"
                          : item.category !== "customer",
                      )
                      .map((item) => (
                        <option value={item.id} key={item.id}>
                          {item.name} · {item.category}
                        </option>
                      ))}
                  </select>
                </label>
                {(counterpart?.category === "customer" || counterpart?.category === "supplier") && (
                  <label>
                    Invoice to settle
                    <select
                      value={invoiceId}
                      required
                      onChange={(event) => setInvoiceId(event.target.value)}
                    >
                      <option value="">Choose an open invoice</option>
                      {partyInvoices.map((invoice) => (
                        <option value={invoice.id} key={invoice.id}>
                          {invoice.number} · {currency(invoice.outstanding)} open
                        </option>
                      ))}
                    </select>
                    {!partyInvoices.length && <small>No eligible invoice covers this amount.</small>}
                  </label>
                )}
                <label>
                  Voucher description
                  <input
                    value={description}
                    minLength={3}
                    maxLength={500}
                    required
                    onChange={(event) => setDescription(event.target.value)}
                  />
                </label>
                <div className="statement-entry-buttons">
                  <button type="button" className="text-button" onClick={() => setRecording(false)}>Cancel</button>
                  <button className="primary compact-button" disabled={busy || !counterpartId || ((counterpart?.category === "customer" || counterpart?.category === "supplier") && !invoiceId)}>
                    Record & match
                  </button>
                </div>
              </form>
            ) : (
              <button
                className="secondary compact-button"
                disabled={busy}
                onClick={() => setRecording(true)}
              >
                Record to ledger
              </button>
            ))}
          </div>
        )}
      </td>
    </tr>
  );
}
