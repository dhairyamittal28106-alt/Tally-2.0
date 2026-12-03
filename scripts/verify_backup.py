import argparse
import os
import subprocess
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


def main():
    parser = argparse.ArgumentParser(description="Back up Audit and verify restoration in a new temporary database.")
    parser.add_argument("archive", type=Path)
    parser.add_argument("--pg-bin", type=Path, help="PostgreSQL bin directory if tools are outside PATH")
    args = parser.parse_args()
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    url = make_url(os.environ["DATABASE_URL"])
    env = os.environ.copy()
    if url.password:
        env["PGPASSWORD"] = url.password
    connection = []
    for flag, value in [("-h", url.host), ("-p", url.port), ("-U", url.username)]:
        if value:
            connection.extend([flag, str(value)])
    target = "audit_restore_" + uuid4().hex

    def run(tool, *arguments, **kwargs):
        program = str(args.pg_bin / tool) if args.pg_bin else tool
        subprocess.run([program, *connection, *arguments], env=env, check=True, **kwargs)

    with args.archive.open("xb") as archive:
        try:
            run("pg_dump", "--format=custom", url.database, stdout=archive)
        except BaseException:
            archive.close()
            args.archive.unlink()
            raise
    run("createdb", "--maintenance-db", url.database, target)
    try:
        run("pg_restore", "--exit-on-error", "--single-transaction", "--no-owner", "--no-acl",
            "--dbname", target, str(args.archive))
        engine = create_engine(url.set(database=target))
        try:
            with engine.connect() as db:
                revision = db.scalar(text("select version_num from alembic_version"))
                imbalances = db.scalar(text("select count(*) from (select voucher_id from entries group by voucher_id having sum(debit) <> sum(credit)) v"))
                invoices = db.scalar(text("select count(*) from invoices"))
                if imbalances:
                    raise ValueError("Restored journals contain unbalanced vouchers")
                print(f"Restored revision {revision}, {invoices} invoices, all journals balanced.")
        finally:
            engine.dispose()
    finally:
        run("dropdb", "--maintenance-db", url.database, target)


if __name__ == "__main__":
    main()
