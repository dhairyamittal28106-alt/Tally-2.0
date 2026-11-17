import sqlalchemy as sa
from alembic import op

from app.models import InvoiceAdjustment

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "invoices",
        sa.Column("adjusted", sa.Numeric(18, 2), nullable=False, server_default="0"),
    )
    op.drop_constraint("invoice_paid_valid", "invoices", type_="check")
    op.create_check_constraint(
        "invoice_paid_valid",
        "invoices",
        "paid >= 0 AND adjusted >= 0 AND paid + adjusted <= total",
    )
    InvoiceAdjustment.__table__.create(bind=op.get_bind(), checkfirst=True)


def downgrade():
    bind = op.get_bind()
    InvoiceAdjustment.__table__.drop(bind=bind, checkfirst=True)
    op.drop_constraint("invoice_paid_valid", "invoices", type_="check")
    op.create_check_constraint(
        "invoice_paid_valid", "invoices", "paid >= 0 AND paid <= total"
    )
    op.drop_column("invoices", "adjusted")
