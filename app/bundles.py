"""Bundle selection is ordinary code: enumerate, filter, sort. No model involved.

Order of preference: smallest remaining balance, then strongest average relevance, then fewer items.
Only items at or above the relevance threshold may enter a bundle, so a cheap unrelated item
cannot sneak in just because its price happens to fit.
"""
from dataclasses import dataclass
from itertools import combinations

from . import config


@dataclass
class Bundle:
    items: list[dict]
    scores: list[float]
    total_minor: int
    remaining_minor: int
    avg_relevance: float


def suggest(items: list[dict], scores: dict[str, float], balance_minor: int,
            threshold: float = config.RELEVANCE_THRESHOLD, max_items: int = config.MAX_BUNDLE_ITEMS,
            limit: int = 3) -> list[Bundle]:
    relevant = [i for i in items if scores.get(i["id"], 0.0) >= threshold and i["price_minor"] <= balance_minor]
    found: list[Bundle] = []
    for n in range(1, max_items + 1):
        for combo in combinations(relevant, n):
            total = sum(i["price_minor"] for i in combo)
            if total > balance_minor:
                continue
            s = [scores[i["id"]] for i in combo]
            found.append(Bundle(list(combo), s, total, balance_minor - total, sum(s) / n))
    found.sort(key=lambda b: (b.remaining_minor, -b.avg_relevance, len(b.items)))
    return found[:limit]
