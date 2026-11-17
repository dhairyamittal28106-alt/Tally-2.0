from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("settlements_voucher_id_key", "settlements", type_="unique")


def downgrade():
    op.create_unique_constraint(
        "settlements_voucher_id_key", "settlements", ["voucher_id"]
    )
