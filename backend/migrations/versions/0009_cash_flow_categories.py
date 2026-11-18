import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade():
    columns = {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("accounts")
    }
    if "cash_flow_category" not in columns:
        op.add_column(
            "accounts",
            sa.Column("cash_flow_category", sa.String(length=20), nullable=True),
        )


def downgrade():
    columns = {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("accounts")
    }
    if "cash_flow_category" in columns:
        op.drop_column("accounts", "cash_flow_category")
