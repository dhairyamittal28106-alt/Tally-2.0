from alembic import op
from uuid import uuid4
from sqlalchemy import select

from app.models import (
    Company,
    Product,
    StockBalance,
    StockMovement,
    StockOperation,
    Warehouse,
)

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    for model in (Product, Warehouse, StockBalance, StockOperation, StockMovement):
        model.__table__.create(bind=bind, checkfirst=True)
    for (company_id,) in bind.execute(select(Company.id)):
        bind.execute(
            Warehouse.__table__.insert().values(
                id=str(uuid4()), company_id=company_id, name="Main warehouse"
            )
        )


def downgrade():
    bind = op.get_bind()
    for model in (StockMovement, StockOperation, StockBalance, Warehouse, Product):
        model.__table__.drop(bind=bind, checkfirst=True)
