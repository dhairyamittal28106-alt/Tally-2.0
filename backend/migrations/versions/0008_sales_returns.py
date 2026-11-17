import json
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    stock_columns = {
        column["name"]
        for column in sa.inspect(connection).get_columns("stock_movements")
    }
    if "invoice_item_index" not in stock_columns:
        op.add_column(
            "stock_movements",
            sa.Column("invoice_item_index", sa.Integer(), nullable=True),
        )
    adjustment_columns = {
        column["name"]
        for column in sa.inspect(connection).get_columns("invoice_adjustments")
    }
    if "returned_items" not in adjustment_columns:
        op.add_column(
            "invoice_adjustments",
            sa.Column(
                "returned_items",
                sa.JSON(),
                nullable=False,
                server_default=sa.text("'[]'"),
            ),
        )
    invoices = connection.execute(
        sa.text("SELECT id, voucher_id, items FROM invoices WHERE kind = 'sale'")
    )
    for invoice_id, voucher_id, encoded_items in invoices:
        items = json.loads(encoded_items) if isinstance(encoded_items, str) else encoded_items
        movements = list(
            connection.execute(
                sa.text(
                    "SELECT id, product_id, warehouse_id, quantity FROM stock_movements "
                    "WHERE voucher_id = :voucher_id AND kind = 'sale' "
                    "ORDER BY created_at, id"
                ),
                {"voucher_id": voucher_id},
            )
        )
        used = set()
        for index, item in enumerate(items):
            if not item.get("product_id"):
                continue
            quantity = Decimal(str(item["quantity"]))
            candidate = next(
                (
                    movement
                    for movement in movements
                    if movement.id not in used
                    and movement.product_id == item["product_id"]
                    and movement.warehouse_id == item["warehouse_id"]
                    and abs(Decimal(movement.quantity)) == quantity
                ),
                None,
            )
            if candidate:
                used.add(candidate.id)
                connection.execute(
                    sa.text(
                        "UPDATE stock_movements SET invoice_item_index = :item_index "
                        "WHERE id = :movement_id"
                    ),
                    {"item_index": index, "movement_id": candidate.id},
                )


def downgrade():
    op.drop_column("invoice_adjustments", "returned_items")
    op.drop_column("stock_movements", "invoice_item_index")
