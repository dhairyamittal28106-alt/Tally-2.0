from contextlib import nullcontext

from alembic import context

from app.database import Base, engine
from app import models

provided_connection = context.config.attributes.get("connection")
with (
    nullcontext(provided_connection)
    if provided_connection is not None
    else engine.connect()
) as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
