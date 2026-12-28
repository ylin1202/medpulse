"""
Evaluate fact-check retrieval on data/factcheck_eval.json (hand-written queries for 60
randomly sampled claims, plus unrelated queries that should return nothing).

Calls the production search() without Gemini. Read-only.
Usage (inside the ai-service container): python scripts/eval_factcheck_retrieval.py
"""
import asyncio
import hashlib
import json
import statistics
import time

import asyncpg

from app.core.config import settings
from app.services.factcheck_service import factcheck_service


async def main():
    # Retrieval only: never call the external LLM
    factcheck_service.gemini_client = None
    with open("data/factcheck_eval.json", encoding="utf-8") as f:
        cases = json.load(f)

    pool = await asyncpg.create_pool(**settings.asyncpg_dsn_dict)
    print("Database:", await pool.fetchval("SELECT current_database()"),
          "| rows:", await pool.fetchval("SELECT COUNT(*) FROM factcheck_vectors"))
    latencies = []
    for case in cases:
        start = time.perf_counter()
        result = await factcheck_service.search(case["query"], pool)
        latencies.append((time.perf_counter() - start) * 1000)
        if not result["found"] and "No relevant" not in result["message"]:
            raise RuntimeError(result["message"])
        claim = result["data"][0]["claim"] if result["found"] else None
        case["result"] = hashlib.md5(claim.encode()).hexdigest() if claim else None
        case["claim"] = claim
    await pool.close()

    for split in ("calibration", "holdout"):
        for style in ("question", "keywords", "unrelated"):
            group = [c for c in cases if c["split"] == split and c["style"] == style]
            correct = sum(c["result"] == c["expected_claim_md5"] for c in group)
            nothing = sum(c["result"] is None and c["expected_claim_md5"] is not None for c in group)
            print(f"{split:<12}{style:<10} correct={correct}/{len(group)} "
                  f"wrong claim={len(group) - correct - nothing} nothing returned={nothing}")
    print(f"Median latency (embedding + SQL): {statistics.median(latencies):.1f} ms")

    print("\nHoldout errors:")
    for c in cases:
        if c["split"] == "holdout" and c["result"] != c["expected_claim_md5"]:
            print(f"  [{c['style']}] {c['query']!r} -> {(c['claim'] or 'nothing')[:90]!r}")


if __name__ == "__main__":
    asyncio.run(main())
