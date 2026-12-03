from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Setup(BaseModel):
    company: str = Field(min_length=2, max_length=160)
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(
        min_length=5, max_length=200, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
    )
    password: str = Field(min_length=10, max_length=128)
    demo: bool = False


class Login(BaseModel):
    email: str
    password: str


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class AccountInput(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    kind: Literal["asset", "liability", "equity", "income", "expense"]
    category: Literal[
        "general", "bank", "cash", "customer", "supplier", "tax", "capital"
    ] = "general"
    cash_flow_category: Literal["operating", "investing", "financing"] | None = None
    email: str = Field(default="", max_length=200)


class CostCentreInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class BudgetInput(BaseModel):
    account_id: str
    period_start: date
    period_end: date
    amount: Decimal = Field(gt=0, max_digits=16, decimal_places=2)


class CashFlowCategoryInput(BaseModel):
    category: Literal["operating", "investing", "financing"] | None


class AccountUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    kind: Literal["asset", "liability", "equity", "income", "expense"]
    category: Literal[
        "general",
        "bank",
        "cash",
        "customer",
        "supplier",
        "tax",
        "capital",
        "inventory_control",
    ]
    cash_flow_category: Literal["operating", "investing", "financing"] | None = None
    email: str = Field(default="", max_length=200)


class LineInput(BaseModel):
    account_id: str
    cost_centre_id: str | None = None
    debit: Decimal = Field(default=Decimal(0), ge=0, max_digits=16, decimal_places=2)
    credit: Decimal = Field(default=Decimal(0), ge=0, max_digits=16, decimal_places=2)


class VoucherInput(BaseModel):
    kind: Literal["payment", "receipt", "journal", "contra", "opening"] = "journal"
    date: date
    description: str = Field(min_length=3, max_length=500)
    lines: list[LineInput] = Field(min_length=2, max_length=100)
    request_key: str = Field(min_length=8, max_length=100)


class VoucherReversalInput(BaseModel):
    voucher_id: str
    reversal_date: date


class ItemInput(BaseModel):
    product_id: str | None = None
    warehouse_id: str | None = None
    description: str = Field(min_length=1, max_length=200)
    quantity: Decimal = Field(gt=0, max_digits=10, decimal_places=3)
    rate: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    tax_rate: Decimal = Field(default=Decimal(0), ge=0, le=100, decimal_places=2)


class InvoiceInput(BaseModel):
    kind: Literal["sale", "purchase"]
    party_id: str
    date: date
    due_date: date
    items: list[ItemInput] = Field(min_length=1, max_length=100)
    request_key: str = Field(min_length=8, max_length=100)


class PurchaseOrderInput(BaseModel):
    supplier_id: str
    order_date: date
    expected_date: date
    items: list[ItemInput] = Field(min_length=1, max_length=100)
    request_key: str = Field(min_length=8, max_length=100)


class PurchaseOrderBillItemInput(BaseModel):
    item_index: int = Field(ge=0, le=99)
    quantity: Decimal = Field(gt=0, max_digits=10, decimal_places=3)


class PurchaseOrderBillInput(BaseModel):
    date: date
    due_date: date
    items: list[PurchaseOrderBillItemInput] = Field(min_length=1, max_length=100)
    request_key: str = Field(min_length=8, max_length=100)


class DeliveryDraftInput(PurchaseOrderBillInput):
    order_number: str = Field(min_length=1, max_length=30)


class SettleInput(BaseModel):
    account_id: str
    amount: Decimal = Field(gt=0, max_digits=16, decimal_places=2)
    date: date
    request_key: str = Field(min_length=8, max_length=100)


class SettlementAllocationInput(BaseModel):
    invoice_id: str
    amount: Decimal = Field(gt=0, max_digits=16, decimal_places=2)


class BatchSettleInput(BaseModel):
    account_id: str
    party_id: str
    date: date
    allocations: list[SettlementAllocationInput] = Field(min_length=1, max_length=100)
    request_key: str = Field(min_length=8, max_length=100)


class InvoiceAdjustmentInput(BaseModel):
    invoice_id: str
    date: date
    reason: str = Field(min_length=3, max_length=500)
    subtotal: Decimal = Field(ge=0, max_digits=16, decimal_places=2)
    tax: Decimal = Field(ge=0, max_digits=16, decimal_places=2)
    request_key: str = Field(min_length=8, max_length=100)


class SalesReturnItemInput(BaseModel):
    item_index: int = Field(ge=0, le=99)
    quantity: Decimal = Field(gt=0, max_digits=10, decimal_places=3)


class SalesReturnInput(BaseModel):
    invoice_id: str
    date: date
    reason: str = Field(min_length=3, max_length=500)
    items: list[SalesReturnItemInput] = Field(min_length=1, max_length=100)
    request_key: str = Field(min_length=8, max_length=100)


class PurchaseReturnInput(SalesReturnInput):
    pass


class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=6000)


class MemberInput(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(
        min_length=5, max_length=200, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
    )
    password: str = Field(min_length=10, max_length=128)
    role: Literal["accountant", "viewer"]


class MemberUpdate(BaseModel):
    role: Literal["accountant", "viewer"]
    active: bool


class LockInput(BaseModel):
    locked_through: date | None


class CompanySettingsInput(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    financial_year_start: date


class ProductInput(BaseModel):
    sku: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=2, max_length=160)
    variant: str | None = Field(default=None, max_length=100)
    unit: str = Field(default="pcs", min_length=1, max_length=20)
    reorder_level: Decimal = Field(
        default=Decimal(0), ge=0, max_digits=12, decimal_places=3
    )
    target_stock: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=3
    )
    selling_price: Decimal = Field(
        default=Decimal(0), ge=0, max_digits=12, decimal_places=2
    )


class ProductUpdateInput(ProductInput):
    pass


class ProductUpdateDraftInput(BaseModel):
    product_id: str
    sku: str | None = Field(default=None, min_length=1, max_length=50)
    name: str | None = Field(default=None, min_length=2, max_length=160)
    variant: str | None = Field(default=None, max_length=100)
    unit: str | None = Field(default=None, min_length=1, max_length=20)
    reorder_level: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=3
    )
    target_stock: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=3
    )
    selling_price: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )


class WarehouseInput(BaseModel):
    name: str = Field(min_length=2, max_length=100)


class StockInput(BaseModel):
    kind: Literal["opening", "adjustment_in", "adjustment_out", "transfer"]
    product_id: str
    warehouse_id: str
    destination_id: str | None = None
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    unit_cost: Decimal = Field(
        default=Decimal(0), ge=0, max_digits=12, decimal_places=2
    )
    date: date
    description: str = Field(min_length=3, max_length=500)
    request_key: str = Field(min_length=8, max_length=100)


class ReconciliationMatch(BaseModel):
    entry_id: str


class RecordStatementInput(BaseModel):
    counterpart_account_id: str
    description: str = Field(min_length=3, max_length=500)
    invoice_id: str | None = None


class StatementEntryDraftInput(RecordStatementInput):
    line_id: str
