"""Backward-compatible schema updates for existing SQLite and Postgres databases.

`create_all` adds new tables, but it does not add columns to tables that already
exist on the VPS volume. These ALTERs are safe to run on every container start.
"""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

USER_COLUMNS = {
    "recovery_email": {
        "sqlite": "ALTER TABLE users ADD COLUMN recovery_email VARCHAR(255)",
        "postgresql": "ALTER TABLE users ADD COLUMN IF NOT EXISTS recovery_email VARCHAR(255)",
    },
    "recovery_email_verified": {
        "sqlite": "ALTER TABLE users ADD COLUMN recovery_email_verified BOOLEAN NOT NULL DEFAULT 0",
        "postgresql": (
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS recovery_email_verified BOOLEAN NOT NULL DEFAULT FALSE"
        ),
    },
    "two_factor_enabled": {
        "sqlite": "ALTER TABLE users ADD COLUMN two_factor_enabled BOOLEAN NOT NULL DEFAULT 0",
        "postgresql": (
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS two_factor_enabled BOOLEAN NOT NULL DEFAULT FALSE"
        ),
    },
}


def ensure_schema(engine: Engine) -> None:
    dialect = engine.dialect.name
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "users" not in tables:
        return
    existing = {column["name"] for column in inspector.get_columns("users")}
    statements: list[str] = []
    for name, sql_by_dialect in USER_COLUMNS.items():
        if name in existing:
            continue
        sql = sql_by_dialect.get(dialect) or sql_by_dialect["sqlite"]
        statements.append(sql)
    if not statements:
        return
    with engine.begin() as conn:
        for statement in statements:
            conn.execute(text(statement))
