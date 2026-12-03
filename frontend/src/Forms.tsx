import { useRef, useState, type FormEvent } from "react";
import { Plus, Trash2 } from "lucide-react";
import {
  currency,
  post,
  requestKey,
  today,
  type Account,
  type CostCentre,
  type Invoice,
  type Inventory,
} from "./api";
import { ErrorBox, Modal } from "./ui";

type Props = { accounts: Account[]; onClose: () => void; onSaved: () => void };

export function AccountForm({
  onClose,
  onSaved,
  account,
}: Omit<Props, "accounts"> & { account?: Account | null }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [category, setCategory] = useState(account?.category || "general");
  const [kind, setKind] = useState(account?.kind || "asset");
  const [cashFlowCategory, setCashFlowCategory] = useState(account?.cash_flow_category || "");
  const hasActivity = Boolean(account && (Number(account.debit) || Number(account.credit)));
  const canChangeStructure = !hasActivity && account?.category !== "inventory_control";
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const values = {
        ...Object.fromEntries(new FormData(event.currentTarget)),
        kind,
        category,
        cash_flow_category: cashFlowCategory || null,
      };
      await post(account ? `/accounts/${account.id}` : "/accounts", values);
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal title={account ? "Edit account" : "Create an account"} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorBox error={error} />
        <label>
          Account name
          <input
            name="name"
            minLength={2}
            maxLength={160}
            required
            defaultValue={account?.name || ""}
            placeholder="e.g. Mehta Traders"
          />
        </label>
        <div className="form-grid">
          <label>
            Category
            <select
              value={category}
              disabled={!canChangeStructure}
              onChange={(e) => {
                setCategory(e.target.value);
                if (e.target.value === "cash" || e.target.value === "bank") {
                  setCashFlowCategory("");
                }
                setKind(
                  (
                    {
                      bank: "asset",
                      cash: "asset",
                      customer: "asset",
                      supplier: "liability",
                      capital: "equity",
                    } as Record<string, string>
                  )[e.target.value] || kind,
                );
              }}
            >
              {[
                "general",
                "bank",
                "cash",
                "customer",
                "supplier",
                "tax",
                "capital",
                ...(account?.category === "inventory_control" ? ["inventory_control"] : []),
              ].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
          <label>
            Account type
            <select value={kind} disabled={!canChangeStructure} onChange={(e) => setKind(e.target.value)}>
              {["asset", "liability", "equity", "income", "expense"].map(
                (x) => (
                  <option key={x}>{x}</option>
                ),
              )}
            </select>
          </label>
        </div>
        {category !== "cash" && category !== "bank" && (
          <label>
            Cash-flow activity
            <select value={cashFlowCategory} onChange={(e) => setCashFlowCategory(e.target.value)}>
              <option value="">Classify later</option>
              <option value="operating">Operating</option>
              <option value="investing">Investing</option>
              <option value="financing">Financing</option>
            </select>
          </label>
        )}
        <label>
          Email (optional)
          <input name="email" type="email" defaultValue={account?.email || ""} />
        </label>
        {account && hasActivity && (
          <p className="form-note">
            This account has posted entries. Its type and category are locked to preserve the existing ledger history.
          </p>
        )}
        <p className="form-note">
          Opening balances are recorded separately using a balanced opening
          voucher.
        </p>
        <div className="modal-actions">
          <button type="button" className="secondary" onClick={onClose}>
            Cancel
          </button>
          <button className="primary" disabled={busy}>
            {busy ? "Saving…" : account ? "Save changes" : "Create account"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export function VoucherForm({ accounts, costCentres, onClose, onSaved }: Props & { costCentres: CostCentre[] }) {
  const [lines, setLines] = useState([
    { id: requestKey(), account_id: "", cost_centre_id: "", debit: "", credit: "" },
    { id: requestKey(), account_id: "", cost_centre_id: "", debit: "", credit: "" },
  ]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const key = useRef(requestKey());
  const debit = lines.reduce(
    (sum, x) => sum + Math.round(Number(x.debit) * 100),
    0,
  );
  const credit = lines.reduce(
    (sum, x) => sum + Math.round(Number(x.credit) * 100),
    0,
  );
  function update(id: string, field: string, value: string) {
    setLines((prev) =>
      prev.map((x) => (x.id === id ? { ...x, [field]: value } : x)),
    );
  }
  function updateAmount(id: string, side: "debit" | "credit", value: string) {
    setLines((prev) =>
      prev.map((line) => {
        if (line.id !== id) return line;
        if (side === "debit") {
          return { ...line, debit: value, credit: Number(value) > 0 ? "" : line.credit };
        }
        return { ...line, credit: value, debit: Number(value) > 0 ? "" : line.debit };
      }),
    );
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await post("/vouchers", {
        ...Object.fromEntries(new FormData(event.currentTarget)),
        request_key: key.current,
        lines: lines.map((x) => ({
          account_id: x.account_id,
          cost_centre_id: x.cost_centre_id || null,
          debit: x.debit || "0",
          credit: x.credit || "0",
        })),
      });
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal title="New accounting entry" onClose={onClose} wide>
      <form onSubmit={submit}>
        <ErrorBox error={error} />
        <div className="form-grid">
          <label>
            Voucher type
            <select name="kind">
              {["payment", "receipt", "journal", "contra", "opening"].map(
                (x) => (
                  <option key={x}>{x}</option>
                ),
              )}
            </select>
          </label>
          <label>
            Date
            <input name="date" type="date" defaultValue={today()} required />
          </label>
        </div>
        <label>
          Description
          <input
            name="description"
            required
            minLength={3}
            maxLength={500}
            placeholder="What is this entry for?"
          />
        </label>
        <p className="form-note">Each line is either a debit or a credit. Entering one side disables the other automatically.</p>
        <div className="entry-head">
          <span>Account</span>
          {costCentres.length > 0 && <span>Cost centre</span>}
          <span>Debit (₹)</span>
          <span>Credit (₹)</span>
          <span />
        </div>
        {lines.map((line, index) => (
          <div className={`entry-line ${costCentres.length > 0 ? "has-cost-centre" : ""}`} key={line.id}>
            <select
              aria-label={`Account for line ${index + 1}`}
              required
              value={line.account_id}
              onChange={(e) => update(line.id, "account_id", e.target.value)}
            >
              <option value="">Choose account</option>
              {accounts.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name}
                </option>
              ))}
            </select>
            {costCentres.length > 0 && (
              <select
                aria-label={`Cost centre for line ${index + 1}`}
                value={line.cost_centre_id}
                onChange={(e) => update(line.id, "cost_centre_id", e.target.value)}
              >
                <option value="">No cost centre</option>
                {costCentres.map((centre) => <option key={centre.id} value={centre.id}>{centre.name}</option>)}
              </select>
            )}
            <input
              aria-label={`Debit for line ${index + 1}`}
              type="number"
              min="0"
              step="0.01"
              value={line.debit}
              onChange={(e) => updateAmount(line.id, "debit", e.target.value)}
              disabled={Number(line.credit) > 0}
              placeholder="0.00"
            />
            <input
              aria-label={`Credit for line ${index + 1}`}
              type="number"
              min="0"
              step="0.01"
              value={line.credit}
              onChange={(e) => updateAmount(line.id, "credit", e.target.value)}
              disabled={Number(line.debit) > 0}
              placeholder="0.00"
            />
            <button
              type="button"
              className="icon-button"
              aria-label={`Remove line ${index + 1}`}
              disabled={lines.length <= 2}
              onClick={() => setLines(lines.filter((x) => x.id !== line.id))}
            >
              <Trash2 size={16} />
            </button>
          </div>
        ))}
        <button
          className="text-button add-line"
          type="button"
          onClick={() =>
            setLines([
              ...lines,
              { id: requestKey(), account_id: "", cost_centre_id: "", debit: "", credit: "" },
            ])
          }
        >
          <Plus size={15} /> Add line
        </button>
        <div className="entry-total">
          <span
            className={debit === credit && debit > 0 ? "positive" : "muted"}
          >
            {debit === credit && debit > 0
              ? "✓ Entry is balanced"
              : `Difference: ${currency(Math.abs(debit - credit) / 100)}`}
          </span>
          <strong>{currency(debit / 100)}</strong>
          <strong>{currency(credit / 100)}</strong>
        </div>
        <p className="form-note">
          Posting updates your ledgers immediately. Corrections to eligible
          vouchers are made with a traceable reversal.
        </p>
        <div className="modal-actions">
          <button type="button" className="secondary" onClick={onClose}>
            Cancel
          </button>
          <button
            className="primary"
            disabled={busy || debit !== credit || debit <= 0}
          >
            {busy ? "Posting…" : "Post entry"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export function InvoiceForm({
  accounts,
  inventory,
  onClose,
  onSaved,
  kind,
  purchaseOrderMode = false,
}: Props & { kind: string; inventory: Inventory; purchaseOrderMode?: boolean }) {
  const [items, setItems] = useState([
    {
      id: requestKey(),
      description: "",
      quantity: "1",
      rate: "",
      tax_rate: "0",
      product_id: "",
      warehouse_id: "",
    },
  ]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const key = useRef(requestKey());
  const sale = kind === "sale" && !purchaseOrderMode;
  const parties = accounts.filter(
    (x) => x.category === (sale ? "customer" : "supplier"),
  );
  const subtotal = items.reduce(
    (sum, x) => sum + Math.round(Number(x.quantity) * Number(x.rate) * 100),
    0,
  );
  const tax = items.reduce(
    (sum, x) =>
      sum +
      Math.round(
        (Math.round(Number(x.quantity) * Number(x.rate) * 100) *
          Number(x.tax_rate)) /
          100,
      ),
    0,
  );
  function update(id: string, field: string, value: string) {
    setItems((prev) =>
      prev.map((x) => (x.id === id ? { ...x, [field]: value } : x)),
    );
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const form = Object.fromEntries(new FormData(event.currentTarget));
      const lines = items.map(({ id, ...x }) => ({
        ...x,
        product_id: x.product_id || null,
        warehouse_id: x.warehouse_id || null,
      }));
      if (purchaseOrderMode) {
        await post("/purchase-orders", {
          supplier_id: form.party_id,
          order_date: form.date,
          expected_date: form.due_date,
          request_key: key.current,
          items: lines,
        });
      } else {
        await post("/invoices", {
          ...form,
          kind,
          request_key: key.current,
          items: lines,
        });
      }
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal
      title={purchaseOrderMode ? "Create purchase order" : sale ? "Create sales invoice" : "Record purchase bill"}
      onClose={onClose}
      wide
    >
      <form onSubmit={submit}>
        <ErrorBox error={error} />
        <label>
          {sale ? "Customer" : "Supplier"}
          <select name="party_id" required>
            <option value="">Choose {sale ? "customer" : "supplier"}</option>
            {parties.map((x) => (
              <option key={x.id} value={x.id}>
                {x.name}
              </option>
            ))}
          </select>
        </label>
        {!parties.length && (
          <p className="form-note">
            First create a {sale ? "customer" : "supplier"} account in Accounts
            & ledgers.
          </p>
        )}
        <div className="form-grid">
          <label>
            {purchaseOrderMode ? "Order date" : sale ? "Invoice date" : "Bill date"}
            <input type="date" name="date" defaultValue={today()} required />
          </label>
          <label>
            {purchaseOrderMode ? "Expected delivery" : "Due date"}
            <input
              type="date"
              name="due_date"
              defaultValue={today()}
              required
            />
          </label>
        </div>
        <div className="item-head">
          <span>Description</span>
          <span>Stock item</span>
          <span>Warehouse</span>
          <span>Qty</span>
          <span>Rate (₹)</span>
          <span>Tax %</span>
          <span />
        </div>
        {items.map((item, index) => (
          <div className="item-line" key={item.id}>
            <input
              aria-label={`Item ${index + 1} description`}
              required
              maxLength={200}
              placeholder="Product or service"
              value={item.description}
              onChange={(e) => update(item.id, "description", e.target.value)}
            />
            <select
              aria-label={`Item ${index + 1} stock product`}
              value={item.product_id}
              onChange={(e) => {
                const selected = inventory.products.find(
                  (p) => p.id === e.target.value,
                );
                setItems((prev) =>
                  prev.map((x) =>
                    x.id === item.id
                      ? {
                          ...x,
                          product_id: e.target.value,
                          description: selected
                            ? `${selected.name}${selected.variant ? ` · ${selected.variant}` : ""}`
                            : x.description,
                          rate: sale
                            ? selected?.selling_price || x.rate
                            : x.rate,
                        }
                      : x,
                  ),
                );
              }}
            >
              <option value="">Service / untracked</option>
              {inventory.products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.sku} · {p.name}{p.variant ? ` · ${p.variant}` : ""} ({p.quantity})
                </option>
              ))}
            </select>
            <select
              aria-label={`Item ${index + 1} warehouse`}
              value={item.warehouse_id}
              disabled={!item.product_id}
              onChange={(e) => update(item.id, "warehouse_id", e.target.value)}
            >
              <option value="">Choose warehouse</option>
              {inventory.warehouses.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </select>
            <input
              aria-label={`Item ${index + 1} quantity`}
              required
              type="number"
              min="0.001"
              step="0.001"
              value={item.quantity}
              onChange={(e) => update(item.id, "quantity", e.target.value)}
            />
            <input
              aria-label={`Item ${index + 1} rate`}
              required
              type="number"
              min="0"
              step="0.01"
              value={item.rate}
              onChange={(e) => update(item.id, "rate", e.target.value)}
            />
            <input
              aria-label={`Item ${index + 1} tax rate`}
              required
              type="number"
              min="0"
              max="100"
              step="0.01"
              value={item.tax_rate}
              onChange={(e) => update(item.id, "tax_rate", e.target.value)}
            />
            <button
              type="button"
              className="icon-button"
              aria-label={`Remove item ${index + 1}`}
              disabled={items.length === 1}
              onClick={() => setItems(items.filter((x) => x.id !== item.id))}
            >
              <Trash2 size={15} />
            </button>
          </div>
        ))}
        <button
          type="button"
          className="text-button add-line"
          onClick={() =>
            setItems([
              ...items,
              {
                id: requestKey(),
                description: "",
                quantity: "1",
                rate: "",
                tax_rate: "0",
                product_id: "",
                warehouse_id: "",
              },
            ])
          }
        >
          <Plus size={15} /> Add item
        </button>
        <div className="invoice-totals">
          <span>
            Subtotal <strong>{currency(subtotal / 100)}</strong>
          </span>
          <span>
            Tax <strong>{currency(tax / 100)}</strong>
          </span>
          <span className="grand-total">
            Total <strong>{currency((subtotal + tax) / 100)}</strong>
          </span>
        </div>
        <p className="form-note">
          {purchaseOrderMode
            ? "Saving an order does not post to the books or change stock. Converting it to a purchase bill records the payable and tracked stock together."
            : "Tax uses the rate entered for each line. This is not a statutory GST invoice or filing."}
        </p>
        <div className="modal-actions">
          <button type="button" className="secondary" onClick={onClose}>
            Cancel
          </button>
          <button className="primary" disabled={busy}>
            {busy
              ? purchaseOrderMode ? "Saving…" : "Posting…"
              : purchaseOrderMode ? "Save purchase order" : sale ? "Post invoice" : "Post purchase bill"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export function SettlementForm({
  invoice,
  accounts,
  onClose,
  onSaved,
}: Props & { invoice: Invoice }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const key = useRef(requestKey());
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await post(`/invoices/${invoice.id}/settle`, {
        ...Object.fromEntries(new FormData(event.currentTarget)),
        request_key: key.current,
      });
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal
      title={
        invoice.kind === "sale"
          ? "Record money received"
          : "Record supplier payment"
      }
      onClose={onClose}
    >
      <form onSubmit={submit}>
        <ErrorBox error={error} />
        <div className="summary-box">
          <strong>{invoice.party}</strong>
          <span>{invoice.number}</span>
          <span>Outstanding: {currency(invoice.outstanding)}</span>
        </div>
        <label>
          Bank or cash account
          <select name="account_id" required>
            <option value="">Choose account</option>
            {accounts
              .filter((x) => ["bank", "cash"].includes(x.category))
              .map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name}
                </option>
              ))}
          </select>
        </label>
        <div className="form-grid">
          <label>
            Amount (₹)
            <input
              name="amount"
              type="number"
              min="0.01"
              max={invoice.outstanding}
              step="0.01"
              defaultValue={invoice.outstanding}
              required
            />
          </label>
          <label>
            Date
            <input
              name="date"
              type="date"
              defaultValue={today()}
              min={invoice.date}
              required
            />
          </label>
        </div>
        <div className="modal-actions">
          <button type="button" className="secondary" onClick={onClose}>
            Cancel
          </button>
          <button className="primary" disabled={busy}>
            {busy ? "Posting…" : "Post payment"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export function BatchSettlementForm({
  accounts,
  invoices,
  kind,
  onClose,
  onSaved,
}: {
  accounts: Account[];
  invoices: Invoice[];
  kind: string;
  onClose: () => void;
  onSaved: () => void;
}) {
  const available = invoices.filter(
    (x) => x.kind === kind && Number(x.outstanding) > 0,
  );
  const parties = [...new Map(available.map((x) => [x.party_id, x.party])).entries()];
  const [partyId, setPartyId] = useState(parties[0]?.[0] || "");
  const [allocations, setAllocations] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const key = useRef(requestKey());
  const partyInvoices = available.filter((x) => x.party_id === partyId);
  const selected = partyInvoices.filter((x) => allocations[x.id]);
  const total = selected.reduce(
    (sum, x) => sum + Number(allocations[x.id] || 0),
    0,
  );

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (!selected.length) {
      setError("Select at least one invoice to allocate this payment.");
      return;
    }
    setBusy(true);
    try {
      const form = Object.fromEntries(new FormData(event.currentTarget));
      await post("/settlements/batch", {
        ...form,
        party_id: partyId,
        request_key: key.current,
        allocations: selected.map((invoice) => ({
          invoice_id: invoice.id,
          amount: allocations[invoice.id],
        })),
      });
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      title={kind === "sale" ? "Receive against multiple invoices" : "Pay multiple bills"}
      onClose={onClose}
      wide
    >
      <form onSubmit={submit}>
        <ErrorBox error={error} />
        <div className="form-grid">
          <label>
            {kind === "sale" ? "Customer" : "Supplier"}
            <select
              value={partyId}
              onChange={(event) => {
                setPartyId(event.target.value);
                setAllocations({});
              }}
              required
            >
              {parties.map(([id, name]) => (
                <option value={id} key={id}>{name}</option>
              ))}
            </select>
          </label>
          <label>
            Bank or cash account
            <select name="account_id" required>
              <option value="">Choose account</option>
              {accounts.filter((x) => ["bank", "cash"].includes(x.category)).map((x) => (
                <option key={x.id} value={x.id}>{x.name}</option>
              ))}
            </select>
          </label>
        </div>
        <label>
          Payment date
          <input name="date" type="date" defaultValue={today()} required />
        </label>
        <div className="batch-invoice-list">
          {partyInvoices.map((invoice) => {
            const checked = Boolean(allocations[invoice.id]);
            return (
              <div className="batch-invoice-row" key={invoice.id}>
                <label className="batch-invoice-check">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={(event) =>
                      setAllocations((current) => {
                        const next = { ...current };
                        if (event.target.checked) next[invoice.id] = invoice.outstanding;
                        else delete next[invoice.id];
                        return next;
                      })
                    }
                  />
                  <span>
                    <strong>{invoice.number}</strong>
                    <small>Due {invoice.due_date} · outstanding {currency(invoice.outstanding)}</small>
                  </span>
                </label>
                <label className="batch-allocation">
                  Allocate ₹
                  <input
                    type="number"
                    min="0.01"
                    max={invoice.outstanding}
                    step="0.01"
                    disabled={!checked}
                    value={allocations[invoice.id] || ""}
                    onChange={(event) =>
                      setAllocations((current) => ({ ...current, [invoice.id]: event.target.value }))
                    }
                  />
                </label>
              </div>
            );
          })}
        </div>
        <div className="summary-box">
          <strong>Payment total · {currency(total)}</strong>
          <span>{selected.length} invoice{selected.length === 1 ? "" : "s"} selected</span>
        </div>
        <div className="modal-actions">
          <button type="button" className="secondary" onClick={onClose}>Cancel</button>
          <button className="primary" disabled={busy || !partyInvoices.length}>
            {busy ? "Posting…" : kind === "sale" ? "Record receipt" : "Record payment"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export function InvoiceAdjustmentForm({
  invoice,
  onClose,
  onSaved,
}: {
  invoice: Invoice;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [subtotal, setSubtotal] = useState("0");
  const [tax, setTax] = useState("0");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const key = useRef(requestKey());
  const total = Number(subtotal || 0) + Number(tax || 0);
  const sale = invoice.kind === "sale";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await post(`/invoices/${invoice.id}/adjustments`, {
        ...Object.fromEntries(new FormData(event.currentTarget)),
        invoice_id: invoice.id,
        request_key: key.current,
      });
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      title={sale ? "Issue customer credit note" : "Issue supplier debit note"}
      onClose={onClose}
    >
      <form onSubmit={submit}>
        <ErrorBox error={error} />
        <div className="summary-box">
          <strong>{invoice.party}</strong>
          <span>{invoice.number} · outstanding {currency(invoice.outstanding)}</span>
        </div>
        <label>
          Reason
          <input name="reason" minLength={3} maxLength={500} required placeholder="Returned items or price adjustment" />
        </label>
        <div className="form-grid">
          <label>
            Adjustment subtotal (₹)
            <input
              name="subtotal"
              type="number"
              min="0"
              max={invoice.subtotal}
              step="0.01"
              value={subtotal}
              onChange={(event) => setSubtotal(event.target.value)}
              required
            />
          </label>
          <label>
            Tax adjustment (₹)
            <input
              name="tax"
              type="number"
              min="0"
              max={invoice.tax}
              step="0.01"
              value={tax}
              onChange={(event) => setTax(event.target.value)}
              required
            />
          </label>
        </div>
        <label>
          Adjustment date
          <input name="date" type="date" min={invoice.date} defaultValue={today()} required />
        </label>
        <div className="summary-box">
          <strong>Note total · {currency(total)}</strong>
          <span>
            This note adjusts the invoice value only. Use Record stock return to restore tracked goods to inventory.
          </span>
        </div>
        <p className="form-note">
          This uses the invoice’s configured tax amounts for internal books. It does not prepare a statutory GST return or filing document.
        </p>
        <div className="modal-actions">
          <button type="button" className="secondary" onClick={onClose}>Cancel</button>
          <button className="primary" disabled={busy || total <= 0}>
            {busy ? "Posting…" : sale ? "Post credit note" : "Post debit note"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export function InvoiceReturnForm({
  invoice,
  onClose,
  onSaved,
}: {
  invoice: Invoice;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [quantities, setQuantities] = useState<Record<number, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const key = useRef(requestKey());
  const lines = invoice.items
    .map((item, item_index) => ({ ...item, item_index }))
    .filter((item) => item.product_id && item.warehouse_id);
  const selected = lines.filter((item) => Number(quantities[item.item_index]) > 0);
  const sale = invoice.kind === "sale";
  const round = (value: number) => Math.round((value + Number.EPSILON) * 100) / 100;
  const totals = selected.reduce(
    (sum, item) => {
      const quantity = Number(quantities[item.item_index]);
      const remainingInvoice = Number(item.quantity) - Number(item.returned_quantity || 0);
      const subtotal = quantity === remainingInvoice
        ? Number(item.subtotal || item.total) - Number(item.returned_subtotal || 0)
        : round(Number(item.rate) * quantity);
      const tax = quantity === remainingInvoice
        ? Number(item.total) - Number(item.subtotal || item.total) - Number(item.returned_tax || 0)
        : round(subtotal * Number(item.tax_rate) / 100);
      return { subtotal: sum.subtotal + subtotal, tax: sum.tax + tax };
    },
    { subtotal: 0, tax: 0 },
  );
  const stockCost = sale
    ? 0
    : selected.reduce((sum, item) => {
        const quantity = Number(quantities[item.item_index]);
        const available = Number(item.returnable_quantity || 0);
        const fullCost = Number(item.returnable_cost_value || 0);
        return sum + (quantity === available ? fullCost : round(fullCost * quantity / available));
      }, 0);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const form = new FormData(event.currentTarget);
      const route = sale ? "returns" : "purchase-returns";
      await post(`/invoices/${invoice.id}/${route}`, {
        invoice_id: invoice.id,
        date: form.get("date"),
        reason: form.get("reason"),
        request_key: key.current,
        items: selected.map((item) => ({
          item_index: item.item_index,
          quantity: quantities[item.item_index],
        })),
      });
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal title={sale ? "Record sales return" : "Record supplier return"} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorBox error={error} />
        <div className="summary-box">
          <strong>{invoice.party}</strong>
          <span>{invoice.number} · outstanding {currency(invoice.outstanding)}</span>
        </div>
        <label>
          Return date
          <input name="date" type="date" min={invoice.date} defaultValue={today()} required />
        </label>
        <label>
          Reason
          <input name="reason" minLength={3} maxLength={500} placeholder={sale ? "Damaged goods or customer return" : "Damaged goods returned to supplier"} required />
        </label>
        <div className="form-lines">
          {lines.map((item) => {
            const available = Number(item.returnable_quantity || 0);
            return (
              <label className="return-line" key={item.item_index}>
                <span>
                  {item.description}
                  <small>{available} of {item.quantity} available to return · {currency(item.rate)} each</small>
                </span>
                <input
                  aria-label={`Return quantity for ${item.description}`}
                  type="number"
                  min="0"
                  max={available}
                  step="0.001"
                  value={quantities[item.item_index] || ""}
                  onChange={(event) => setQuantities((current) => ({
                    ...current,
                    [item.item_index]: event.target.value,
                  }))}
                />
              </label>
            );
          })}
        </div>
        <div className="summary-box">
          <strong>{sale ? "Credit note" : "Debit note"} · {currency(totals.subtotal + totals.tax)}</strong>
          <span>
            Subtotal {currency(totals.subtotal)} · tax {currency(totals.tax)}. {sale
              ? "Returned units are restored to the invoice warehouse at their recorded cost."
              : `Estimated stock value removed ${currency(stockCost)} at current weighted-average cost. Any difference is recorded in Purchase Returns.`}
          </span>
        </div>
        <p className="form-note">
          The return amount must fit within the invoice’s unpaid balance. If it has been fully paid, reverse the related settlement before recording this return.
        </p>
        <div className="modal-actions">
          <button type="button" className="secondary" onClick={onClose}>Cancel</button>
          <button className="primary" disabled={busy || selected.length === 0 || totals.subtotal + totals.tax <= 0}>
            {busy ? "Posting…" : sale ? "Post sales return" : "Post supplier return"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
