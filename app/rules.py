"""The subset of Apple's 'change country or region' checklist that this prototype models.

Modeled (from https://support.apple.com/en-us/118283):
  R1  Remaining store-credit balance must be spent (balance == 0).
  R2  If the balance is below the cheapest single item, Apple's guidance is to contact
      Apple Support to clear it. We surface that guidance; we never clear it ourselves.
  R3  Subscriptions must be cancelled AND their paid period must have ended.
Not modeled: pending refunds, pre-orders, rentals, Season Passes, memberships, Family Sharing,
having a payment method for the new region, content availability after the move.
"""
from dataclasses import dataclass, asdict
from datetime import datetime

from . import db


@dataclass
class Blocker:
    code: str
    title: str
    detail: str
    clears_at: datetime | None = None  # when the rule clears by itself, if ever


def blockers(conn, account: dict, subscriptions: list[dict], now: datetime) -> list[Blocker]:
    found: list[Blocker] = []
    if account["balance_minor"] > 0:
        found.append(Blocker(
            "balance", "Store credit still unspent",
            f"{money(account['balance_minor'], account['currency'])} remains on the "
            f"{account['storefront']} storefront. Credit does not move between storefronts, so it has to be spent here first."))
    for sub in subscriptions:
        if sub["auto_renew"]:
            found.append(Blocker(
                "subscription-active", f"Subscription still renewing: {sub['name']}",
                "Cancel it, then wait for the current paid period to end."))
        elif sub["period_end"] > now:
            found.append(Blocker(
                "subscription-period", f"Cancelled subscription still in its paid period: {sub['name']}",
                f"Auto-renew is off, but the period runs until {sub['period_end']:%d %b %Y}. "
                "The storefront cannot change until then.",
                clears_at=sub["period_end"]))
    return found


def eligibility(conn, account_id: str, now: datetime) -> dict:
    account = db.fetch_account(conn, account_id)
    subs = conn.execute("SELECT * FROM subscriptions WHERE account_id = %s ORDER BY id", (account_id,)).fetchall()
    found = blockers(conn, account, subs, now)
    return {
        "account": account,
        "as_of": now,
        "blockers": [asdict(b) for b in found],
        "ready": not found,
        "status": "ready under modeled rules" if not found else f"not ready: {len(found)} blocker{'s' if len(found) != 1 else ''}",
    }


def money(minor: int, currency: str) -> str:
    symbol = {"INR": "₹", "USD": "$"}.get(currency, currency + " ")
    return f"{symbol}{minor // 100:,}.{minor % 100:02d}"
