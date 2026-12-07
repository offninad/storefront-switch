"""Storefront Switch: one page, a JSON purchase endpoint, and nothing else.

GET  /                 the page (query params: q, at, receipt, error)
POST /purchase         HTML form -> purchase.execute -> redirect back with the receipt id
POST /api/purchases    JSON {item_ids, idempotency_key} -> receipt (201 new, 200 replay, 402/409/422 errors)
GET  /api/eligibility  blockers as of ?at=
POST /reset            reseed the database
"""
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from . import bundles, config, db, purchase, rules, search

app = FastAPI(title="Storefront Switch (independent prototype)")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
templates.env.filters["money"] = rules.money

_embedder: search.EmbeddingRanker | None = None


def embedder(items: list[dict]) -> search.EmbeddingRanker:
    """Catalog text is static, so embed it once per process and reuse."""
    global _embedder
    if _embedder is None or _embedder.ids != [i["id"] for i in items]:
        _embedder = search.EmbeddingRanker(items)
    return _embedder


def parse_clock(at: str | None) -> datetime:
    if not at:
        return config.DEMO_NOW
    dt = datetime.fromisoformat(at)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def recommendation(conn, account: dict, q: str) -> dict:
    """Filter to purchasable items, rank with both rankers, pick bundles from the semantic scores."""
    purchasable = db.purchasable_items(conn, account)
    semantic = embedder(db.fetch_items(conn)).score(q)
    keyword = search.KeywordRanker(purchasable).score(q)
    sem_ranked = search.ranked(purchasable, semantic)
    excluded = [(i, s) for i, s in sem_ranked if s < config.RELEVANCE_THRESHOLD][:3]
    return {
        "query": q,
        "semantic": sem_ranked[:6],
        "keyword": search.ranked(purchasable, keyword)[:6],
        "bundles": bundles.suggest(purchasable, semantic, account["balance_minor"]),
        "excluded": excluded,
        "relevant_count": sum(1 for _, s in sem_ranked if s >= config.RELEVANCE_THRESHOLD),
    }


@app.get("/", response_class=HTMLResponse)
def index(request: Request, q: str = "", at: str | None = None, receipt: int | None = None, error: str = ""):
    with db.connect() as conn:
        now = parse_clock(at)
        elig = rules.eligibility(conn, config.ACCOUNT_ID, now)
        account = elig["account"]
        purchasable = db.purchasable_items(conn, account)
        cheapest = min((i["price_minor"] for i in purchasable), default=None)
        ctx = {
            "request": request, "config": config, "now": now, "at": at, "elig": elig, "account": account,
            "balance": account["balance_minor"], "q": q.strip(), "error": error,
            "low_balance": cheapest is not None and 0 < account["balance_minor"] < cheapest,
            "cheapest": cheapest,
            "rec": recommendation(conn, account, q.strip()) if q.strip() and account["balance_minor"] > 0 else None,
            "receipt": purchase.receipt(conn, receipt) if receipt else None,
            "idempotency_key": f"web-{uuid.uuid4()}",
            "examples": ["edit photos and use maps without internet", "learn to play guitar",
                         "something to help me fall asleep"],
            "jump_to": next((b["clears_at"] for b in elig["blockers"] if b.get("clears_at")), None),
        }
        return templates.TemplateResponse(request, "index.html", ctx)


@app.post("/purchase")
def purchase_form(q: str = Form(""), at: str = Form(""), idempotency_key: str = Form(...),
                  item_ids: list[str] = Form(...)):
    params = {"q": q, "at": at}
    with db.connect() as conn:
        try:
            rec, _ = purchase.execute(conn, config.ACCOUNT_ID, item_ids, idempotency_key)
            params["receipt"] = rec["id"]
        except purchase.PurchaseError as e:
            params["error"] = str(e)
    return RedirectResponse("/?" + urlencode({k: v for k, v in params.items() if v}), status_code=303)


class PurchaseRequest(BaseModel):
    item_ids: list[str]
    idempotency_key: str


@app.post("/api/purchases")
def purchase_api(body: PurchaseRequest, at: str | None = None):
    with db.connect() as conn:
        try:
            rec, replayed = purchase.execute(conn, config.ACCOUNT_ID, body.item_ids, body.idempotency_key)
        except purchase.PurchaseError as e:
            return JSONResponse({"error": type(e).__name__, "detail": str(e)}, status_code=e.status)
        elig = rules.eligibility(conn, config.ACCOUNT_ID, parse_clock(at))
        return JSONResponse(
            {"replayed": replayed, "receipt": _json(rec), "balance_minor": elig["account"]["balance_minor"],
             "blockers": _json(elig["blockers"]), "status": elig["status"]},
            status_code=200 if replayed else 201)


@app.get("/api/eligibility")
def eligibility_api(at: str | None = None):
    with db.connect() as conn:
        e = rules.eligibility(conn, config.ACCOUNT_ID, parse_clock(at))
        return {"as_of": e["as_of"].isoformat(), "status": e["status"], "ready": e["ready"],
                "balance_minor": e["account"]["balance_minor"], "blockers": _json(e["blockers"])}


@app.post("/reset")
def reset():
    with db.connect() as conn:
        db.reset(conn)
    return RedirectResponse("/", status_code=303)


def _json(value):
    if isinstance(value, dict):
        return {k: _json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json(v) for v in value]
    if isinstance(value, datetime):
        return value.isoformat()
    return value
