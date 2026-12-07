"""Small synthetic evaluation: hit@3 for both rankers over the 10 hand-labeled queries.
Runs on the seeded catalog without a database. Writes eval/results.md and prints it."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run from anywhere: python eval/run_eval.py

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

from app import config, search, seed  # noqa: E402

HERE = Path(__file__).parent
queries = json.loads((HERE / "queries.json").read_text())["queries"]
items = [i for i in seed.CATALOG if i["storefront"] == "IN" and i["available"]]  # the purchasable set at seed time
rankers = [search.EmbeddingRanker(items), search.KeywordRanker(items)]

rows, hits, real_hits = [], {r.name: 0 for r in rankers}, {r.name: 0 for r in rankers}
for q in queries:
    row = {"query": q["query"], "relevant": q["relevant"]}
    for r in rankers:
        top3 = search.ranked(items, r.score(q["query"]))[:3]
        hit = any(i["id"] in q["relevant"] for i, _ in top3)
        real = any(i["id"] in q["relevant"] and s > 0 for i, s in top3)  # a zero-score item is only there by tie-break
        hits[r.name] += hit
        real_hits[r.name] += real
        row[r.name] = ([i["id"] for i, _ in top3], hit, real)
    rows.append(row)

n = len(queries)
out = ["# Search evaluation (small, synthetic)", "",
       f"{n} hand-labeled queries written before tuning; catalog of {len(items)} purchasable India-storefront items; "
       f"metric = at least one labeled-relevant item in the top 3. Model: `{config.EMBEDDING_MODEL}`.", "",
       "| ranker | hit@3 (mechanical) | hit@3 with a non-zero score |", "|---|---|---|"]
out += [f"| {name} | {h}/{n} | {real_hits[name]}/{n} |" for name, h in hits.items()]
out += ["", "| query | relevant | semantic top 3 | hit | keyword top 3 | hit |", "|---|---|---|---|---|---|"]
for r in rows:
    mark = lambda h, real: ("Y" if real else "Y*") if h else "N"
    out.append(f"| {r['query']} | {', '.join(r['relevant'])} | {', '.join(r['semantic'][0])} | {mark(*r['semantic'][1:])} "
               f"| {', '.join(r['keyword'][0])} | {mark(*r['keyword'][1:])} |")
diff = [r for r in rows if r["semantic"][1] != r["keyword"][1]]
out += ["", "Example where the rankers differ: " + (
    f"**{diff[0]['query']}** (relevant: {', '.join(diff[0]['relevant'])}). Semantic top 3: {', '.join(diff[0]['semantic'][0])}; "
    f"keyword top 3: {', '.join(diff[0]['keyword'][0])}." if diff else "none in this run.")]
out += ["", "Y* = the only relevant item in the top 3 had a score of 0, so it is there by the price tie-break, not because the "
        "ranker found it. This is a 10-query synthetic check on an invented catalog, not a benchmark."]
text = "\n".join(out)
(HERE / "results.md").write_text(text + "\n")
print(text)
