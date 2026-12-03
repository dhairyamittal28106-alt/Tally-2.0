export type Account = {
  id: string;
  name: string;
  kind: string;
  category: string;
  cash_flow_category: "operating" | "investing" | "financing" | null;
  email: string;
  debit: string;
  credit: string;
  balance: string;
};
export type CostCentre = { id: string; name: string; active: boolean };
export type Voucher = {
  id: string;
  number: string;
  kind: string;
  date: string;
  description: string;
  source: string;
  amount: string;
  reversed: boolean;
  reverses_id: string | null;
  lines: {
    account_id: string;
    account: string;
    debit: string;
    credit: string;
  }[];
  settlements: {
    invoice_number: string;
    party: string;
    kind: string;
    amount: string;
    reversed: boolean;
  }[];
};
export type Invoice = {
  id: string;
  number: string;
  kind: string;
  party: string;
  party_id: string;
  date: string;
  due_date: string;
  total: string;
  subtotal: string;
  tax: string;
  paid: string;
  adjusted: string;
  adjustments: {
    id: string;
    number: string;
    kind: string;
    date: string;
    reason: string;
    subtotal: string;
    tax: string;
    total: string;
    returned_items?: { item_index: number; quantity: string }[];
  }[];
  outstanding: string;
  status: string;
  items: {
    description: string;
    product_id?: string;
    warehouse_id?: string;
    item_index?: number;
    quantity: string;
    rate: string;
    tax_rate: string;
    subtotal?: string;
    returned_quantity?: string;
    returned_subtotal?: string;
    returned_tax?: string;
    returnable_quantity?: string;
    returnable_cost_value?: string;
    total: string;
  }[];
};
export type PurchaseOrder = {
  id: string;
  number: string;
  supplier_id: string;
  supplier: string;
  order_date: string;
  expected_date: string;
  subtotal: string;
  tax: string;
  total: string;
  status: string;
  invoice_id: string | null;
  invoice_number: string | null;
  billed_total: string;
  bills: { id: string; number: string; date: string; total: string }[];
  items: {
    item_index: number;
    description: string;
    product_id?: string;
    warehouse_id?: string;
    quantity: string;
    rate: string;
    tax_rate: string;
    total: string;
    billed_quantity: string;
    remaining_quantity: string;
  }[];
};
export type StockProduct = {
  id: string;
  sku: string;
  name: string;
  variant: string;
  unit: string;
  selling_price: string;
  reorder_level: string;
  target_stock: string;
  unit_locked: boolean;
  quantity: string;
  value: string;
  low_stock: boolean;
  suggested_order: string;
  positions: {
    warehouse_id: string;
    quantity: string;
    value: string;
    average_cost: string;
  }[];
};
export type Warehouse = { id: string; name: string };
export type StockLedgerEntry = {
  id: string;
  date: string;
  warehouse: string;
  kind: string;
  quantity: string;
  value: string;
  balance_quantity: string;
  balance_value: string;
  description: string;
};
export type ReconciliationSuggestion = {
  entry_id: string;
  voucher_id: string;
  voucher_number: string;
  date: string;
  description: string;
  amount: string;
  days_apart: number;
};
export type StatementTransaction = {
  id: string;
  date: string;
  description: string;
  reference: string;
  amount: string;
  status: string;
  matched: ReconciliationSuggestion | null;
  suggestions: ReconciliationSuggestion[];
};
export type Reconciliation = {
  account: { id: string; name: string };
  totals: { matched: number; unmatched: number; excluded: number };
  transactions: StatementTransaction[];
};
export type Inventory = {
  products: StockProduct[];
  warehouses: Warehouse[];
  total_value: string;
  low_stock_count: number;
};
export type Identity = {
  user: { id: string; name: string; email: string; role: string };
  company: {
    id: string;
    name: string;
    demo: boolean;
    financial_year_start: string;
    locked_through: string | null;
  };
  assistant_mode: string;
};
export type Report = {
  accounts: Account[];
  balance_sheet_accounts: Account[];
  income: string;
  expenses: string;
  profit: string;
  assets: string;
  liabilities: string;
  equity: string;
  retained_earnings: string;
  difference: string;
  debits: string;
  credits: string;
};

export type TaxSummary = {
  start: string | null;
  end: string | null;
  rows: { direction: "input" | "output"; rate: string; taxable: string; tax: string; documents: number }[];
  output_tax: string;
  input_tax: string;
  net_tax: string;
  invoice_count: number;
  note: string;
};
export type CostCentreReport = {
  start: string | null;
  end: string | null;
  rows: { name: string; debit: string; credit: string; net: string; vouchers: number }[];
  note: string;
};
export type BudgetVariance = { id: string; account: string; period_start: string; period_end: string; budget: string; actual: string; variance: string };
export type AgingReport = {
  kind: string;
  as_of: string;
  total: string;
  buckets: Record<string, string>;
  parties: {
    party_id: string;
    party: string;
    total: string;
    buckets: Record<string, string>;
    invoices: {
      id: string;
      number: string;
      date: string;
      due_date: string;
      overdue_days: number;
      outstanding: string;
      bucket: string;
    }[];
  }[];
};
export type CashForecast = {
  as_of: string;
  opening_cash: string;
  receivables: string;
  payables: string;
  invoice_detail_limit: number;
  invoice_details_truncated: boolean;
  buckets: {
    key: string;
    label: string;
    receivables: string;
    payables: string;
    net: string;
    projected_cash: string;
    invoices: {
      number: string;
      kind: string;
      party: string;
      due_date: string;
      outstanding: string;
    }[];
  }[];
};
export type PeriodComparison = {
  current_period: { start: string; end: string };
  previous_period: { start: string; end: string };
  current: { income: string; expenses: string; profit: string };
  previous: { income: string; expenses: string; profit: string };
  change: { income: string; expenses: string; profit: string };
  accounts: {
    account_id: string;
    account: string;
    kind: string;
    current: string;
    previous: string;
    change: string;
  }[];
};
export type CashBook = {
  start: string | null;
  end: string | null;
  opening: string;
  receipts: string;
  payments: string;
  closing: string;
  accounts: { id: string; name: string; opening: string; closing: string }[];
  rows: {
    account_id: string;
    account: string;
    date: string;
    number: string;
    description: string;
    counterpart: string;
    received: string;
    paid: string;
    balance: string;
  }[];
};
export type CashFlowStatement = {
  start: string | null;
  end: string | null;
  opening_cash: string;
  closing_cash: string;
  net_change: string;
  reconciliation_difference: string;
  mapping_required: boolean;
  sections: Record<"operating" | "investing" | "financing", {
    receipts: string;
    payments: string;
    net: string;
    rows: { account_id: string; account: string; receipts: string; payments: string; net: string; category: string | null }[];
  }>;
  unclassified: {
    receipts: string;
    payments: string;
    net: string;
    rows: { account_id: string; account: string; receipts: string; payments: string; net: string; category: string | null }[];
  };
};
export type Dashboard = {
  month: string;
  income: string;
  expenses: string;
  profit: string;
  cash: string;
  receivables: string;
  payables: string;
  trend: { month: string; income: string; expenses: string }[];
  recent: Voucher[];
  invoices: Invoice[];
  expenses_by_account: Account[];
};
export type Draft = {
  id: string;
  action: string;
  status: string;
  payload: Record<string, unknown>;
  result_id: string | null;
};
export type Message = {
  id: string;
  role: string;
  text: string;
  created_at?: string;
  draft?: Draft | null;
};

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...options,
    credentials: "same-origin",
    headers: {
      ...(options.body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
      ...options.headers,
    },
  });
  if (!response.ok) {
    const body = await response
      .json()
      .catch(() => ({ detail: "The server could not complete this request." }));
    const detail = Array.isArray(body.detail)
      ? body.detail
          .map(
            (item: { msg: string; loc: string[] }) =>
              `${item.loc.slice(1).join(" ")}: ${item.msg}`,
          )
          .join("; ")
      : body.detail;
    throw new ApiError(
      detail || `Request failed (${response.status})`,
      response.status,
    );
  }
  return response.json();
}

export const post = <T>(path: string, data: unknown = {}) =>
  api<T>(path, { method: "POST", body: JSON.stringify(data) });
export const currency = (value: string | number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));
export const compact = (value: string | number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(Number(value));
export const today = () => new Date().toLocaleDateString("en-CA");
export const displayDate = (value: string) =>
  new Date(`${value}T12:00:00`).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
export const requestKey = () => crypto.randomUUID();
