"""
Evaluate the cosine threshold (COSINE_THRESHOLD) for the hybrid-search fallback.

Runs the production retrieval functions over data/retrieval_eval.json, sweeps
thresholds on the 'calibration' split, and reports the one in use on both splits.
Read-only. Usage (inside the ai-service container): python scripts/calibrate_retrieval_threshold.py
"""
import asyncio
import json

import asyncpg
from sentence_transformers import SentenceTransformer

from app.agent.database import (
    COSINE_THRESHOLD,
    hybrid_search_fallback_async,
    query_medical_metrics_async,
)
from app.core.config import settings


async def retrieve(cases):
    """Attach the fused top-1 label and scores to every labelled query."""
    model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
    pool = await asyncpg.create_pool(**settings.asyncpg_dsn_dict)
    print("Database:", await pool.fetchval("SELECT current_database()"))
    for case in cases:
        if await query_medical_metrics_async([case["query"]], pool):
            raise ValueError(f"{case['query']!r} is an exact SQL match and never reaches the fallback")
        embedding = model.encode(case["query"]).tolist()
        best = (await hybrid_search_fallback_async(case["query"], embedding, pool, top_k=1))[0]
        case.update(label=best["metric_label"], rrf=best["rrf_score"], cosine=best["cosine_similarity"])
    await pool.close()


def evaluate(cases, accept):
    """A returned metric is correct only if it equals the expected one."""
    returned = [c for c in cases if accept(c)]
    correct = sum(c["label"] == c["expected"] for c in returned)
    positives = sum(c["expected"] is not None for c in cases)
    negatives = [c for c in cases if c["expected"] is None]
    precision = correct / len(returned) if returned else 0.0
    recall = correct / positives
    f1 = 2 * precision * recall / (precision + recall) if correct else 0.0
    rejected = sum(not accept(c) for c in negatives) / len(negatives)
    return precision, recall, f1, rejected


def report(name, metrics):
    print(f"{name:<34} precision={metrics[0]:.3f} recall={metrics[1]:.3f} "
          f"F1={metrics[2]:.3f} negatives rejected={metrics[3]:.3f}")


async def main():
    with open("data/retrieval_eval.json", encoding="utf-8") as f:
        cases = json.load(f)
    await retrieve(cases)
    calibration = [c for c in cases if c["split"] == "calibration"]
    holdout = [c for c in cases if c["split"] == "holdout"]
    print(f"calibration={len(calibration)} holdout={len(holdout)}\n\nCalibration sweep:")

    grid = [t / 100 for t in range(20, 91)]
    scores = {t: evaluate(calibration, lambda c, t=t: c["cosine"] >= t) for t in grid}
    for t in grid[::5]:
        report(f"  cosine >= {t:.2f}", scores[t])
    best = max(grid, key=lambda t: scores[t][2])
    chosen = COSINE_THRESHOLD
    print(f"\nBest calibration F1 at cosine >= {best:.2f}; in use: {chosen:.2f}\n")

    for name, split in (("calibration", calibration), ("holdout", holdout)):
        report(f"{name}: old RRF >= 0.0163", evaluate(split, lambda c: c["rrf"] >= 0.0163))
        report(f"{name}: cosine >= {chosen:.2f}", evaluate(split, lambda c: c["cosine"] >= chosen))

    print("\nHoldout errors at the threshold in use:")
    for c in sorted(holdout, key=lambda c: -c["cosine"]):
        accepted = c["cosine"] >= chosen
        if (accepted and c["label"] != c["expected"]) or (not accepted and c["expected"]):
            print(f"  {'ACCEPT' if accepted else 'reject'} {c['cosine']:.3f} {c['query']!r} -> "
                  f"{c['label']} (expected {c['expected']})")


if __name__ == "__main__":
    asyncio.run(main())
