import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade():
    columns = {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("products")
    }
    if "target_stock" not in columns:
        op.add_column(
            "products",
            sa.Column(
                "target_stock",
                sa.Numeric(16, 3),
                nullable=False,
                server_default=sa.text("0"),
            ),
        )
        op.execute("UPDATE products SET target_stock = reorder_level")


def downgrade():
    columns = {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("products")
    }
    if "target_stock" in columns:
        op.drop_column("products", "target_stock")
