import { useRef, useState, type FormEvent } from "react";
import { Plus, Trash2 } from "lucide-react";
import {
  currency,
  post,
  requestKey,
  today,
  type Account,
  type Invoice,
  type Inventory,
} from "./api";
import { ErrorBox, Modal } from "./ui";

type Props = { accounts: Account[]; onClose: () => void; onSaved: () => void };

export function AccountForm({ onClose, onSaved }: Omit<Props, "accounts">) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [category, setCategory] = useState("general");
  const [kind, setKind] = useState("asset");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await post("/accounts", {
        ...Object.fromEntries(new FormData(event.currentTarget)),
        kind,
        category,
      });
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal title="Create an account" onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorBox error={error} />
        <label>
          Account name
          <input
            name="name"
            minLength={2}
            maxLength={160}
            required
            placeholder="e.g. Mehta Traders"
          />
        </label>
        <div className="form-grid">
          <label>
            Category
            <select
              value={category}
              onChange={(e) => {
                setCategory(e.target.value);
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
              ].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
          <label>
            Account type
            <select value={kind} onChange={(e) => setKind(e.target.value)}>
              {["asset", "liability", "equity", "income", "expense"].map(
                (x) => (
                  <option key={x}>{x}</option>
                ),
              )}
            </select>
          </label>
        </div>
        <label>
          Email (optional)
          <input name="email" type="email" />
        </label>
        <p className="form-note">
          Opening balances are recorded separately using a balanced opening
          voucher.
        </p>
        <div className="modal-actions">
          <button type="button" className="secondary" onClick={onClose}>
            Cancel
          </button>
          <button className="primary" disabled={busy}>
            {busy ? "Saving…" : "Create account"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export function VoucherForm({ accounts, onClose, onSaved }: Props) {
  const [lines, setLines] = useState([
    { id: requestKey(), account_id: "", debit: "", credit: "" },
    { id: requestKey(), account_id: "", debit: "", credit: "" },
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
        <div className="entry-head">
          <span>Account</span>
          <span>Debit (₹)</span>
          <span>Credit (₹)</span>
          <span />
        </div>
        {lines.map((line, index) => (
          <div className="entry-line" key={line.id}>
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
            <input
              aria-label={`Debit for line ${index + 1}`}
              type="number"
              min="0"
              step="0.01"
              value={line.debit}
              onChange={(e) => update(line.id, "debit", e.target.value)}
              placeholder="0.00"
            />
            <input
              aria-label={`Credit for line ${index + 1}`}
              type="number"
              min="0"
              step="0.01"
              value={line.credit}
              onChange={(e) => update(line.id, "credit", e.target.value)}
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
              { id: requestKey(), account_id: "", debit: "", credit: "" },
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
}: Props & { kind: string; inventory: Inventory }) {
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
  const sale = kind === "sale";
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
      await post("/invoices", {
        ...Object.fromEntries(new FormData(event.currentTarget)),
        kind,
        request_key: key.current,
        items: items.map(({ id, ...x }) => ({
          ...x,
          product_id: x.product_id || null,
          warehouse_id: x.warehouse_id || null,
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
      title={sale ? "Create sales invoice" : "Record purchase bill"}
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
            Invoice date
            <input type="date" name="date" defaultValue={today()} required />
          </label>
          <label>
            Due date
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
                          description: selected?.name || x.description,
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
                  {p.sku} · {p.name} ({p.quantity})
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
          Tax is calculated from the rates you enter. This release does not
          generate statutory GST filings or track stock valuation.
        </p>
        <div className="modal-actions">
          <button type="button" className="secondary" onClick={onClose}>
            Cancel
          </button>
          <button className="primary" disabled={busy}>
            {busy ? "Posting…" : sale ? "Post invoice" : "Post purchase bill"}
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
