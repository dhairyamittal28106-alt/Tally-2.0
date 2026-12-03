import { useCallback, useEffect, useState } from "react";
import {
  BookOpen,
  ChevronDown,
  CircleHelp,
  FileClock,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  Plus,
  Settings as SettingsIcon,
  ShoppingBag,
  X,
  ChartNoAxesCombined,
  Building2,
  Boxes,
  Landmark,
} from "lucide-react";
import {
  api,
  post,
  type Account,
  type CostCentre,
  type Dashboard,
  type Identity,
  type Invoice,
  type PurchaseOrder,
  type Voucher,
  type Inventory,
} from "./api";
import Auth from "./Auth";
import Overview from "./Overview";
import Assistant from "./Assistant";
import { Accounts, Invoices, PurchaseOrders, Vouchers } from "./Records";
import Reports from "./Reports";
import Settings, { Activity } from "./Settings";
import {
  AccountForm,
  BatchSettlementForm,
  InvoiceAdjustmentForm,
  InvoiceReturnForm,
  InvoiceForm,
  SettlementForm,
  VoucherForm,
} from "./Forms";
import { ErrorBox, Loading, Modal } from "./ui";
import InventoryPage from "./Inventory";
import ReconciliationPage from "./Reconciliation";

const navigation = [
  { name: "Overview", icon: LayoutDashboard },
  { name: "Accounts & ledgers", icon: BookOpen },
  { name: "Vouchers", icon: FileText },
  { name: "Sales", icon: ShoppingBag },
  { name: "Purchases", icon: Building2 },
  { name: "Inventory", icon: Boxes },
  { name: "Bank reconciliation", icon: Landmark },
  { name: "Reports", icon: ChartNoAxesCombined },
];

export default function App() {
  const [identity, setIdentity] = useState<Identity | null>(null);
  const [initializing, setInitializing] = useState(true);
  const [page, setPage] = useState("Overview");
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [costCentres, setCostCentres] = useState<CostCentre[]>([]);
  const [editingAccount, setEditingAccount] = useState<Account | null>(null);
  const [vouchers, setVouchers] = useState<Voucher[]>([]);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [purchaseOrders, setPurchaseOrders] = useState<PurchaseOrder[]>([]);
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [inventory, setInventory] = useState<Inventory>({
    products: [],
    warehouses: [],
    total_value: "0",
    low_stock_count: 0,
  });
  const [error, setError] = useState("");
  const [assistant, setAssistant] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [modal, setModal] = useState("");
  const [settlement, setSettlement] = useState<Invoice | null>(null);
  const [adjustment, setAdjustment] = useState<Invoice | null>(null);
  const [salesReturn, setSalesReturn] = useState<Invoice | null>(null);
  const [batchKind, setBatchKind] = useState<string | null>(null);
  const [revision, setRevision] = useState(0);
  const [mobileNav, setMobileNav] = useState(false);
  const [toast, setToast] = useState("");
  useEffect(() => {
    api<Identity>("/me")
      .then(setIdentity)
      .catch((e) => {
        if (e.status !== 401) setError(e.message);
      })
      .finally(() => setInitializing(false));
  }, []);
  const refresh = useCallback(async () => {
    if (!identity) return;
    setError("");
    try {
      const [a, v, i, d, me, stock, orders, centres] = await Promise.all([
        api<Account[]>("/accounts"),
        api<Voucher[]>("/vouchers"),
        api<Invoice[]>("/invoices"),
        api<Dashboard>("/dashboard"),
        api<Identity>("/me"),
        api<Inventory>("/inventory"),
        api<PurchaseOrder[]>("/purchase-orders"),
        api<CostCentre[]>("/cost-centres"),
      ]);
      setAccounts(a);
      setVouchers(v);
      setInvoices(i);
      setDashboard(d);
      setIdentity(me);
      setInventory(stock);
      setPurchaseOrders(orders);
      setCostCentres(centres);
    } catch (e) {
      setError((e as Error).message);
      if ((e as { status: number }).status === 401) setIdentity(null);
    }
  }, [identity?.user.id]);
  useEffect(() => {
    refresh();
  }, [refresh, revision]);
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(""), 4500);
    return () => clearTimeout(timer);
  }, [toast]);
  const changed = () => setRevision((x) => x + 1);
  const saved = (message = "Saved to your books.") => {
    setModal("");
    setEditingAccount(null);
    setSettlement(null);
    changed();
    setToast(message);
  };
  const ask = (text = "") => {
    setPrompt(text);
    setAssistant(true);
  };
  const navigate = (name: string) => {
    setPage(name);
    setMobileNav(false);
  };
  async function logout() {
    try {
      await post("/auth/logout");
      setIdentity(null);
      setDashboard(null);
      setAssistant(false);
      setPage("Overview");
    } catch (e) {
      setError((e as Error).message);
    }
  }
  if (initializing) return <Loading />;
  if (!identity)
    return (
      <>
        <ErrorBox error={error} />
        <Auth
          onLogin={(value) => {
            setIdentity(value);
            setError("");
          }}
        />
      </>
    );
  const canWrite = identity.user.role !== "viewer";
  return (
    <div className={`app-shell ${assistant ? "assistant-open" : ""}`}>
      <aside className={`sidebar ${mobileNav ? "open" : ""}`}>
        <div className="brand">
          <img src="/audit-logo.png" alt="Audit logo" />
          <span>
            audit<span className="brand-dot">.</span>
          </span>
          <button
            className="icon-button mobile-only"
            aria-label="Close navigation"
            onClick={() => setMobileNav(false)}
          >
            <X size={20} />
          </button>
        </div>
        <button className="company-switch" onClick={() => navigate("Settings")}>
          <span className="company-avatar">
            {identity.company.name.slice(0, 1).toUpperCase()}
          </span>
          <span>
            <strong>{identity.company.name}</strong>
            <small>
              {identity.company.demo ? "Demo workspace" : "Business workspace"}
            </small>
          </span>
          <ChevronDown size={15} />
        </button>
        <span className="nav-label">WORKSPACE</span>
        <nav>
          {navigation.map((item) => (
            <button
              key={item.name}
              className={page === item.name ? "active" : ""}
              onClick={() => navigate(item.name)}
            >
              <item.icon size={19} strokeWidth={1.7} />
              {item.name}
              {page === item.name && <i />}
            </button>
          ))}
        </nav>
        <button
          className={`assistant-nav ${assistant ? "selected" : ""}`}
          onClick={() => ask()}
        >
          <img className="brand-symbol" src="/audit-logo.png" alt="" /> Ask Audit <span>AI</span>
        </button>
        <div className="sidebar-bottom">
          <span className="nav-label">MANAGE</span>
          <nav>
            <button
              className={page === "Audit trail" ? "active" : ""}
              onClick={() => navigate("Audit trail")}
            >
              <FileClock size={19} /> Audit trail
            </button>
            <button
              className={page === "Settings" ? "active" : ""}
              onClick={() => navigate("Settings")}
            >
              <SettingsIcon size={19} /> Settings
            </button>
            <button onClick={() => setModal("help")}>
              <CircleHelp size={19} /> Getting started
            </button>
          </nav>
          <div className="profile">
            <div className="profile-avatar">
              {identity.user.name.slice(0, 1)}
            </div>
            <div>
              <strong>{identity.user.name}</strong>
              <small>{identity.user.role}</small>
            </div>
            <button
              className="icon-button"
              aria-label="Sign out"
              onClick={logout}
            >
              <LogOut size={17} />
            </button>
          </div>
        </div>
      </aside>
      {mobileNav && (
        <button
          className="nav-overlay"
          aria-label="Close navigation"
          onClick={() => setMobileNav(false)}
        />
      )}
      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumb">
            <button
              className="icon-button mobile-only"
              aria-label="Open navigation"
              onClick={() => setMobileNav(true)}
            >
              <Menu size={20} />
            </button>
            <span>Workspace</span>
            <span>/</span>
            <strong>{page}</strong>
          </div>
          <div className="topbar-actions">
            <span className="financial-year">
              FY {identity.company.financial_year_start.slice(0, 4)}–
              {String(
                Number(identity.company.financial_year_start.slice(0, 4)) + 1,
              ).slice(-2)}
            </span>
            <button className="topbar-ai" onClick={() => ask()}>
              <img className="brand-symbol small" src="/audit-logo.png" alt="" /> Ask Audit
            </button>
          </div>
        </header>
        <main className="workspace">
          <ErrorBox error={error} />
          {identity.company.demo && (
            <div className="demo-strip">
              <span className="demo-dot" /> Demo workspace · sample transactions
              are included for exploration.
            </div>
          )}
          {page === "Overview" &&
            (dashboard ? (
              <Overview
                canWrite={canWrite}
                data={dashboard}
                name={identity.user.name}
                onNavigate={navigate}
                onCreate={(kind) => canWrite && setModal(kind)}
                onAsk={ask}
              />
            ) : (
              <Loading />
            ))}
          {page === "Accounts & ledgers" && (
            <Accounts
              accounts={accounts}
              canWrite={canWrite}
              onCreate={() => {
                setEditingAccount(null);
                setModal("account");
              }}
              onEdit={(account) => {
                setEditingAccount(account);
                setModal("account");
              }}
            />
          )}{" "}
          {page === "Vouchers" && (
            <Vouchers
              vouchers={vouchers}
              canWrite={canWrite}
              onCreate={() => setModal("voucher")}
              onChanged={changed}
            />
          )}{" "}
          {["Sales", "Purchases"].includes(page) && (
            <Invoices
              invoices={invoices}
              kind={page === "Sales" ? "sale" : "purchase"}
              company={identity.company.name}
              canWrite={canWrite}
              onCreate={() => setModal(page === "Sales" ? "sale" : "purchase")}
              onSettle={setSettlement}
              onBatchSettle={() => setBatchKind(page === "Sales" ? "sale" : "purchase")}
              onAdjust={setAdjustment}
              onReturn={setSalesReturn}
            />
          )}{" "}
          {page === "Inventory" && (
            <InventoryPage
              data={inventory}
              canWrite={canWrite}
              onChanged={changed}
            />
          )}
          {page === "Purchases" && (
            <PurchaseOrders
              orders={purchaseOrders}
              canWrite={canWrite}
              onCreate={() => setModal("purchase-order")}
              onChanged={changed}
            />
          )}
          {page === "Bank reconciliation" && (
            <ReconciliationPage
              accounts={accounts}
              canWrite={canWrite}
              onChanged={changed}
            />
          )}
          {page === "Reports" && (
            <Reports
              revision={revision}
              yearStart={identity.company.financial_year_start}
            />
          )}{" "}
          {page === "Settings" && (
            <Settings identity={identity} onChanged={changed} />
          )}{" "}
          {page === "Audit trail" && <Activity revision={revision} />}
          <footer className="workspace-footer">
            <span>Audit · Your business, in balance.</span>
            <span>Local development · v0.1</span>
          </footer>
        </main>
      </div>
      {assistant && (
        <Assistant
          mode={identity.assistant_mode}
          prompt={prompt}
          onClose={() => setAssistant(false)}
          onChanged={(draft) => {
            changed();
            setToast(
              draft.action === "purchase_order"
                ? "Purchase order created. Stock and books are unchanged until bill conversion."
                : "Approved entry posted to your books.",
            );
          }}
        />
      )}{" "}
      {modal === "account" && (
        <AccountForm
          account={editingAccount}
          onClose={() => {
            setModal("");
            setEditingAccount(null);
          }}
          onSaved={saved}
        />
      )}{" "}
      {modal === "voucher" && (
        <VoucherForm
          accounts={accounts}
          costCentres={costCentres}
          onClose={() => setModal("")}
          onSaved={saved}
        />
      )}{" "}
      {modal === "purchase-order" && (
        <InvoiceForm
          accounts={accounts}
          inventory={inventory}
          kind="purchase"
          purchaseOrderMode
          onClose={() => setModal("")}
          onSaved={() => saved("Purchase order saved.")}
        />
      )}{" "}
      {["sale", "purchase"].includes(modal) && (
        <InvoiceForm
          accounts={accounts}
          inventory={inventory}
          kind={modal}
          onClose={() => setModal("")}
          onSaved={saved}
        />
      )}{" "}
      {settlement && (
        <SettlementForm
          invoice={settlement}
          accounts={accounts}
          onClose={() => setSettlement(null)}
          onSaved={saved}
        />
      )}{" "}
      {batchKind && (
        <BatchSettlementForm
          accounts={accounts}
          invoices={invoices}
          kind={batchKind}
          onClose={() => setBatchKind(null)}
          onSaved={() => {
            setBatchKind(null);
            saved();
          }}
        />
      )} {" "}
      {adjustment && (
        <InvoiceAdjustmentForm
          invoice={adjustment}
          onClose={() => setAdjustment(null)}
          onSaved={() => {
            setAdjustment(null);
            saved();
          }}
        />
      )} {" "}
      {salesReturn && (
        <InvoiceReturnForm
          invoice={salesReturn}
          onClose={() => setSalesReturn(null)}
          onSaved={() => {
            setSalesReturn(null);
            saved();
          }}
        />
      )} {" "}
      {modal === "help" && (
        <Modal title="Getting started with Audit" onClose={() => setModal("")}>
          <div className="help-content">
            <h3>Start with your accounts</h3>
            <p>
              Create customer, supplier, bank, and expense accounts. Record
              opening balances with a balanced opening voucher.
            </p>
            <h3>Record your business activity</h3>
            <p>
              Use Vouchers for payments and journals, Sales for invoices, and
              Purchases for supplier bills. Record payments against invoices to
              update their outstanding amounts.
            </p>
            <h3>Ask Audit</h3>
            <p>
              Open the assistant to query your books or prepare an entry. Local
              command mode supports a few explicit commands. A server-side API
              key and model unlock cloud AI. Review every proposed entry before
              confirming.
            </p>
            <h3>Know this release</h3>
            <p>
              This is an accounting-first development release with inventory,
              bank reconciliation, invoice adjustments, and an invoice-based
              cash forecast. Forecasts assume invoices are paid on time. Statutory
              tax filing is not implemented. Scanned PDF pages can be transcribed
              with the configured cloud model; review the text before sending it
              to the assistant.
            </p>
            <button
              className="primary"
              onClick={() => {
                setModal("");
                ask("Show account balances");
              }}
            >
              <img className="brand-symbol small" src="/audit-logo.png" alt="" /> Try the assistant
            </button>
          </div>
        </Modal>
      )}
      {toast && (
        <div className="toast" role="status">
          ✓ {toast}
        </div>
      )}
    </div>
  );
}
