"""Two rankers over item text. Both return {item_id: score}; higher is better.

KeywordRanker  - plain token overlap. The baseline.
EmbeddingRanker - sentence-transformers/all-MiniLM-L6-v2, cosine similarity, runs locally.
"""
import re

import numpy as np

from . import config

STOPWORDS = set("a an and the to of for with my me i in on at is are be it this that without no "
                "some something what which how can do use using get make".split())


def tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS}


def item_text(item: dict) -> str:
    return f"{item['name']}. {item['category']}. {item['description']}"


class KeywordRanker:
    name = "keyword"

    def __init__(self, items: list[dict]):
        self.docs = {i["id"]: tokens(item_text(i)) for i in items}

    def score(self, query: str) -> dict[str, float]:
        q = tokens(query)
        if not q:
            return {k: 0.0 for k in self.docs}
        return {k: len(q & d) / len(q) for k, d in self.docs.items()}


class EmbeddingRanker:
    name = "semantic"

    def __init__(self, items: list[dict], model_name: str = config.EMBEDDING_MODEL):
        from sentence_transformers import SentenceTransformer  # heavy import, keep it lazy
        self.model = SentenceTransformer(model_name)
        self.ids = [i["id"] for i in items]
        self.matrix = self.model.encode([item_text(i) for i in items], normalize_embeddings=True)

    def score(self, query: str) -> dict[str, float]:
        q = self.model.encode([query], normalize_embeddings=True)[0]
        sims = self.matrix @ q  # cosine, because both sides are unit vectors
        return {item_id: float(s) for item_id, s in zip(self.ids, sims)}


def ranked(items: list[dict], scores: dict[str, float]) -> list[tuple[dict, float]]:
    """Items ordered by score, restricted to `items` (the purchasable subset)."""
    return sorted(((i, scores.get(i["id"], 0.0)) for i in items), key=lambda p: (-p[1], p[0]["price_minor"], p[0]["id"]))
