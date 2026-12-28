"""
Evaluate lab-metric extraction on hand-written notes.

  data/extraction_eval_v2.json   186 notes, fixed before the v2 training data was written (default)
                                 SHA-256 028fb5db67197c2c774061a01a1c0b5e2702eff8d564314b439466d18c3d1087
  data/extraction_eval.json      190 notes, used for the v1 results; kept for before/after comparison

Neither may be used for training or edited after results are known. A metric is expected when the
test itself is named as ordered, awaited or reported; drugs, transfusions and diet do not count.

Same prompt, JSON grammar and stop tokens as the service, at temperature 0. The result file is
rewritten after every note, so an interrupted run keeps the finished notes ("complete": false).

  python scripts/eval_extraction.py run --model model/X.gguf --name finetuned --out DIR [--test-set FILE] [--max-tokens N] [--list-metrics]
  python scripts/eval_extraction.py report DIR

Scoring, per note, on the set of returned names (case-insensitive, duplicates removed):
  model only    a name counts only if it is exactly one of the 20 canonical names
  + aliases     names are first mapped with agent/metric_aliases.py, as the service does
Every returned name that is not expected is a false positive, including labs outside the 20.
"+ aliases, 20 only" additionally drops names outside the 20, which the SQL lookup cannot match exactly.
Unparseable output counts as an empty answer.
"""
import argparse
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from agent.metric_aliases import ALIAS_TO_METRIC, canonical_metric
from agent.prompts import EXTRACTION_INSTRUCTION, build_extraction_prompt

EVAL_PATH = "data/extraction_eval_v2.json"
METRICS = sorted(set(ALIAS_TO_METRIC.values()))


def file_sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(args):
    print("Test set:", args.test_set)
    from llama_cpp import Llama
    from agent.grammar import EXTRACTION_JSON_SCHEMA, JSON_GRAMMAR

    with open(args.test_set, encoding="utf-8") as f:
        cases = json.load(f)
    instruction = EXTRACTION_INSTRUCTION
    if args.list_metrics:
        instruction += " Use only these metric names: " + "; ".join(METRICS) + "."
    llm = Llama(model_path=args.model, n_ctx=2048, n_gpu_layers=-1, seed=0, verbose=False)

    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, f"{args.name}.json")
    if os.path.exists(path):
        sys.exit(f"{path} already exists")
    result = {
        "name": args.name, "model_sha256": file_sha256(args.model), "eval_sha256": file_sha256(args.test_set),
        "instruction": instruction, "schema": EXTRACTION_JSON_SCHEMA, "max_tokens": args.max_tokens,
        "complete": False, "seconds": 0, "cases": [],
    }

    start = time.time()
    for number, case in enumerate(cases, 1):
        response = llm(
            build_extraction_prompt(case["text"], instruction),
            max_tokens=args.max_tokens, stop=["\n\n", "###"], temperature=0, grammar=JSON_GRAMMAR,
        )
        case["raw"] = response["choices"][0]["text"].strip()
        case["finish_reason"] = response["choices"][0]["finish_reason"]
        case["completion_tokens"] = response["usage"]["completion_tokens"]
        try:
            case["output"] = json.loads(case["raw"]).get("query", [])
            case["valid_json"] = True
        except json.JSONDecodeError:
            case["output"], case["valid_json"] = [], False
        result["cases"].append(case)
        result["seconds"] = round(time.time() - start, 1)
        result["complete"] = number == len(cases)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=1)
        os.replace(path + ".tmp", path)
        print(f"{args.name}: {number}/{len(cases)} notes, {result['seconds']}s, "
              f"{case['completion_tokens']} tokens, {case['finish_reason']}", flush=True)


def predictions(case, aliases, only_known):
    names = {canonical_metric(n) if aliases else n.strip() for n in case["output"]}
    by_key = {m.lower(): m for m in METRICS}
    names = {by_key.get(n.lower(), n.lower()) for n in names}
    return {n for n in names if n in METRICS} if only_known else names


def score(cases, aliases=False, only_known=False):
    tp = fp = fn = exact = 0
    for case in cases:
        predicted, expected = predictions(case, aliases, only_known), set(case["expected"])
        tp += len(predicted & expected)
        fp += len(predicted - expected)
        fn += len(expected - predicted)
        exact += predicted == expected
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * tp / (2 * tp + fp + fn) if tp else 0.0
    return precision, recall, f1, exact / len(cases)


def report(args):
    results = []
    for file in sorted(os.listdir(args.dir)):
        if file.endswith(".json"):
            with open(os.path.join(args.dir, file), encoding="utf-8") as f:
                results.append(json.load(f))
    assert len({r["eval_sha256"] for r in results}) == 1, "runs used different test sets"
    assert all(r.get("complete", True) for r in results), "a run is incomplete"
    print("Test set SHA-256:", results[0]["eval_sha256"], "| notes:", len(results[0]["cases"]))
    modes = (("model only", {}), ("+ aliases", {"aliases": True}),
             ("+ aliases, 20 only", {"aliases": True, "only_known": True}))
    for label, options in modes:
        print(f"\n{label}\n  {'':<20}{'precision':>10}{'recall':>10}{'F1':>10}{'exact':>10}")
        for r in results:
            print(f"  {r['name']:<20}" + "".join(f"{v:>10.3f}" for v in score(r["cases"], **options)))

    print("\nExact match by category (+ aliases)")
    categories = list(dict.fromkeys(c["category"] for c in results[0]["cases"]))
    print(f"  {'':<24}{'n':>4}" + "".join(f"{r['name']:>20}" for r in results))
    for category in categories:
        groups = [[c for c in r["cases"] if c["category"] == category] for r in results]
        print(f"  {category:<24}{len(groups[0]):>4}" + "".join(f"{score(g, aliases=True)[3]:>20.3f}" for g in groups))

    print("\nErrors (+ aliases): number of names, except where noted")
    for r in results:
        counts = dict.fromkeys(("missed metric", "invented metric (one of the 20)", "name outside the 20",
                                "notes with invalid JSON"), 0)
        for case in r["cases"]:
            predicted, expected = predictions(case, True, False), set(case["expected"])
            counts["missed metric"] += len(expected - predicted)
            counts["invented metric (one of the 20)"] += len((predicted - expected) & set(METRICS))
            counts["name outside the 20"] += len(predicted - set(METRICS))
            counts["notes with invalid JSON"] += not case["valid_json"]
        print(f"  {r['name']}: {counts}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)
    p = commands.add_parser("run")
    p.add_argument("--model", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--test-set", default=EVAL_PATH)
    p.add_argument("--max-tokens", type=int, default=256)
    p.add_argument("--list-metrics", action="store_true", help="add the 20 metric names to the prompt")
    p.set_defaults(func=run)
    p = commands.add_parser("report")
    p.add_argument("dir")
    p.set_defaults(func=report)
    args = parser.parse_args()
    args.func(args)
