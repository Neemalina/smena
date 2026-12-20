"""Database connections and the shared relational model."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

PG = bool(os.getenv("PGHOST"))
if PG:
    import psycopg
    from psycopg.rows import dict_row
    IntegrityError = psycopg.IntegrityError
else:
    IntegrityError = sqlite3.IntegrityError


class Store:
    def __init__(self, conn):
        self.conn = conn

    def run(self, sql, args=()):
        return self.conn.execute(sql.replace("?", "%s") if PG else sql, args)

    def one(self, sql, args=()):
        row = self.run(sql, args).fetchone()
        return dict(row) if row is not None else None

    def all(self, sql, args=()):
        return [dict(row) for row in self.run(sql, args)]


@contextmanager
def database():
    if PG:
        password = Path(os.environ["DB_PASSWORD_FILE"]).read_text().strip()
        conn = psycopg.connect(password=password, row_factory=dict_row)
    else:
        path = Path(os.environ.get("JOB_DB", "data/jobs.sqlite3"))
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.create_function("lower", 1, str.casefold)
        conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield Store(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize():
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with database() as db:
        for stmt in schema.split(";"):
            if stmt.strip():
                if PG:
                    stmt = stmt.replace("INTEGER PRIMARY KEY", "SERIAL PRIMARY KEY")
                db.run(stmt)
        from samples import seed
        seed(db)
