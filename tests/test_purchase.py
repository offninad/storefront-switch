"""Integration tests: every one of these runs against PostgreSQL."""
import threading
from concurrent.futures import ThreadPoolExecutor

from app import config, db, purchase, rules
from tests.conftest import NOW, AFTER_SUB

EXACT_FIT = ["in-photo-lumen", "in-maps-atlas"]  # 29900 + 20100 = 50000


def post(client, key, items):
    return client.post("/api/purchases", json={"idempotency_key": key, "item_ids": items})


def test_purchase_persists_receipt_lines_and_balance_atomically(client, conn, balance):
    r = post(client, "k1", EXACT_FIT)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["replayed"] is False
    assert body["receipt"]["total_minor"] == 50000
    assert [l["item_id"] for l in body["receipt"]["lines"]] == sorted(EXACT_FIT)
    assert balance() == 0 == body["balance_minor"]
    assert conn.execute("SELECT count(*) AS n FROM purchase_lines").fetchone()["n"] == 2


def test_replayed_request_returns_original_receipt_without_charging_twice(client, balance):
    first = post(client, "replay-key", ["in-sleep"])
    again = post(client, "replay-key", ["in-sleep"])
    assert first.status_code == 201 and again.status_code == 200
    assert again.json()["replayed"] is True
    assert again.json()["receipt"]["id"] == first.json()["receipt"]["id"]
    assert balance() == 50000 - 8900  # charged exactly once
    # order of item ids does not change the payload identity
    assert post(client, "k2", ["in-focus", "in-noise"]).status_code == 201
    assert post(client, "k2", ["in-noise", "in-focus"]).status_code == 200


def test_same_key_different_basket_is_a_conflict(client, balance):
    assert post(client, "same-key", ["in-sleep"]).status_code == 201
    r = post(client, "same-key", ["in-focus"])
    assert r.status_code == 409
    assert r.json()["error"] == "IdempotencyConflict"
    assert balance() == 50000 - 8900


def test_concurrent_purchases_cannot_overspend(client, conn, balance):
    """Two baskets, each affordable alone (34900 and 29900), not together. Exactly one commits."""
    barrier = threading.Barrier(2)

    def buy(key, items):
        barrier.wait()  # both requests hit the server at the same moment
        return post(client, key, items)

    with ThreadPoolExecutor(2) as pool:
        a = pool.submit(buy, "race-a", ["in-guitar"])
        b = pool.submit(buy, "race-b", ["in-photo-lumen"])
        codes = sorted([a.result().status_code, b.result().status_code])
    assert codes == [201, 402], codes
    assert balance() in (50000 - 34900, 50000 - 29900)
    assert conn.execute("SELECT count(*) AS n FROM purchases").fetchone()["n"] == 1


def test_wrong_storefront_item_is_rejected_and_nothing_is_written(client, conn, balance):
    r = post(client, "k-us", ["us-maps-atlas"])
    assert r.status_code == 422
    assert "US storefront in USD" in r.json()["detail"]
    assert balance() == 50000
    assert conn.execute("SELECT count(*) AS n FROM purchases").fetchone()["n"] == 0
    # a mixed basket fails as a whole, including the valid INR item
    assert post(client, "k-mixed", ["in-sleep", "us-hiking"]).status_code == 422
    assert balance() == 50000


def test_unavailable_or_owned_items_are_rejected(client, balance):
    assert post(client, "k-old", ["in-scanner"]).status_code == 422
    assert post(client, "k-own", ["in-sleep"]).status_code == 201
    r = post(client, "k-own-again", ["in-sleep"])
    assert r.status_code == 422 and "already owned" in r.json()["detail"]
    assert balance() == 50000 - 8900


def test_zero_balance_still_leaves_subscription_blocker(client, conn):
    assert post(client, "k-exact", EXACT_FIT).status_code == 201
    e = rules.eligibility(conn, config.ACCOUNT_ID, NOW)
    assert e["account"]["balance_minor"] == 0
    assert [b["code"] for b in e["blockers"]] == ["subscription-period"]
    assert e["ready"] is False
    # same rules, later clock: the cancelled subscription's period has ended
    later = rules.eligibility(conn, config.ACCOUNT_ID, AFTER_SUB)
    assert later["blockers"] == [] and later["status"] == "ready under modeled rules"
    api = client.get("/api/eligibility", params={"at": AFTER_SUB.isoformat()}).json()
    assert api["ready"] is True


def test_before_purchase_both_blockers_are_listed_separately(conn):
    e = rules.eligibility(conn, config.ACCOUNT_ID, NOW)
    assert [b["code"] for b in e["blockers"]] == ["balance", "subscription-period"]
    assert e["status"] == "not ready: 2 blockers"


def test_direct_call_rolls_back_on_insufficient_funds(conn, balance):
    try:
        purchase.execute(conn, config.ACCOUNT_ID, ["in-daw"], "k-daw")  # 89900 > 50000
    except purchase.InsufficientFunds:
        pass
    else:
        raise AssertionError("expected InsufficientFunds")
    assert balance() == 50000
    assert conn.execute("SELECT count(*) AS n FROM purchases").fetchone()["n"] == 0
