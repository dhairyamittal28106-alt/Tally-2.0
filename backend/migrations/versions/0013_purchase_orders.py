import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade():
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "purchase_orders" not in tables:
        op.create_table(
            "purchase_orders",
            sa.Column("id", sa.String(36), nullable=False),
            sa.Column("company_id", sa.String(36), nullable=False),
            sa.Column("supplier_id", sa.String(36), nullable=False),
            sa.Column("number", sa.String(30), nullable=False),
            sa.Column("order_date", sa.Date(), nullable=False),
            sa.Column("expected_date", sa.Date(), nullable=False),
            sa.Column("items", sa.JSON(), nullable=False),
            sa.Column("subtotal", sa.Numeric(18, 2), nullable=False),
            sa.Column("tax", sa.Numeric(18, 2), nullable=False),
            sa.Column("total", sa.Numeric(18, 2), nullable=False),
            sa.Column(
                "status", sa.String(20), nullable=False, server_default="open"
            ),
            sa.Column("request_key", sa.String(100), nullable=False),
            sa.Column("invoice_id", sa.String(36), nullable=True),
            sa.Column("created_by", sa.String(36), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
            sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"]),
            sa.ForeignKeyConstraint(["supplier_id"], ["accounts.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("company_id", "number"),
            sa.UniqueConstraint("company_id", "request_key"),
            sa.UniqueConstraint("invoice_id"),
        )


def downgrade():
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "purchase_orders" in tables:
        op.drop_table("purchase_orders")
