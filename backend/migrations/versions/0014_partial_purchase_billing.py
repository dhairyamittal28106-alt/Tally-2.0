import uuid

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    columns = {
        column["name"]
        for column in sa.inspect(bind).get_columns("purchase_orders")
    }
    if "billed_quantities" not in columns:
        op.add_column(
            "purchase_orders", sa.Column("billed_quantities", sa.JSON(), nullable=True)
        )
    tables = set(sa.inspect(bind).get_table_names())
    if "purchase_order_bills" not in tables:
        op.create_table(
            "purchase_order_bills",
            sa.Column("id", sa.String(36), nullable=False),
            sa.Column("company_id", sa.String(36), nullable=False),
            sa.Column("purchase_order_id", sa.String(36), nullable=False),
            sa.Column("invoice_id", sa.String(36), nullable=False),
            sa.Column("request_key", sa.String(100), nullable=False),
            sa.Column("quantities", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
            sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"]),
            sa.ForeignKeyConstraint(["purchase_order_id"], ["purchase_orders.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("company_id", "request_key"),
            sa.UniqueConstraint("invoice_id"),
        )
    orders = sa.table(
        "purchase_orders",
        sa.column("id", sa.String),
        sa.column("company_id", sa.String),
        sa.column("items", sa.JSON),
        sa.column("billed_quantities", sa.JSON),
        sa.column("status", sa.String),
        sa.column("invoice_id", sa.String),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    invoices = sa.table(
        "invoices",
        sa.column("id", sa.String),
        sa.column("items", sa.JSON),
        sa.column("voucher_id", sa.String),
    )
    bill_table = sa.table(
        "purchase_order_bills",
        sa.column("id", sa.String),
        sa.column("company_id", sa.String),
        sa.column("purchase_order_id", sa.String),
        sa.column("invoice_id", sa.String),
        sa.column("request_key", sa.String),
        sa.column("quantities", sa.JSON),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    rows = bind.execute(sa.select(orders)).mappings().all()
    for order in rows:
        quantities = ["0"] * len(order["items"])
        if order["invoice_id"]:
            invoice = bind.execute(
                sa.select(invoices).where(invoices.c.id == order["invoice_id"])
            ).mappings().one_or_none()
            if invoice:
                quantities = [str(item["quantity"]) for item in invoice["items"]]
                bind.execute(
                    sa.insert(bill_table).values(
                        id=str(uuid.uuid4()),
                        company_id=order["company_id"],
                        purchase_order_id=order["id"],
                        invoice_id=invoice["id"],
                        request_key=f"migration:{invoice['id']}",
                        quantities=quantities,
                        created_at=order["created_at"],
                    )
                )
        bind.execute(
            sa.update(orders)
            .where(orders.c.id == order["id"])
            .values(billed_quantities=quantities)
        )
    op.alter_column("purchase_orders", "billed_quantities", nullable=False)


def downgrade():
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "purchase_order_bills" in tables:
        op.drop_table("purchase_order_bills")
    columns = {
        column["name"]
        for column in sa.inspect(op.get_bind()).get_columns("purchase_orders")
    }
    if "billed_quantities" in columns:
        op.drop_column("purchase_orders", "billed_quantities")
