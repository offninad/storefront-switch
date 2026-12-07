"""Thin psycopg3 helpers. One connection per request; transactions are explicit in purchase.py."""
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import config, seed

SCHEMA = (Path(__file__).parent / "schema.sql").read_text()


def connect(url: str | None = None) -> psycopg.Connection:
    # Session timezone pinned to UTC so TIMESTAMPTZ values compare and render the same on every machine.
    return psycopg.connect(url or config.DATABASE_URL, row_factory=dict_row, options="-c timezone=UTC")


def reset(conn) -> None:
    """Drop everything, recreate the schema and reseed. Used by `make reset`, the UI button and tests."""
    with conn.transaction():
        conn.execute(SCHEMA)
        seed.load(conn)


def fetch_account(conn, account_id: str) -> dict:
    return conn.execute("SELECT * FROM accounts WHERE id = %s", (account_id,)).fetchone()


def fetch_items(conn) -> list[dict]:
    return conn.execute("SELECT * FROM items ORDER BY id").fetchall()


def owned_item_ids(conn, account_id: str) -> set[str]:
    rows = conn.execute(
        "SELECT pl.item_id FROM purchase_lines pl JOIN purchases p ON p.id = pl.purchase_id "
        "WHERE p.account_id = %s", (account_id,)).fetchall()
    return {r["item_id"] for r in rows}


def purchasable_items(conn, account: dict) -> list[dict]:
    """Step one of every recommendation: only items this account can actually buy right now."""
    owned = owned_item_ids(conn, account["id"])
    rows = conn.execute(
        "SELECT * FROM items WHERE storefront = %s AND currency = %s AND available ORDER BY price_minor, id",
        (account["storefront"], account["currency"])).fetchall()
    return [r for r in rows if r["id"] not in owned]
