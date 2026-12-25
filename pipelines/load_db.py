"""Rebuild the Postgres tables from the clean CSV files."""

import os
from pathlib import Path

import psycopg

from pipelines.clean import CLEAN_DIR

SCHEMA = Path(__file__).with_name("schema.sql")
# Parents come before the tables that refer to them.
TABLES = [
    "teams",
    "players",
    "positions",
    "games",
    "player_games",
    "inactive_players",
    "transactions",
]


def load_all(database_url: str) -> dict[str, int]:
    """Load every table in one transaction, so a failure leaves the old data in place."""
    row_counts = {}
    with psycopg.connect(database_url) as connection:
        connection.execute(SCHEMA.read_text(encoding="utf-8"))
        for table in TABLES:
            content = (CLEAN_DIR / f"{table}.csv").read_bytes()
            columns = content.split(b"\n", 1)[0].decode().strip()
            cursor = connection.cursor()
            with cursor.copy(f"COPY {table} ({columns}) FROM STDIN (FORMAT csv, HEADER)") as copy:
                copy.write(content)
            row_counts[table] = cursor.rowcount
    return row_counts


if __name__ == "__main__":
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise SystemExit("Set DATABASE_URL first. .env.example shows the format.")
    for table_name, rows in load_all(url).items():
        print(f"{table_name}: {rows:,} rows")
