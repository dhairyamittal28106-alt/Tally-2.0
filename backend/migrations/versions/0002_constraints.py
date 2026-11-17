from alembic import op
from sqlalchemy import inspect

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    existing = {
        table: {x["name"] for x in inspect(op.get_bind()).get_check_constraints(table)}
        for table in ("entries", "invoices")
    }
    checks = [
        (
            "entries",
            "entry_one_side_positive",
            "(debit > 0 AND credit = 0) OR (credit > 0 AND debit = 0)",
        ),
        (
            "invoices",
            "invoice_totals_valid",
            "total > 0 AND subtotal >= 0 AND tax >= 0 AND total = subtotal + tax",
        ),
        ("invoices", "invoice_paid_valid", "paid >= 0 AND paid <= total"),
    ]
    for table, name, expression in checks:
        if name not in existing[table]:
            op.create_check_constraint(name, table, expression)


def downgrade():
    op.drop_constraint("invoice_paid_valid", "invoices", type_="check")
    op.drop_constraint("invoice_totals_valid", "invoices", type_="check")
    op.drop_constraint("entry_one_side_positive", "entries", type_="check")
