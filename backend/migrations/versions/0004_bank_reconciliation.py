from alembic import op
from app.models import StatementBatch, StatementLine

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    StatementBatch.__table__.create(bind=bind, checkfirst=True)
    StatementLine.__table__.create(bind=bind, checkfirst=True)


def downgrade():
    bind = op.get_bind()
    StatementLine.__table__.drop(bind=bind, checkfirst=True)
    StatementBatch.__table__.drop(bind=bind, checkfirst=True)
