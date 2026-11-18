import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade():
    columns = {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("products")
    }
    if "variant" not in columns:
        op.add_column("products", sa.Column("variant", sa.String(100), nullable=True))


def downgrade():
    columns = {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("products")
    }
    if "variant" in columns:
        op.drop_column("products", "variant")
