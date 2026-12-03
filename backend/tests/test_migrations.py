from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.database import DATABASE_URL, engine


def test_fresh_database_migrations():
    schema = f"audit_migration_test_{uuid4().hex}"
    with engine.begin() as connection:
        connection.execute(text(f"CREATE SCHEMA {schema}"))
    temporary = create_engine(
        DATABASE_URL,
        connect_args={"options": f"-csearch_path={schema}", "connect_timeout": 5},
    )
    try:
        with temporary.connect() as connection:
            config = Config("alembic.ini")
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            assert (
                connection.scalar(text("SELECT version_num FROM alembic_version"))
                == "0016"
            )
            assert {"companies", "entries", "invoices", "drafts", "users", "purchase_order_bills", "cost_centres", "budgets"} <= set(
                inspect(connection).get_table_names()
            )
            names = {
                x["name"] for x in inspect(connection).get_check_constraints("entries")
            }
            assert "entry_one_side_positive" in names
    finally:
        temporary.dispose()
        with engine.begin() as connection:
            connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))
