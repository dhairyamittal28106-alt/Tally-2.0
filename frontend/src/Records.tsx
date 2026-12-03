import { useEffect, useRef, useState, type FormEvent } from "react";
import { Plus, Search, ArrowUpRight, Printer, Undo2, Download, Pencil } from "lucide-react";
import {
  api,
  currency,
  displayDate,
  post,
  requestKey,
  today,
  type Account,
  type Invoice,
  type PurchaseOrder,
  type Voucher,
} from "./api";
import { Empty, ErrorBox, Loading, Modal, Status } from "./ui";

export function Accounts({
  accounts,
  canWrite,
  onCreate,
  onEdit,
}: {
  accounts: Account[];
  canWrite: boolean;
  onCreate: () => void;
  onEdit: (account: Account) => void;
}) {
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<Account | null>(null);
  const filtered = accounts.filter((x) =>
    `${x.name} ${x.kind} ${x.category}`
      .toLowerCase()
      .includes(search.toLowerCase()),
  );
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">THE FOUNDATION OF YOUR BOOKS</div>
          <h1>Accounts & ledgers</h1>
          <p className="muted">
            Every balance has a story. Open an account to see it.
          </p>
        </div>
        {canWrite && (
          <button className="primary" onClick={onCreate}>
            <Plus size={17} /> New account
          </button>
        )}
      </div>
      <section className="panel">
        <div className="list-toolbar">
          <div className="search-field">
            <Search size={17} />
            <input
              aria-label="Search accounts"
              placeholder="Search accounts, categories…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <span className="muted small">{filtered.length} accounts</span>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Account name</th>
                <th>Type</th>
                <th>Category</th>
                <th className="right">Balance</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {filtered.map((acc) => (
                <tr key={acc.id}>
                  <td>
                    <button
                      className="table-link"
                      onClick={() => setSelected(acc)}
                    >
                      {acc.name}
                    </button>
                    {acc.email && <small>{acc.email}</small>}
                  </td>
                  <td className="capitalize">{acc.kind}</td>
                  <td>
                    <Status value={acc.category} />
                  </td>
                  <td className="right strong">
                    {currency(Math.abs(Number(acc.balance)))}{" "}
                    <span className="muted small">
                      {Number(acc.balance) >= 0 ? "Dr" : "Cr"}
                    </span>
                  </td>
                  <td>
                    <button
                      className="icon-button"
                      aria-label={`Open ${acc.name} ledger`}
                      onClick={() => setSelected(acc)}
                    >
                      <ArrowUpRight size={17} />
                    </button>
                    {canWrite && (
                      <button
                        className="icon-button"
                        aria-label={`Edit ${acc.name}`}
                        onClick={() => onEdit(acc)}
                      >
                        <Pencil size={16} />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!filtered.length && <Empty title="No matching accounts" />}
      </section>
      {selected && (
        <Ledger account={selected} onClose={() => setSelected(null)} />
      )}
    </>
  );
}

function Ledger({
  account,
  onClose,
}: {
  account: Account;
  onClose: () => void;
}) {
  const [data, setData] = useState<{
    opening: string;
    closing: string;
    rows: {
      id: string;
      date: string;
      number: string;
      description: string;
      debit: string;
      credit: string;
      balance: string;
    }[];
  } | null>(null);
  const [error, setError] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  useEffect(() => {
    let active = true;
    setData(null);
    setError("");
    const params = new URLSearchParams({
      ...(start ? { start } : {}),
      ...(end ? { end } : {}),
    });
    api<typeof data>(`/accounts/${account.id}/ledger?${params}`)
      .then((value) => {
        if (active) setData(value);
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [account.id, start, end]);
  const exportParams = new URLSearchParams({
    ...(start ? { start } : {}),
    ...(end ? { end } : {}),
  });
  return (
    <Modal title={`${account.name} · Ledger`} onClose={onClose} wide>
      <ErrorBox error={error} />
      <div className="date-range ledger-filters">
        <label>
          From
          <input aria-label="Ledger start date" type="date" value={start} onChange={(e) => setStart(e.target.value)} />
        </label>
        <label>
          To
          <input aria-label="Ledger end date" type="date" value={end} onChange={(e) => setEnd(e.target.value)} />
        </label>
        <a className="secondary" href={`/api/accounts/${account.id}/ledger/export?${exportParams}`}>
          <Download size={15} /> Export CSV
        </a>
      </div>
      {!data ? (
        <Loading />
      ) : (
        <>
          <div className="ledger-balance">
            <span>Opening balance: <strong>{currency(Math.abs(Number(data.opening)))} {Number(data.opening) >= 0 ? "Dr" : "Cr"}</strong></span>
            <span>Closing balance: <strong>{currency(Math.abs(Number(data.closing)))} {Number(data.closing) >= 0 ? "Dr" : "Cr"}</strong></span>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Date / Entry</th>
                  <th className="right">Debit</th>
                  <th className="right">Credit</th>
                  <th className="right">Balance</th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row) => (
                  <tr key={row.id}>
                    <td>
                      <strong>{row.description}</strong>
                      <small>
                        {displayDate(row.date)} · {row.number}
                      </small>
                    </td>
                    <td className="right">{currency(row.debit)}</td>
                    <td className="right">{currency(row.credit)}</td>
                    <td className="right">
                      {currency(Math.abs(Number(row.balance)))}{" "}
                      {Number(row.balance) >= 0 ? "Dr" : "Cr"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!data.rows.length && (
            <Empty
              title="No entries yet"
              detail="This ledger will update when a transaction is posted."
            />
          )}
        </>
      )}
    </Modal>
  );
}

export function Vouchers({
  vouchers,
  canWrite,
  onCreate,
  onChanged,
}: {
  vouchers: Voucher[];
  canWrite: boolean;
  onCreate: () => void;
  onChanged: () => void;
}) {
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<Voucher | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [reversing, setReversing] = useState(false);
  const [reversalDate, setReversalDate] = useState(today());
  const filtered = vouchers.filter((x) =>
    `${x.description} ${x.number} ${x.kind}`
      .toLowerCase()
      .includes(search.toLowerCase()),
  );
  async function reverse() {
    if (!selected) return;
    setBusy(true);
    setError("");
    try {
      await post(
        `/vouchers/${selected.id}/reverse?reversal_date=${reversalDate}`,
      );
      setSelected(null);
      onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">A CLEAR RECORD OF EVERY MOVE</div>
          <h1>Vouchers</h1>
          <p className="muted">
            Posted entries, with a complete accounting trail.
          </p>
        </div>
        {canWrite && (
          <button className="primary" onClick={onCreate}>
            <Plus size={17} /> New entry
          </button>
        )}
      </div>
      <section className="panel">
        <div className="list-toolbar">
          <div className="search-field">
            <Search size={17} />
            <input
              aria-label="Search vouchers"
              placeholder="Search descriptions, numbers, types…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <span className="muted small">
            Latest {vouchers.length} entries · up to 500
          </span>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Entry</th>
                <th>Date</th>
                <th>Type</th>
                <th>Source</th>
                <th className="right">Amount</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((item) => (
                <tr key={item.id}>
                  <td>
                    <button
                      className="table-link"
                      onClick={() => {
                        setSelected(item);
                        setError("");
                        setReversing(false);
                      }}
                    >
                      {item.description}
                    </button>
                    <small>
                      {item.number}
                      {item.reversed ? " · Reversed" : ""}
                    </small>
                  </td>
                  <td>{displayDate(item.date)}</td>
                  <td>
                    <Status value={item.kind} />
                  </td>
                  <td className="capitalize">{item.source}</td>
                  <td className="right strong">{currency(item.amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!filtered.length && <Empty title="No entries found" />}
      </section>
      {selected && (
        <Modal title={selected.number} onClose={() => setSelected(null)} wide>
          <ErrorBox error={error} />
          <div className="summary-box">
            <strong>{selected.description}</strong>
            <span>
              {displayDate(selected.date)} · {selected.kind} · {selected.source}
            </span>
          </div>
          <table>
            <thead>
              <tr>
                <th>Account</th>
                <th className="right">Debit</th>
                <th className="right">Credit</th>
              </tr>
            </thead>
            <tbody>
              {selected.lines.map((x, i) => (
                <tr key={i}>
                  <td>{x.account}</td>
                  <td className="right">{currency(x.debit)}</td>
                  <td className="right">{currency(x.credit)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {selected.settlements.length > 0 && (
            <section className="voucher-allocations">
              <h3>Invoice allocations</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Invoice</th>
                      <th>Party</th>
                      <th>Type</th>
                      <th className="right">Amount</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {selected.settlements.map((allocation) => (
                      <tr key={allocation.invoice_number}>
                        <td className="strong">{allocation.invoice_number}</td>
                        <td>{allocation.party}</td>
                        <td className="capitalize">{allocation.kind}</td>
                        <td className="right">{currency(allocation.amount)}</td>
                        <td>{allocation.reversed ? "Reversed" : "Active"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
          {canWrite && !selected.reversed && !selected.reverses_id && (
            <div className="reversal-area">
              {reversing ? (
                <>
                  <p>
                    A reversal creates an opposite entry and retains this
                    original. Reversing an invoice settlement also restores its
                    allocation to the invoice balance. Invoice postings must be
                    corrected with an adjustment note.
                  </p>
                  <label>
                    Reversal date
                    <input
                      type="date"
                      min={selected.date}
                      value={reversalDate}
                      onChange={(e) => setReversalDate(e.target.value)}
                    />
                  </label>
                  <button
                    className="danger-button"
                    disabled={busy}
                    onClick={reverse}
                  >
                    Confirm reversal
                  </button>
                </>
              ) : (
                <button
                  className="secondary"
                  onClick={() => setReversing(true)}
                >
                  <Undo2 size={15} /> Prepare reversal
                </button>
              )}
            </div>
          )}
        </Modal>
      )}
    </>
  );
}

export function Invoices({
  invoices,
  kind,
  canWrite,
  company,
  onCreate,
  onSettle,
  onBatchSettle,
  onAdjust,
  onReturn,
}: {
  invoices: Invoice[];
  kind: string;
  canWrite: boolean;
  company: string;
  onCreate: () => void;
  onSettle: (invoice: Invoice) => void;
  onBatchSettle: () => void;
  onAdjust: (invoice: Invoice) => void;
  onReturn: (invoice: Invoice) => void;
}) {
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<Invoice | null>(null);
  const sale = kind === "sale";
  const records = invoices.filter((x) => x.kind === kind);
  const filtered = records.filter((x) =>
    `${x.party} ${x.number} ${x.status}`
      .toLowerCase()
      .includes(search.toLowerCase()),
  );
  const total = records.reduce((sum, x) => sum + Number(x.total), 0);
  const outstanding = records.reduce(
    (sum, x) => sum + Number(x.outstanding),
    0,
  );
  function downloadInvoices() {
    const escape = (value: string) => `"${value.replace(/"/g, '""')}"`;
    const rows = [
      ["Number", "Party", "Date", "Due date", "Status", "Total", "Outstanding"],
      ...filtered.map((item) => [
        item.number,
        item.party,
        item.date,
        item.due_date,
        item.status,
        item.total,
        item.outstanding,
      ]),
    ];
    const content = rows.map((row) => row.map((value) => escape(String(value))).join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([content], { type: "text/csv" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `audit-${sale ? "sales-invoices" : "purchase-bills"}.csv`;
    anchor.click();
    URL.revokeObjectURL(url);
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">
            {sale
              ? "FROM GOOD WORK TO GETTING PAID"
              : "KEEP EVERY PURCHASE ACCOUNTED FOR"}
          </div>
          <h1>{sale ? "Sales invoices" : "Purchase bills"}</h1>
          <p className="muted">
            {sale
              ? "Bill your customers and keep track of what’s due."
              : "Record supplier bills and manage your payables."}
          </p>
        </div>
        <div className="inventory-actions">
          <button className="secondary" onClick={downloadInvoices} disabled={!filtered.length}>
            <Download size={16} /> Export CSV
          </button>
          {canWrite && (
            <>
            {outstanding > 0 && (
              <button className="secondary" onClick={onBatchSettle}>
                {sale ? "Receive multiple" : "Pay multiple"}
              </button>
            )}
            <button className="primary" onClick={onCreate}>
              <Plus size={17} /> {sale ? "New invoice" : "New purchase bill"}
            </button>
            </>
          )}
        </div>
      </div>
      <div className="mini-metrics">
        <div>
          <span>Total {sale ? "invoiced" : "billed"}</span>
          <strong>{currency(total)}</strong>
        </div>
        <div>
          <span>{sale ? "Received" : "Paid"}</span>
          <strong>{currency(total - outstanding)}</strong>
        </div>
        <div>
          <span>Outstanding</span>
          <strong>{currency(outstanding)}</strong>
        </div>
      </div>
      <section className="panel">
        <div className="list-toolbar">
          <div className="search-field">
            <Search size={17} />
            <input
              aria-label="Search invoices"
              placeholder="Search party, invoice number, status…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <span className="muted small">{filtered.length} documents</span>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>{sale ? "Customer / invoice" : "Supplier / bill"}</th>
                <th>Due date</th>
                <th>Status</th>
                <th className="right">Total</th>
                <th className="right">Outstanding</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {filtered.map((item) => (
                <tr key={item.id}>
                  <td>
                    <button
                      className="table-link"
                      onClick={() => setSelected(item)}
                    >
                      {item.party}
                    </button>
                    <small>{item.number}</small>
                  </td>
                  <td>{displayDate(item.due_date)}</td>
                  <td>
                    <Status value={item.status} />
                  </td>
                  <td className="right">{currency(item.total)}</td>
                  <td className="right strong">{currency(item.outstanding)}</td>
                  <td>
                    {canWrite && Number(item.outstanding) > 0 && (
                      <button
                        className="small-button"
                        onClick={() => onSettle(item)}
                      >
                        {sale ? "Receive" : "Pay"}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!filtered.length && (
          <Empty
            title={`No ${sale ? "invoices" : "bills"} found`}
            detail="Create a customer or supplier account first, then record your transaction."
          />
        )}
      </section>
      {selected && (
        <Modal title={selected.number} onClose={() => setSelected(null)} wide>
          <div className="print-invoice">
            <div className="invoice-brand">
              <img src="/audit-logo.png" alt="Audit" />
              <div>
                <h2>{company}</h2>
                <span>{sale ? "Sales invoice" : "Purchase record"}</span>
              </div>
            </div>
            <div className="invoice-meta">
              <div>
                <span className="muted">{sale ? "Bill to" : "Supplier"}</span>
                <h3>{selected.party}</h3>
              </div>
              <div>
                <p>{selected.number}</p>
                <p>Issued {displayDate(selected.date)}</p>
                <p>Due {displayDate(selected.due_date)}</p>
              </div>
            </div>
            <table>
              <thead>
                <tr>
                  <th>Description</th>
                  <th>Qty</th>
                  <th className="right">Rate</th>
                  <th className="right">Tax %</th>
                  <th className="right">Total</th>
                </tr>
              </thead>
              <tbody>
                {selected.items.map((item, i) => (
                  <tr key={i}>
                    <td>{item.description}</td>
                    <td>{item.quantity}</td>
                    <td className="right">{currency(item.rate)}</td>
                    <td className="right">{item.tax_rate}</td>
                    <td className="right">{currency(item.total)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="invoice-totals">
              <span>
                Subtotal<strong>{currency(selected.subtotal)}</strong>
              </span>
              <span>
                Tax<strong>{currency(selected.tax)}</strong>
              </span>
              <span className="grand-total">
                Total<strong>{currency(selected.total)}</strong>
              </span>
              <span>
                Paid<strong>{currency(selected.paid)}</strong>
              </span>
              {Number(selected.adjusted) > 0 && (
                <span>
                  Credits<strong>{currency(selected.adjusted)}</strong>
                </span>
              )}
              <span>
                Outstanding<strong>{currency(selected.outstanding)}</strong>
              </span>
            </div>
          </div>
          {selected.adjustments.length > 0 && (
            <section className="invoice-adjustment-history">
              <h3>Credit and debit notes</h3>
              {selected.adjustments.map((note) => (
                <div className="report-row" key={note.id}>
                  <span>
                    <strong>{note.number}</strong>
                    <small>
                      {displayDate(note.date)} · {note.reason}
                      {note.returned_items?.length
                        ? ` · ${note.returned_items.map((item) => `${selected.items[item.item_index]?.description || "Item"}: ${item.quantity}`).join(", ")} returned`
                        : ""}
                    </small>
                  </span>
                  <strong>{currency(note.total)}</strong>
                </div>
              ))}
            </section>
          )}
          <div className="modal-actions">
            <button className="secondary" onClick={() => window.print()}>
              <Printer size={16} /> Print / Save PDF
            </button>
            {canWrite && Number(selected.outstanding) > 0 && (
              <button
                className="secondary"
                onClick={() => {
                  const invoice = selected;
                  setSelected(null);
                  onAdjust(invoice);
                }}
              >
                {sale ? "Issue credit note" : "Issue debit note"}
              </button>
            )}
            {canWrite && Number(selected.outstanding) > 0 && selected.items.some(
              (item) => item.product_id && Number(item.returnable_quantity || 0) > 0,
            ) && (
              <button
                className="secondary"
                onClick={() => {
                  const invoice = selected;
                  setSelected(null);
                  onReturn(invoice);
                }}
              >
                {sale ? "Record stock return" : "Return goods to supplier"}
              </button>
            )}
          </div>
        </Modal>
      )}
    </>
  );
}

export function PurchaseOrders({
  orders,
  canWrite,
  onCreate,
  onChanged,
}: {
  orders: PurchaseOrder[];
  canWrite: boolean;
  onCreate: () => void;
  onChanged: () => void;
}) {
  const [converting, setConverting] = useState<PurchaseOrder | null>(null);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState("");
  async function cancel(order: PurchaseOrder) {
    const detail = order.status === "partially_billed" ? " and close its remaining quantities" : "";
    if (!window.confirm(`Cancel purchase order ${order.number}${detail}?`)) return;
    setError("");
    setBusyId(order.id);
    try {
      await post(`/purchase-orders/${order.id}/cancel`);
      onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusyId("");
    }
  }
  return (
    <>
      <section className="panel purchase-orders-panel">
        <div className="panel-heading">
          <div>
            <div className="eyebrow">SUPPLIER COMMITMENTS</div>
            <h2>Purchase orders</h2>
            <p className="muted">Bill and receive an order in one or more deliveries. Only billed quantities affect stock and the ledger.</p>
          </div>
          {canWrite && <button className="secondary" onClick={onCreate}><Plus size={16} /> New purchase order</button>}
        </div>
        <ErrorBox error={error} />
        {orders.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Supplier / order</th>
                  <th>Expected delivery</th>
                  <th>Lines</th>
                  <th>Status</th>
                  <th className="right">Total</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {orders.map((order) => (
                  <tr key={order.id}>
                    <td>
                      <strong>{order.supplier}</strong>
                      <small>{order.number} · ordered {displayDate(order.order_date)}</small>
                    </td>
                    <td>{displayDate(order.expected_date)}</td>
                    <td>{order.items.length}</td>
                    <td>
                      <Status value={order.status} />
                      {order.bills.map((bill) => <small key={bill.id}>{bill.number} · {currency(bill.total)}</small>)}
                    </td>
                    <td className="right"><strong>{currency(order.billed_total)}</strong><small>of {currency(order.total)}</small></td>
                    <td>
                      {canWrite && ["open", "partially_billed"].includes(order.status) && (
                        <div className="inventory-actions">
                          <button className="small-button" onClick={() => setConverting(order)}>Bill & receive quantities</button>
                          <button className="text-button" disabled={busyId === order.id} onClick={() => cancel(order)}>{order.status === "partially_billed" ? "Close remainder" : "Cancel"}</button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty title="No purchase orders yet" detail="Create an order for a supplier, then convert it to a bill when the goods arrive." />
        )}
      </section>
      {converting && (
        <PurchaseOrderBillModal
          order={converting}
          onClose={() => setConverting(null)}
          onSaved={() => {
            setConverting(null);
            onChanged();
          }}
        />
      )}
    </>
  );
}

function PurchaseOrderBillModal({
  order,
  onClose,
  onSaved,
}: {
  order: PurchaseOrder;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const request = useRef(requestKey());
  const [quantities, setQuantities] = useState<Record<number, string>>(
    () => Object.fromEntries(order.items.map((item) => [item.item_index, item.remaining_quantity])),
  );
  const billPreview = order.items.reduce((total, item) => {
    const subtotal = Math.round(Number(quantities[item.item_index] || 0) * Number(item.rate) * 100);
    return total + subtotal + Math.round(subtotal * Number(item.tax_rate) / 100);
  }, 0) / 100;
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const form = new FormData(event.currentTarget);
      await post(`/purchase-orders/${order.id}/bill`, {
        date: form.get("date"),
        due_date: form.get("due_date"),
        items: order.items
          .map((item) => ({ item_index: item.item_index, quantity: quantities[item.item_index] }))
          .filter((item) => Number(item.quantity) > 0),
        request_key: request.current,
      });
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal title={`Create bill from ${order.number}`} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorBox error={error} />
        <p className="muted">Enter the quantities on this delivery. Only these quantities will be billed and received; any remainder stays open on the order.</p>
        <label>
          Bill date
          <input name="date" type="date" min={order.order_date} defaultValue={today()} required />
        </label>
        <label>
          Due date
          <input name="due_date" type="date" defaultValue={today()} required />
        </label>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Order line</th><th>Ordered</th><th>Billed</th><th>Remaining</th><th>Deliver now</th></tr></thead>
            <tbody>
              {order.items.map((item) => (
                <tr key={item.item_index}>
                  <td>{item.description}<small>{currency(item.rate)} each</small></td>
                  <td>{item.quantity}</td>
                  <td>{item.billed_quantity}</td>
                  <td>{item.remaining_quantity}</td>
                  <td><input aria-label={`Quantity for ${item.description}`} type="number" min="0" max={item.remaining_quantity} step="0.001" value={quantities[item.item_index] || ""} onChange={(event) => setQuantities((current) => ({ ...current, [item.item_index]: event.target.value }))} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="report-row"><span>Estimated bill total · original order {currency(order.total)}</span><strong>{currency(billPreview)}</strong></div>
        <div className="modal-actions">
          <button type="button" className="secondary" onClick={onClose}>Back</button>
          <button className="primary" disabled={busy}>{busy ? "Posting bill…" : "Post bill & receive selected quantities"}</button>
        </div>
      </form>
    </Modal>
  );
}
