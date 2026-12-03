from alembic import op
import sqlalchemy as sa

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "cost_centres" not in tables:
        op.create_table(
            "cost_centres",
            sa.Column("id", sa.String(36), nullable=False),
            sa.Column("company_id", sa.String(36), nullable=False),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("company_id", "name"),
        )
    columns = {column["name"] for column in sa.inspect(bind).get_columns("entries")}
    if "cost_centre_id" not in columns:
        op.add_column("entries", sa.Column("cost_centre_id", sa.String(36), nullable=True))
        op.create_foreign_key("entries_cost_centre_id_fkey", "entries", "cost_centres", ["cost_centre_id"], ["id"])


def downgrade():
    op.drop_constraint("entries_cost_centre_id_fkey", "entries", type_="foreignkey")
    op.drop_column("entries", "cost_centre_id")
    op.drop_table("cost_centres")
