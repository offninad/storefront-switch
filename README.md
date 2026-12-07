# Storefront Switch

An independent, one-day prototype. A student moves from India to the US with ₹500 of redeemed store
credit and wants two answers: *what can I still buy with it*, and *what still blocks changing my
storefront*. Everything here is a local simulation over fictional accounts, items, prices and
transactions. It is not affiliated with Apple, cannot access an Apple Account, cannot change a real
storefront, and never converts credit between currencies.

![search screen](docs/screen-search.png)

## Stack

Python 3.12 · FastAPI · PostgreSQL 17 · psycopg 3 · pytest · one Jinja page, no frontend build ·
`sentence-transformers/all-MiniLM-L6-v2` for semantic search (downloads once, then runs offline).

## Start it

```bash
cd storefront-switch
python3 -m venv ~/.venvs/storefront-switch && source ~/.venvs/storefront-switch/bin/activate
pip install -r requirements.txt            # first run also downloads the ~90 MB MiniLM model

scripts/pg_local.sh start                  # throwaway PostgreSQL 17 on 127.0.0.1:5433, no Docker
                                           # (or point DATABASE_URL at any Postgres you already run)
python -c "from app import db; c = db.connect(); db.reset(c)"    # schema + seed
uvicorn app.main:app --port 8000           # http://localhost:8000
```

Tests and the search evaluation:

```bash
DATABASE_URL=postgresql://postgres@127.0.0.1:5433/storefront_switch_test pytest -q
python eval/run_eval.py                    # writes eval/results.md
```

Defaults: `DATABASE_URL=postgresql://postgres@127.0.0.1:5433/storefront_switch`. Set
`HF_HUB_OFFLINE=1` after the first run to stop the model loader checking the network.

## 90-second demo

1. **Open `/`** (10 s). Account on the India storefront, destination United States, ₹500.00 credit.
   Status: *Not ready: 2 blockers*, each listed separately: unspent credit, and a cancelled
   subscription whose paid period runs to 20 Dec 2026. The demo clock is fixed at 7 Dec 2026, so
   this screen reads the same next month.
2. **Search "edit photos and use maps without internet"** (25 s). Both rankers run over only the
   purchasable items (India, INR, available, not owned). Semantic puts Atlas Offline Maps (0.50),
   Lingo Translator (0.46) and Lumen Photo Editor (0.32) on top; keyword matches two words and
   zero-scores the rest. The suggested basket is Lumen ₹299 + Atlas ₹201 = ₹500.00, remaining
   ₹0.00: the seeded exact fit. The three closest excluded items are shown with their scores so the
   0.30 threshold is visible.
3. **Try "learn to play guitar"** (15 s). One relevant item at ₹349. The ₹149 fishing game scores
   0.24 and is excluded, so the honest answer leaves ₹151 unused rather than padding the basket.
4. **Buy the photo + maps basket** (20 s). The form posts two item ids and an idempotency key. The
   server re-reads prices, locks the account row, writes the purchase, two lines and the new balance
   in one transaction, and redirects to the receipt. Blockers recompute: *Not ready: 1 blocker*.
   Paste the curl on the receipt into a terminal: same receipt back, HTTP 200, `replayed: true`.
5. **Click "recompute as of 20 Dec 2026"** (10 s). Same rules, later clock: *Ready under modeled rules*.
6. **Reset demo data** (footer) to run it again. To see the low-balance guidance, set the balance
   to e.g. 5000 paise in psql and reload: the page quotes Apple's advice and links the support page.

## What a purchase does, HTTP request to committed transaction

`POST /api/purchases {"item_ids": [...], "idempotency_key": "..."}` → [app/purchase.py](app/purchase.py)

```
hash = sha256(account + sorted item ids)
BEGIN
  SELECT * FROM accounts WHERE id=? FOR UPDATE        -- serialises every purchase on this account
  SELECT * FROM purchases WHERE idempotency_key=?      -- seen before? same hash → return stored receipt (200)
                                                      --               different hash → 409, nothing written
  SELECT * FROM items WHERE id = ANY(?)                -- validate storefront, currency, availability,
                                                      -- ownership against CURRENT rows, not the browser's
  total <= balance ?                                   -- else 402, nothing written
  INSERT purchases; INSERT purchase_lines; UPDATE accounts SET balance_minor = balance - total
COMMIT                                                 -- receipt, lines and balance land together or not at all
```

Money is `BIGINT` minor units (paise, cents) with a `CHECK (balance_minor >= 0)` as a last line of
defence. Two concurrent requests for the last funds queue on the row lock; the second one re-reads
the already-reduced balance and gets 402.

## Why the work is split this way

- **Semantic search decides relevance** because the question is fuzzy ("make my pictures look nicer"
  shares no token with "retouch, crop and colour-grade photos") and a small local embedding model
  handles paraphrase well enough for a 24-item catalog. It only produces scores.
- **Ordinary code decides the bundle** because the rules are exact and must be explainable: filter
  to purchasable, drop anything under the 0.30 threshold, enumerate every combination of up to three
  items, sort by (remaining balance, −average relevance, item count). 24 items is at most 2,324
  combinations, so brute force is the simplest correct thing. No model is ever asked to do arithmetic.
- **PostgreSQL decides financial correctness** because overspend, duplicate charges and partial
  writes are concurrency problems, and a row lock inside a transaction solves all three in a way a
  test can prove. Idempotency lives in the same transaction as the money, so a replay can never
  observe a half-written purchase.

## One design tradeoff

Idempotency is scoped to the account row lock rather than to a unique index on the key alone.
Checking the key *after* acquiring `FOR UPDATE` makes concurrent duplicate submits serialise
cleanly (the second sees the first's row and replays) without catching a unique-violation
exception and re-reading. The cost is that every purchase for one account is fully serialised,
even ones that could not conflict. For one student clicking one button that is the right trade;
for a high-volume account you would move to per-key advisory locks or an insert-first pattern.

## Rules modeled, and the exact limits

Inspiration: Apple Support, [Change your Apple Account country or region](https://support.apple.com/en-us/118283).
This prototype models three items from that checklist:

| Rule | How it is modeled |
|---|---|
| Spend your remaining balance first | Blocker while `balance_minor > 0` |
| Balance smaller than any single item: contact Apple Support to clear it | Page shows that guidance with the link when `0 < balance < cheapest purchasable item`. It never clears anything itself. |
| Cancel subscriptions, then wait until the end of the subscription period | Blocker while `auto_renew` is on; blocker with a clear date while the paid period has not ended on the demo clock |

A cleared account is described as **"ready under modeled rules"**, never as eligible.

Not modeled, and deliberately out of scope: authentication, any live Apple integration, pending
refunds, pre-orders, rentals, Season Passes, memberships, Family Sharing, having a payment method in
the new region, content availability after a move, exchange rates, real payments, taxes, cloud
deployment. One account, two storefronts, 28 fictional items (24 purchasable on IN, one unavailable,
three US listings), one subscription. The catalog is embedded once per process in memory.

## Search evaluation (small, synthetic)

Ten queries were hand-labeled in [eval/queries.json](eval/queries.json) before the threshold or
catalog text was touched; seven are paraphrases with little or no keyword overlap. Metric: a
labeled-relevant item in the top 3 over the 24 purchasable items. Full table in
[eval/results.md](eval/results.md).

| ranker | hit@3 | hit@3 where the hit item scored > 0 |
|---|---|---|
| semantic (MiniLM cosine) | 9/10 | 9/10 |
| keyword (token overlap) | 8/10 | 7/10 |

Where they differ: **"stop procrastinating while studying"** (relevant: Deep Focus Timer, Recall
Flashcards). Semantic top 3: flashcards, budget, focus. Keyword top 3: three zero-score items in
price order. The semantic miss is **"what is in the night sky tonight"**: Orbit Star Chart ranks
below an album called *Late Night Raga*; keyword happens to hit it on the word "sky". The keyword
8/10 includes one hit that is pure tie-break luck (a ₹99 relevant item sorted into a top 3 of
zero scores). Ten queries on an invented catalog says the embedding handles paraphrase and the
baseline does not; it does not say anything about production search.

## Verified results (run 2026-12-07 on macOS, Python 3.12.7, PostgreSQL 17.12)

- `pytest -q` → **13 passed in 2.5 s**, all against PostgreSQL: replayed request returns the original
  receipt and charges once; same key with a different basket → 409; two concurrent requests for the
  last funds → exactly one 201 and one 402, one purchase row; wrong-storefront item → 422 and nothing
  written; zero balance still leaves the subscription blocker, and the same rules return "ready" on the
  later clock; bundle ordering and threshold on synthetic scores; real model produces the exact fit.
- `python eval/run_eval.py` → the table above.
- Demo over HTTP: `/api/eligibility` → 2 blockers; purchase of `in-photo-lumen` + `in-maps-atlas` →
  201, total 50000, balance 0; replay → 200 `replayed: true`, same receipt id; conflicting basket →
  409; `us-maps-atlas` → 422; `/api/eligibility?at=2026-12-21T00:00:00+00:00` → ready under modeled rules.
  The HTML form path redirects to the same receipt. Screenshots in [docs/](docs/).

## Layout

```
app/config.py     every tunable: demo clock, threshold, model, DB URL
app/schema.sql    six tables, money as BIGINT minor units
app/seed.py       the fictional account, subscription and catalog
app/rules.py      blockers + "ready under modeled rules"
app/search.py     EmbeddingRanker and KeywordRanker
app/bundles.py    enumerate / filter / sort
app/purchase.py   the one write path (transaction + row lock + idempotency)
app/main.py       routes and page assembly
app/templates/index.html
tests/            integration tests against PostgreSQL
eval/             10 labeled queries, runner, results
```
