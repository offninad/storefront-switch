"""The one write path. Everything financial happens inside a single PostgreSQL transaction
while holding a row lock on the account, so two requests can never both spend the last rupee.

Request  -> hash(account, sorted item ids)
BEGIN
  SELECT account FOR UPDATE                     <- serialises all purchases for this account
  SELECT purchase WHERE idempotency_key = ?     <- replay? return stored receipt. Different hash? conflict.
  SELECT items ... validate storefront/currency/availability/ownership against *current* rows
  total <= balance ?                             <- else insufficient funds, nothing written
  INSERT purchase, INSERT lines, UPDATE balance
COMMIT
"""
import hashlib
import json

from . import db


class PurchaseError(Exception):
    status = 400


class IdempotencyConflict(PurchaseError):
    status = 409


class InvalidItems(PurchaseError):
    status = 422


class InsufficientFunds(PurchaseError):
    status = 402


def request_hash(account_id: str, item_ids: list[str]) -> str:
    canonical = json.dumps({"account": account_id, "items": sorted(set(item_ids))}, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def execute(conn, account_id: str, item_ids: list[str], idempotency_key: str) -> tuple[dict, bool]:
    """Returns (receipt, replayed). Raises PurchaseError subclasses; nothing is written on error."""
    if not idempotency_key or not item_ids:
        raise InvalidItems("item_ids and idempotency_key are required")
    wanted = sorted(set(item_ids))
    h = request_hash(account_id, wanted)

    with conn.transaction():
        account = conn.execute("SELECT * FROM accounts WHERE id = %s FOR UPDATE", (account_id,)).fetchone()
        if account is None:
            raise InvalidItems(f"unknown account {account_id}")

        prior = conn.execute("SELECT * FROM purchases WHERE idempotency_key = %s", (idempotency_key,)).fetchone()
        if prior is not None:
            if prior["request_hash"] != h:
                raise IdempotencyConflict("idempotency key already used for a different basket")
            return receipt(conn, prior["id"]), True

        rows = conn.execute("SELECT * FROM items WHERE id = ANY(%s)", (wanted,)).fetchall()
        by_id = {r["id"]: r for r in rows}
        owned = db.owned_item_ids(conn, account_id)
        problems = []
        for item_id in wanted:
            item = by_id.get(item_id)
            if item is None:
                problems.append(f"{item_id}: unknown item")
            elif item["storefront"] != account["storefront"] or item["currency"] != account["currency"]:
                problems.append(f"{item_id}: listed on the {item['storefront']} storefront in {item['currency']}, "
                                f"account is on {account['storefront']} in {account['currency']}")
            elif not item["available"]:
                problems.append(f"{item_id}: no longer available")
            elif item_id in owned:
                problems.append(f"{item_id}: already owned")
        if problems:
            raise InvalidItems("; ".join(problems))

        total = sum(by_id[i]["price_minor"] for i in wanted)
        if total > account["balance_minor"]:
            raise InsufficientFunds(
                f"basket costs {total} minor units but balance is {account['balance_minor']}")

        new_balance = account["balance_minor"] - total
        purchase_id = conn.execute(
            "INSERT INTO purchases (account_id, idempotency_key, request_hash, currency, total_minor, balance_after_minor) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (account_id, idempotency_key, h, account["currency"], total, new_balance)).fetchone()["id"]
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO purchase_lines (purchase_id, item_id, price_minor) VALUES (%s, %s, %s)",
                            [(purchase_id, i, by_id[i]["price_minor"]) for i in wanted])
        conn.execute("UPDATE accounts SET balance_minor = %s WHERE id = %s", (new_balance, account_id))
        return receipt(conn, purchase_id), False


def receipt(conn, purchase_id: int) -> dict | None:
    p = conn.execute("SELECT * FROM purchases WHERE id = %s", (purchase_id,)).fetchone()
    if p is None:
        return None
    lines = conn.execute(
        "SELECT pl.item_id, i.name, pl.price_minor FROM purchase_lines pl JOIN items i ON i.id = pl.item_id "
        "WHERE pl.purchase_id = %s ORDER BY pl.item_id", (purchase_id,)).fetchall()
    return {**p, "lines": lines}
