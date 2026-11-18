import { useEffect, useState, type FormEvent } from "react";
import {
  ArrowRightLeft,
  Boxes,
  Download,
  Plus,
  Search,
  SlidersHorizontal,
} from "lucide-react";
import {
  currency,
  api,
  displayDate,
  post,
  requestKey,
  today,
  type Inventory,
  type StockLedgerEntry,
  type StockProduct,
} from "./api";
import { Empty, ErrorBox, Modal, Status } from "./ui";

export default function InventoryPage({
  data,
  canWrite,
  onChanged,
}: {
  data: Inventory;
  canWrite: boolean;
  onChanged: () => void;
}) {
  const [modal, setModal] = useState("");
  const [selected, setSelected] = useState<StockProduct | null>(null);
  const [editingProduct, setEditingProduct] = useState<StockProduct | null>(null);
  const [search, setSearch] = useState("");
  const rows = data.products.filter((x) =>
    `${x.name} ${x.variant} ${x.sku}`.toLowerCase().includes(search.toLowerCase()),
  );
  const reorderRows = data.products.filter((item) => item.low_stock);
  function downloadReorderList() {
    const quote = (value: string) => `"${value.replaceAll('"', '""')}"`;
    const content = [
      ["SKU", "Product", "Variant", "Available", "Reorder level", "Target stock", "Suggested order", "Unit", "Estimated cost"].map(quote).join(","),
      ...reorderRows.map((item) => {
        const order = Number(item.suggested_order);
        const unitCost = Number(item.quantity) > 0 ? Number(item.value) / Number(item.quantity) : null;
        const estimate = unitCost === null ? "" : (unitCost * order).toFixed(2);
        return [item.sku, item.name, item.variant, item.quantity, item.reorder_level, item.target_stock, item.suggested_order, item.unit, estimate].map((value) => quote(String(value))).join(",");
      }),
    ].join("\n");
    const url = URL.createObjectURL(new Blob([content], { type: "text/csv" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "audit-reorder-suggestions.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">PRODUCTS, STOCK & COST</div>
          <h1>Inventory</h1>
          <p className="muted">
            Track quantities and weighted average cost across warehouses.
          </p>
        </div>
        {canWrite && (
          <div className="inventory-actions">
            <button className="secondary" onClick={() => setModal("warehouse")}>
              Add warehouse
            </button>
            <button className="primary" onClick={() => setModal("product")}>
              <Plus size={16} /> New product
            </button>
            <button className="secondary" onClick={() => setModal("movement")}>
              <SlidersHorizontal size={16} /> Stock movement
            </button>
          </div>
        )}
      </div>
      <div className="mini-metrics">
        <div>
          <span>Inventory value</span>
          <strong>{currency(data.total_value)}</strong>
        </div>
        <div>
          <span>Products</span>
          <strong>{data.products.length}</strong>
        </div>
        <div>
          <span>At or below reorder level</span>
          <strong>{data.low_stock_count}</strong>
        </div>
      </div>
      <section className="panel">
        <div className="list-toolbar">
          <div className="search-field">
            <Search size={17} />
            <input
              aria-label="Search products"
              placeholder="Search product or SKU…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <span className="muted small">
            {rows.length} products · {data.warehouses.length} warehouses
          </span>
        </div>
        {rows.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Product</th>
                  <th>Stock</th>
                  <th>Average cost</th>
                  <th>Stock value</th>
                  <th>Reorder</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <button
                        className="table-link"
                        onClick={() => setSelected(item)}
                      >
                        {item.name}
                      </button>
                      <small>
                        {item.sku} · {item.variant ? `${item.variant} · ` : ""}{item.unit}
                      </small>
                    </td>
                    <td className="strong">
                      {item.quantity} {item.unit}
                    </td>
                    <td>
                      {item.quantity === "0.000"
                        ? currency(0)
                        : currency(Number(item.value) / Number(item.quantity))}
                    </td>
                    <td className="strong">{currency(item.value)}</td>
                    <td>
                      <Status value={item.low_stock ? "Reorder" : "In stock"} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty
            title="No products yet"
            detail="Add a product and warehouse, then record opening stock to start tracking inventory."
          >
            <Boxes size={24} />
          </Empty>
        )}
      </section>
      <section className="panel reorder-panel">
        <div className="panel-heading">
          <div>
            <div className="eyebrow">PURCHASING</div>
            <h2>Reorder suggestions</h2>
            <p className="muted">Suggested quantities bring low stock back to each product’s target level.</p>
          </div>
          <button className="secondary" onClick={downloadReorderList} disabled={!reorderRows.length}>
            <Download size={16} /> Export CSV
          </button>
        </div>
        {reorderRows.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Product</th>
                  <th>Available</th>
                  <th>Target stock</th>
                  <th>Suggested order</th>
                  <th>Estimated cost</th>
                  {canWrite && <th></th>}
                </tr>
              </thead>
              <tbody>
                {reorderRows.map((item) => {
                  const quantity = Number(item.suggested_order);
                  const averageCost = Number(item.quantity) > 0 ? Number(item.value) / Number(item.quantity) : null;
                  return (
                    <tr key={item.id}>
                      <td><strong>{item.name}</strong><small>{item.sku}{item.variant ? ` · ${item.variant}` : ""}</small></td>
                      <td>{item.quantity} {item.unit}</td>
                      <td>{item.target_stock} {item.unit}</td>
                      <td className="strong">
                        {quantity > 0 ? `${item.suggested_order} ${item.unit}` : <span className="muted">Set target stock</span>}
                      </td>
                      <td>{averageCost === null || quantity <= 0 ? "—" : currency(averageCost * quantity)}</td>
                      {canWrite && <td><button className="table-link" onClick={() => { setEditingProduct(item); setModal("edit-product"); }}>Configure</button></td>}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted">No products are at or below their reorder level.</p>
        )}
      </section>
      {modal && (
        <InventoryModal
          mode={modal}
          data={data}
          product={editingProduct}
          onClose={() => {
            setModal("");
            setEditingProduct(null);
          }}
          onSaved={() => {
            setModal("");
            setEditingProduct(null);
            onChanged();
          }}
        />
      )}
      {selected && (
        <ProductDetails
          item={selected}
          data={data}
          canWrite={canWrite}
          onClose={() => setSelected(null)}
          onEdit={() => {
            setEditingProduct(selected);
            setSelected(null);
            setModal("edit-product");
          }}
          onMovement={() => {
            setSelected(null);
            setModal("movement");
          }}
        />
      )}
    </>
  );
}

function ProductDetails({
  item,
  data,
  canWrite,
  onClose,
  onEdit,
  onMovement,
}: {
  item: StockProduct;
  data: Inventory;
  canWrite: boolean;
  onClose: () => void;
  onEdit: () => void;
  onMovement: () => void;
}) {
  const [entries, setEntries] = useState<StockLedgerEntry[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    api<StockLedgerEntry[]>(`/inventory/products/${item.id}/ledger`)
      .then(setEntries)
      .catch((e) => setError((e as Error).message));
  }, [item.id]);
  return (
    <Modal title={`${item.name}${item.variant ? ` · ${item.variant}` : ""} · ${item.sku}`} onClose={onClose} wide>
      <div className="summary-box">
        <strong>
          {item.quantity} {item.unit} · {currency(item.value)} total value
        </strong>
        <span>
          Weighted average cost is recalculated as stock arrives. Sales reduce
          inventory at the current cost.
        </span>
      </div>
      {item.positions.map((p) => (
        <div className="report-row" key={p.warehouse_id}>
          <span>
            {data.warehouses.find((w) => w.id === p.warehouse_id)?.name ||
              "Warehouse"} · {p.quantity} {item.unit}
          </span>
          <strong>
            {currency(p.value)} · {currency(p.average_cost)}/unit
          </strong>
        </div>
      ))}
      <h3 className="section-title">Recent stock movements</h3>
      <ErrorBox error={error} />
      {entries.length ? (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Movement</th>
                <th>Warehouse</th>
                <th>Quantity</th>
                <th>Stock after</th>
                <th>Value after</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => (
                <tr key={entry.id}>
                  <td>{displayDate(entry.date)}</td>
                  <td>
                    {entry.kind}
                    <small>{entry.description}</small>
                  </td>
                  <td>{entry.warehouse}</td>
                  <td>{entry.quantity} {item.unit}</td>
                  <td>{entry.balance_quantity} {item.unit}</td>
                  <td>{currency(entry.balance_value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : !error ? (
        <p className="muted">No stock movements recorded yet.</p>
      ) : null}
      <div className="modal-actions">
        <button className="secondary" onClick={onClose}>Close</button>
        {canWrite && (
          <>
            <button className="secondary" onClick={onEdit}>Edit product</button>
            <button className="primary" onClick={onMovement}>
              <ArrowRightLeft size={16} /> Record movement
            </button>
          </>
        )}
      </div>
    </Modal>
  );
}

function InventoryModal({
  mode,
  data,
  product,
  onClose,
  onSaved,
}: {
  mode: string;
  data: Inventory;
  product?: StockProduct | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [kind, setKind] = useState(mode === "movement" ? "opening" : "opening");
  const isProduct = mode === "product" || mode === "edit-product";
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const f = Object.fromEntries(new FormData(e.currentTarget));
    try {
      if (mode === "product") await post("/inventory/products", f);
      else if (mode === "edit-product" && product)
        await post(`/inventory/products/${product.id}`, {
          ...f,
          unit: product.unit_locked ? product.unit : f.unit,
        });
      else if (mode === "warehouse") await post("/inventory/warehouses", f);
      else
        await post("/inventory/movements", {
          ...f,
          kind,
          request_key: requestKey(),
          unit_cost: f.unit_cost || "0",
          destination_id: f.destination_id || null,
        });
      onSaved();
    } catch (x) {
      setError((x as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const title =
    isProduct
      ? mode === "edit-product" ? "Edit product" : "Create product"
      : mode === "warehouse"
        ? "Create warehouse"
        : "Record stock movement";
  return (
    <Modal title={title} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorBox error={error} />
        {isProduct ? (
          <>
            <label>
              SKU
              <input name="sku" required maxLength={50} defaultValue={product?.sku || ""} />
            </label>
            <label>
              Product name
              <input name="name" required minLength={2} defaultValue={product?.name || ""} />
            </label>
            <label>
              Variant details
              <input
                name="variant"
                maxLength={100}
                defaultValue={product?.variant || ""}
                placeholder="Blue · Large"
              />
              <small className="muted">Give each size or color its own SKU so stock is tracked separately.</small>
            </label>
            <div className="form-grid">
              <label>
                Unit
                <input
                  name="unit"
                  defaultValue={product?.unit || "pcs"}
                  required
                  disabled={product?.unit_locked}
                />
              </label>
              <label>
                Reorder level
                <input
                  name="reorder_level"
                  type="number"
                  min="0"
                  step="0.001"
                  defaultValue={product?.reorder_level || "0"}
                />
              </label>
              <label>
                Target stock
                <input
                  name="target_stock"
                  type="number"
                  min="0"
                  step="0.001"
                  defaultValue={product?.target_stock || product?.reorder_level || "0"}
                />
              </label>
            </div>
            <label>
              Selling price (₹)
              <input
                name="selling_price"
                type="number"
                min="0"
                step="0.01"
                defaultValue={product?.selling_price || "0"}
              />
            </label>
            {product?.unit_locked && (
              <p className="form-note">
                Unit is locked because this product has stock movement history.
              </p>
            )}
          </>
        ) : mode === "warehouse" ? (
          <label>
            Warehouse name
            <input name="name" required minLength={2} />
          </label>
        ) : (
          <>
            <label>
              Movement type
              <select value={kind} onChange={(e) => setKind(e.target.value)}>
                {[
                  ["opening", "Opening stock"],
                  ["adjustment_in", "Stock increase"],
                  ["adjustment_out", "Stock decrease"],
                  ["transfer", "Warehouse transfer"],
                ].map(([v, l]) => (
                  <option value={v} key={v}>
                    {l}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Product
              <select name="product_id" required>
                <option value="">Choose product</option>
                {data.products.map((p) => (
                  <option key={p.id} value={p.id}>
                  {p.sku} · {p.name}{p.variant ? ` · ${p.variant}` : ""}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Source warehouse
              <select name="warehouse_id" required>
                <option value="">Choose warehouse</option>
                {data.warehouses.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name}
                  </option>
                ))}
              </select>
            </label>
            {kind === "transfer" && (
              <label>
                Destination warehouse
                <select name="destination_id" required>
                  <option value="">Choose destination</option>
                  {data.warehouses.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <div className="form-grid">
              <label>
                Quantity
                <input
                  name="quantity"
                  type="number"
                  min="0.001"
                  step="0.001"
                  required
                />
              </label>
              {["opening", "adjustment_in"].includes(kind) && (
                <label>
                  Unit cost (₹)
                  <input
                    name="unit_cost"
                    type="number"
                    min="0.01"
                    step="0.01"
                    required
                  />
                </label>
              )}
            </div>
            <label>
              Date
              <input name="date" type="date" defaultValue={today()} required />
            </label>
            <label>
              Description
              <input
                name="description"
                minLength={3}
                maxLength={500}
                required
                placeholder="Reason for this movement"
              />
            </label>
            <p className="form-note">
              Opening stock posts against Capital. Adjustments update
              accounting. Transfers preserve total value.
            </p>
          </>
        )}
        <div className="modal-actions">
          <button type="button" className="secondary" onClick={onClose}>
            Cancel
          </button>
          <button className="primary" disabled={busy}>
            {busy ? "Saving…" : mode === "movement" ? "Post movement" : title}
          </button>
        </div>
      </form>
    </Modal>
  );
}
