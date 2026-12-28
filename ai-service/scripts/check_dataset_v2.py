"""
Check data/train_v2.json and data/validation_v2.json before training.

  python scripts/check_dataset_v2.py [--show 10]

1. Files match the generator, record format matches data/train.json, and the counts per type are as planned.
2. Labels: every metric alias found by a separate text scan is in "query", and nothing else is.
   Thoughts: the names listed occur in the note as tests, map to the listed keys, and match "query" in order;
   an empty "query" has the thought that fits the note (unsupported labs, or no lab at all).
3. Overlap between training, validation and both evaluation sets, on lower-cased notes:
   exact        same words and numbers
   same frame   same sentence after metric names and numbers are replaced, with at least 3 other words left
   similar      word-level SequenceMatcher ratio of those replaced sentences >= 0.80, at least 3 other words left
   Notes with fewer than 3 other words ("Na 128", "repeat K") are counted separately: any two such
   notes look alike once the metric name is replaced, so only exact matches are an error for them.
Exits with status 1 if any check fails.
"""
import argparse
import collections
import difflib
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from agent.metric_aliases import ALIAS_TO_METRIC
from generate_dataset_v2 import (
    INSTRUCTION, NEGATIVE_THOUGHT, OTHER_LAB_THOUGHT, OTHER_LABS, ROOT, SYNONYMS, TRAIN_COUNTS, VALIDATION_COUNTS,
    build_all,
)

THRESHOLD = 0.80
EVAL_FILES = {"test v1": "extraction_eval.json", "test v2": "extraction_eval_v2.json"}
ALIASES = sorted({a for names in SYNONYMS.values() for a in names}, key=len, reverse=True)
NAMES = re.compile(
    r"(?<![\w])(?:" + "|".join(re.escape(a) for a in sorted(ALIASES + list(OTHER_LABS), key=len, reverse=True)) + r")(?![\w])",
    re.I)
# Phrases in the training notes where a metric name is a drug, infusion, transfusion or food
NOT_A_TEST = re.compile(
    r"(potassium|sodium|magnesium|calcium|aluminum) (chloride|bicarbonate|phosphate|oxide|citrate|gluconate|iodide|"
    r"carbonate|channel|supplement|tablets?|pills?|score|chews|spray|sachet)|"
    r"(losartan|diclofenac|docusate|levothyroxine|warfarin|heparin|penicillin v|pantoprazole|montelukast|naproxen|"
    r"alendronate) (sodium|potassium)|\b(low|added|less|dietary)[- ](sodium|potassium|calcium)|"
    r"(sodium|potassium|calcium|magnesium|phosphate|chloride)[- ](containing|free|enriched|based|binder)|"
    r"glucose (tablets|sweets|monitor)|bicarbonate of soda|blood sugar diary|"
    r"(red cells|red blood cells|platelets?) (transfusion|were transfused|during surgery|expired)|"
    r"(platelet|cell) transfusion|donates platelets|glycated hemoglobin|bag of platelets|"
    r"donor red blood cells|chewable calcium|IV magnesium|sources of magnesium|contains? (magnesium|potassium)|containing sodium|[KM]/uL", re.I)


def words(text):
    return re.findall(r"[a-z]+|\d+(?:\.\d+)?", text.lower())


def frame(text):
    """The note with metric names, other labs and numbers replaced."""
    return ["#" if re.match(r"\d", w) else w for w in words(NAMES.sub(" xname ", text))]


def content_words(tokens):
    return sum(t not in ("#", "xname") for t in tokens)


def load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def compare(left, right):
    """Overlap of two lists of notes; every item in left is reported at most once per type."""
    exact_right = {" ".join(words(t)) for t in right}
    frames = [(t, frame(t)) for t in right]
    result = collections.defaultdict(list)
    for text in left:
        if " ".join(words(text)) in exact_right:
            result["exact"].append((1.0, text, text))
        mine = frame(text)
        if content_words(mine) < 3:
            result["too short to compare"].append(text)
            continue
        best = (0.0, "")
        matcher = difflib.SequenceMatcher(autojunk=False)
        matcher.set_seq2(mine)
        for other, theirs in frames:
            if content_words(theirs) < 3:
                continue
            matcher.set_seq1(theirs)
            if matcher.real_quick_ratio() > best[0] and matcher.quick_ratio() > best[0]:
                best = max(best, (matcher.ratio(), other))
        result["best"].append((best[0], text, best[1]))
        if best[0] == 1.0:
            result["same frame"].append((best[0], text, best[1]))
        elif best[0] >= THRESHOLD:
            result["similar"].append((best[0], text, best[1]))
    return result


def scan_labels(text):
    """Metrics named in a note, found without using the generator's own labels."""
    text = NOT_A_TEST.sub(" ", text)
    found = {}
    for lab in sorted(OTHER_LABS, key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(lab)}(?!\w)", " ", text, flags=re.I)
    for alias in ALIASES:
        flags = 0 if len(alias) <= 3 else re.I
        for match in re.finditer(rf"(?<!\w){re.escape(alias)}(?!\w)", text, flags):
            found.setdefault(ALIAS_TO_METRIC[alias.lower()], match.start())
            text = text[:match.start()] + "~" * len(match[0]) + text[match.end():]
    return set(found)


def thought_problem(text, output):
    """Return what is wrong with the thought of one record, or None."""
    thought, query = output["thought"], output["query"]
    without_drugs = NOT_A_TEST.sub(" ", text)
    if not query:
        names_other_lab = any(re.search(rf"(?<!\w){re.escape(lab)}(?!\w)", text, re.I) for lab in OTHER_LABS)
        return None if thought == (OTHER_LAB_THOUGHT if names_other_lab else NEGATIVE_THOUGHT) else "wrong empty-query thought"
    match = re.fullmatch(
        r"The clinical input mentions (.+)\. Mapped to standardized canonical medical keys: (.+)\. To adhere to safety "
        r"protocols, I must extract these exact keys without providing diagnostic opinions\.", thought)
    if not match:
        return "unexpected wording"
    if match[2] != ", ".join(query):
        return "keys differ from query"
    # Read the listed names one by one, because "Calcium, Total" contains a comma
    rest, position = match[1], 0
    for metric in query:
        name = next((a for a in sorted(SYNONYMS[metric], key=len, reverse=True)
                     if re.match(rf"{re.escape(a)}(?:, |$)", rest, re.I)), None)
        if name is None:
            return f"no name for {metric}"
        name, rest = rest[:len(name)], rest[len(name):].removeprefix(", ")
        place = re.search(rf"(?<!\w){re.escape(name)}(?!\w)", without_drugs[position:])
        if not place:
            return f"{name} is not named as a test, or is out of order"
        position += place.end()
    return "extra names" if rest else None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--show", type=int, default=3, help="closest pairs to print per comparison")
    args = parser.parse_args()
    problems = []

    built = build_all()
    plans = {"train_v2.json": TRAIN_COUNTS, "validation_v2.json": VALIDATION_COUNTS}
    for name, rows in built.items():
        records = load(name)
        if records != [r for _, _, r in rows]:
            problems.append(f"{name} differs from the generator output")
        negative = sum(not json.loads(r["output"])["query"] for r in records)
        with open(os.path.join(ROOT, "data", name), "rb") as f:
            print(f"\n{name}: {len(records)} records, SHA-256 {hashlib.sha256(f.read()).hexdigest()}")
        print(f"  {'type':<22}{'records':>8}{'patterns':>10}")
        for category, planned in plans[name].items():
            group = [p for c, p, _ in rows if c == category]
            print(f"  {category:<22}{len(group):>8}{len(set(group)):>10}")
            if len(group) != planned:
                problems.append(f"{name}: {category} has {len(group)} records")
        used = {p for _, p, _ in rows}
        negative_notes = {r["input"] for r in records if not json.loads(r["output"])["query"]}
        print(f"  patterns used: {len(used)} ({len({p for c, p, _ in rows if c.startswith('negative')})} negative)")
        print(f"  negative: {negative} ({negative / len(records):.1%}), distinct notes {len(negative_notes)}")
        print("  metrics per note:", dict(sorted(collections.Counter(len(json.loads(r["output"])["query"]) for r in records).items())))
        per_metric = collections.Counter(m for r in records for m in json.loads(r["output"])["query"])
        print(f"  notes per metric: {min(per_metric.values())} to {max(per_metric.values())}, {len(per_metric)} metrics")
        if len({" ".join(words(r["input"])) for r in records}) != len(records):
            problems.append(f"{name} contains repeated notes")
        mismatches, thoughts = 0, collections.Counter()
        for record in records:
            output = json.loads(record["output"])
            valid = (list(record) == ["instruction", "input", "output"] and record["instruction"] == INSTRUCTION
                     and list(output) == ["thought", "query"] and set(output["query"]) <= set(SYNONYMS)
                     and record["output"] == json.dumps(output, ensure_ascii=False, indent=2))
            if not valid:
                problems.append(f"{name}: wrong format: {record['input']}")
            wrong = thought_problem(record["input"], output)
            if wrong:
                thoughts[wrong] += 1
                print("  THOUGHT?", wrong, "|", record["input"], "|", output["thought"])
            if scan_labels(record["input"]) != set(output["query"]):
                mismatches += 1
                print("  LABEL?", record["input"], "| scan:", scan_labels(record["input"]), "| query:", output["query"])
        print(f"  labels that differ from the separate scan: {mismatches}")
        print(f"  thoughts that do not fit the note or query: {sum(thoughts.values())}")
        if thoughts:
            problems.append(f"{name}: {sum(thoughts.values())} thoughts to check")
        if mismatches:
            problems.append(f"{name}: {mismatches} labels to check")

    old, new = load("train.json"), load("train_v2.json")
    if {tuple(r) for r in old} != {tuple(r) for r in new} or {r["instruction"] for r in old} != {r["instruction"] for r in new}:
        problems.append("record format differs from train.json")

    notes = {"train": [r["input"] for r in new], "validation": [r["input"] for r in load("validation_v2.json")]}
    notes.update({label: [c["text"] for c in load(file)] for label, file in EVAL_FILES.items()})
    print(f"\n{'overlap':<26}{'exact':>7}{'same frame':>12}{'similar':>9}{'max':>7}{'too short':>11}")
    for left, right in (("validation", "train"), ("test v1", "train"), ("test v2", "train"),
                        ("test v1", "validation"), ("test v2", "validation"), ("test v2", "test v1")):
        result = compare(notes[left], notes[right])
        best = sorted(result["best"], reverse=True)
        print(f"{left + ' vs ' + right:<26}{len(result['exact']):>7}{len(result['same frame']):>12}"
              f"{len(result['similar']):>9}{best[0][0]:>7.2f}{len(result['too short to compare']):>11}")
        for ratio, mine, other in best[:args.show]:
            print(f"    {ratio:.2f}  {mine[:80]!r}  ~  {other[:80]!r}")
        for kind in ("exact", "same frame", "similar"):
            if result[kind] and "train" in (left, right) or result[kind] and right == "validation":
                problems.append(f"{left} vs {right}: {len(result[kind])} {kind}")

    print("\nFAILED:\n  " + "\n  ".join(problems) if problems else "\nAll checks passed.")
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
