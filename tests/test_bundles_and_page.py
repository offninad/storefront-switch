from app import bundles, config, db, search

PHOTO = {"id": "p", "name": "Photo", "category": "", "description": "", "price_minor": 29900, "currency": "INR"}
MAPS = {"id": "m", "name": "Maps", "category": "", "description": "", "price_minor": 20100, "currency": "INR"}
FISH = {"id": "f", "name": "Fish", "category": "", "description": "", "price_minor": 14900, "currency": "INR"}
FILTERS = {"id": "g", "name": "Filters", "category": "", "description": "", "price_minor": 9900, "currency": "INR"}


def test_bundle_prefers_smallest_remaining_then_relevance_then_fewer_items():
    items = [PHOTO, MAPS, FISH, FILTERS]
    scores = {"p": 0.5, "m": 0.6, "f": 0.9, "g": 0.4}
    best = bundles.suggest(items, scores, 50000, threshold=0.3)[0]
    assert [i["id"] for i in best.items] == ["p", "m"] and best.remaining_minor == 0  # exact fit wins over higher relevance
    # same remaining balance: stronger average relevance wins
    a = {"id": "a", "price_minor": 10000, "name": "", "category": "", "description": ""}
    b = {"id": "b", "price_minor": 10000, "name": "", "category": "", "description": ""}
    assert bundles.suggest([a, b], {"a": 0.4, "b": 0.8}, 10000)[0].items[0]["id"] == "b"
    # same remaining and same average relevance: fewer items wins
    c = {"id": "c", "price_minor": 5000, "name": "", "category": "", "description": ""}
    d = {"id": "d", "price_minor": 5000, "name": "", "category": "", "description": ""}
    assert len(bundles.suggest([a, c, d], {"a": 0.6, "c": 0.6, "d": 0.6}, 10000)[0].items) == 1


def test_threshold_keeps_cheap_unrelated_item_out_even_when_price_fits():
    items = [PHOTO, FISH]
    scores = {"p": 0.5, "f": 0.1}
    best = bundles.suggest(items, scores, 50000, threshold=0.3)[0]
    assert [i["id"] for i in best.items] == ["p"] and best.remaining_minor == 20100  # credit honestly left unused
    assert bundles.suggest(items, scores, 50000, threshold=0.6) == []


def test_real_rankers_on_seeded_catalog(conn):
    """Uses the real local model: the demo query must produce the seeded exact fit."""
    account = db.fetch_account(conn, config.ACCOUNT_ID)
    items = db.purchasable_items(conn, account)
    assert all(i["storefront"] == "IN" and i["currency"] == "INR" and i["available"] for i in items)
    scores = search.EmbeddingRanker(db.fetch_items(conn)).score("edit photos and use maps without internet")
    best = bundles.suggest(items, scores, account["balance_minor"])[0]
    assert sorted(i["id"] for i in best.items) == ["in-maps-atlas", "in-photo-lumen"]
    assert best.remaining_minor == 0
    kw = search.KeywordRanker(items).score("make my pictures look nicer")
    assert max(kw.values()) == 0.0  # no shared token: the baseline has nothing to grab here


def test_page_renders_first_screen_and_low_balance_guidance(client, conn):
    html = client.get("/").text
    assert "Independent prototype" in html and "Store credit still unspent" in html
    assert "Cancelled subscription still in its paid period" in html
    html = client.get("/", params={"q": "edit photos and use maps without internet"}).text
    assert "Exact fit" in html and "Buy with store credit" in html
    # drop the balance below the cheapest item (7900) and the Apple guidance appears
    conn.execute("UPDATE accounts SET balance_minor = 5000 WHERE id = %s", (config.ACCOUNT_ID,))
    conn.commit()
    html = client.get("/").text
    assert "Balance below the cheapest item" in html and config.SUPPORT_URL in html
