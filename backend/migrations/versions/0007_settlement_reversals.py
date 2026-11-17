import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "settlements",
        sa.Column("reversed_by_id", sa.String(length=36), nullable=True),
    )
    op.create_foreign_key(
        "settlements_reversed_by_id_fkey",
        "settlements",
        "vouchers",
        ["reversed_by_id"],
        ["id"],
    )


def downgrade():
    op.drop_constraint(
        "settlements_reversed_by_id_fkey", "settlements", type_="foreignkey"
    )
    op.drop_column("settlements", "reversed_by_id")
