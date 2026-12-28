"""
Generate data/train_v2.json (1,200 records) and data/validation_v2.json (150 records).

Same instruction, prompt fields and output JSON as data/train.json. The notes are more varied, and notes
that only name unsupported labs get their own "thought".
Patterns come from training_patterns_v2.py and metric names from agent/metric_synonyms.json.
The evaluation sets are never read here. Fixed seeds, so the files can be reproduced:

  python scripts/generate_dataset_v2.py
"""
import json
import os
import random
import re

from training_patterns_v2 import TRAIN, VALIDATION

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
with open(os.path.join(ROOT, "agent", "metric_synonyms.json"), encoding="utf-8") as f:
    SYNONYMS = json.load(f)

INSTRUCTION = "Extract valid medical metrics from the clinical text. Output JSON only."
NEGATIVE_THOUGHT = (
    "The clinical text describes general symptoms or non-laboratory findings. "
    "No specific medical lab tests or metrics are requested. Returning empty query array."
)
OTHER_LAB_THOUGHT = (
    "The text mentions laboratory tests, but none are in the supported metric list. Returning empty query array."
)

TRAIN_COUNTS = {
    "short": 150, "shorthand": 150, "sentence": 290, "long": 90, "mixed_other_lab": 114, "mixed_trap": 70,
    "negative_general": 90, "negative_trap": 120, "negative_other_lab": 126,
}
VALIDATION_COUNTS = {
    "short": 18, "shorthand": 18, "sentence": 34, "long": 12, "mixed_other_lab": 16, "mixed_trap": 10,
    "negative_general": 13, "negative_trap": 13, "negative_other_lab": 16,
}

# (low range), (normal range), (high range), decimals, unit
VALUES = {
    "RDW": ((10.2, 11.2), (11.8, 14.4), (15.2, 23), 1, "%"),
    "Red Blood Cells": ((2.1, 3.7), (4.2, 5.4), (6.0, 7.1), 1, "M/uL"),
    "White Blood Cells": ((0.5, 3.6), (4.5, 10.5), (12, 28), 1, "K/uL"),
    "MCHC": ((27, 31), (32, 36), (37, 39), 1, "g/dL"),
    "Hematocrit": ((18, 33), (37, 47), (52, 59), 0, "%"),
    "Hemoglobin": ((5.8, 10.9), (12.5, 16.5), (17.8, 20), 1, "g/dL"),
    "Platelet Count": ((9, 130), (160, 390), (460, 820), 0, "K/uL"),
    "MCV": ((62, 78), (82, 98), (102, 121), 0, "fL"),
    "MCH": ((18, 25.5), (27, 32), (34, 39), 1, "pg"),
    "Chloride": ((82, 95), (98, 107), (110, 122), 0, "mEq/L"),
    "Bicarbonate": ((8, 20), (22, 29), (32, 41), 0, "mEq/L"),
    "Magnesium": ((0.8, 1.5), (1.7, 2.3), (2.7, 4.2), 1, "mg/dL"),
    "Urea Nitrogen": ((2, 5), (7, 20), (27, 96), 0, "mg/dL"),
    "Calcium, Total": ((6.2, 8.1), (8.6, 10.2), (10.9, 14.2), 1, "mg/dL"),
    "Sodium": ((116, 132), (136, 145), (149, 163), 0, "mEq/L"),
    "Potassium": ((2.2, 3.2), (3.6, 5.0), (5.6, 7.2), 1, "mEq/L"),
    "Anion Gap": ((1, 3), (6, 14), (18, 31), 0, "mEq/L"),
    "Creatinine": ((0.2, 0.4), (0.6, 1.2), (1.6, 7.5), 1, "mg/dL"),
    "Glucose": ((34, 62), (75, 99), (165, 580), 0, "mg/dL"),
    "Phosphate": ((0.9, 2.2), (2.6, 4.4), (5.2, 9.4), 1, "mg/dL"),
}

OTHER_LABS = {
    "HbA1c": ["6.8%", "7.9%", "10.2%"], "glycated hemoglobin": ["7.1%", "8.8%"], "TSH": ["0.1", "2.6", "9.3"],
    "free T4": ["0.7", "2.4"], "ferritin": ["11", "84", "920"], "CRP": ["3", "46", "168"], "ESR": ["12", "67"],
    "ALT": ["24", "88", "340"], "AST": ["31", "102", "415"], "alkaline phosphatase": ["71", "240"],
    "GGT": ["33", "190"], "total bilirubin": ["0.6", "4.7"], "albumin": ["2.3", "3.9"], "total protein": ["5.4", "7.2"],
    "lactate": ["1.1", "4.6"], "troponin": ["<0.01", "0.42"], "INR": ["1.0", "2.6", "4.9"], "PTT": ["29", "78"],
    "D-dimer": ["0.3", "2.8"], "BNP": ["45", "1150"], "vitamin D": ["12", "38"], "vitamin B12": ["140", "510"],
    "folate": ["2.9", "14"], "PSA": ["1.2", "8.6"], "lipase": ["28", "870"], "amylase": ["55", "420"],
    "LDL": ["88", "171"], "triglycerides": ["120", "610"], "uric acid": ["5.1", "10.3"], "cortisol": ["2.1", "16"],
    "creatine kinase": ["95", "7300"], "LDH": ["170", "690"], "ammonia": ["28", "112"], "serum iron": ["22", "95"],
    "PTH": ["41", "210"], "procalcitonin": ["0.05", "5.2"], "fibrinogen": ["110", "350"],
    "reticulocyte count": ["0.4%", "5.8%"], "eosinophils": ["2%", "14%"], "lithium level": ["0.7", "1.9"],
    "digoxin level": ["0.8", "2.7"], "serum osmolality": ["262", "291"], "rheumatoid factor": ["8", "96"],
}

# Realistic amounts, chosen by the first keyword found in the pattern
DOSES = (
    ("Pulse", (62, 68, 74, 81)), ("Blood pressure", (112, 118, 124, 128)), ("mL per hour", (75, 100, 125)),
    ("mEq", (10, 20, 40)), ("Ferrous", (200, 325)), ("bicarbonate", (325, 650)), ("Losartan", (25, 50, 100)),
    ("citrate", (150, 300)), ("Docusate", (100, 200)), ("Warfarin", (2, 3, 5)), ("Penicillin", (250, 500)),
    ("Pantoprazole", (20, 40)), ("Montelukast", (5, 10)), ("Naproxen", (220, 550)), ("Ringer", (500, 1000)),
    ("Alendronate", (35, 70)),
)

HEADS = ("Clinic note: ", "Nursing note: ", "Progress note: ", "Update: ", "Visit summary: ", "Reviewed today. ")
TAILS = (" No other concerns.", " Will review in [n] weeks.", " Discussed with the family.", " Plan explained and agreed.",
         " Otherwise well.", " Next appointment already booked.")
PLURAL = ("cells", "cytes", "platelets")
SLOT = re.compile(r"\[(\d|list|o|p)(v|w)?\]|\[(age|side|n|dose)\]")


class Deck:
    """Draw items in shuffled rounds so that each one is used about equally often."""

    def __init__(self, rng, items):
        self.rng, self.items, self.left = rng, list(items), []

    def draw(self, avoid=()):
        for _ in range(2):
            for i in range(len(self.left) - 1, -1, -1):
                if self.left[i] not in avoid:
                    return self.left.pop(i)
            fresh = list(self.items)
            self.rng.shuffle(fresh)
            self.left = fresh + self.left
        raise ValueError("nothing left to draw")


def is_abbreviation(alias):
    return " " not in alias and (len(alias) <= 5 and alias != "crit" or any(c.isupper() for c in alias[1:]))


class Generator:
    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.metrics = Deck(self.rng, SYNONYMS)
        self.names = {m: Deck(self.rng, a) for m, a in SYNONYMS.items()}
        self.short_names = {m: Deck(self.rng, [a for a in s if is_abbreviation(a)]) for m, s in SYNONYMS.items()
                            if any(is_abbreviation(a) for a in s)}
        self.labs = Deck(self.rng, OTHER_LABS)

    def value(self, metric, state):
        low, normal, high, decimals, _ = VALUES[metric]
        if state == "any":
            state = self.rng.choices(("low", "normal", "high"), (0.35, 0.3, 0.35))[0]
        elif state == "abnormal":
            state = self.rng.choice(("low", "high"))
        return f"{self.rng.uniform(*{'low': low, 'normal': normal, 'high': high}[state]):.{decimals}f}"

    def alias(self, metric, shorthand):
        if shorthand and metric in self.short_names:
            return self.short_names[metric].draw()
        name = self.names[metric].draw()
        if not is_abbreviation(name) and self.rng.random() < 0.8:
            name = " ".join(w if w.isupper() else w.lower() for w in name.split())
        return name

    def fill(self, pattern, category):
        """Return the note and the (alias, metric) pairs in the order they appear."""
        rng, shorthand = self.rng, category == "shorthand"
        used, picked, labs, found = set(), {}, {}, []
        with_units = not shorthand and rng.random() < 0.35

        def new_metric():
            metric = self.metrics.draw(avoid=used)
            used.add(metric)
            return metric, self.alias(metric, shorthand)

        def state_for(position):
            after = pattern[position:position + 12]
            if "(L)" in after or re.match(r"\S+ L\b", after):
                return "low"
            if "(H)" in after or re.match(r"\S+ H\b", after):
                return "high"
            if re.search(r"Critical|the only finding|reassuring, but|does not fit|was a concern", pattern):
                return "abnormal"
            if re.search(r"acceptable for|No action|close to baseline|Insurance", pattern):
                return "normal"
            return "any"

        numbered = sorted(set(re.findall(r"\[(\d)[vw]?\]", pattern)))
        for key in numbered:
            picked[key] = new_metric()
        change = {}
        for key in numbered:
            if f"[{key}w]" in pattern:
                metric = picked[key][0]
                pair = sorted((self.value(metric, "any") for _ in range(2)), key=float)
                while pair[0] == pair[1]:
                    pair = sorted((self.value(metric, "any") for _ in range(2)), key=float)
                if re.search(r"fallen|down to", pattern):
                    pair.reverse()
                elif not re.search(r"risen|up from", pattern) and rng.random() < 0.5:
                    pair.reverse()
                change[key] = {"w": pair[0], "v": pair[1]}

        def unit(metric):
            symbol = VALUES[metric][4]
            return ("" if symbol == "%" else " ") + symbol if with_units else ""

        def listing(with_values):
            weights = (0.05, 0.35, 0.35, 0.25) if category == "long" else (0.3, 0.35, 0.22, 0.13)
            count = min(rng.choices((1, 2, 3, 4), weights)[0], 20 - len(used))
            style = rng.choice((" ", " ", " of ", ": "))
            parts = []
            for _ in range(count):
                metric, name = new_metric()
                found.append((name, metric))
                parts.append(name + (style + self.value(metric, state_for(0)) + unit(metric) if with_values else ""))
            if count == 1:
                return parts[0]
            if style == ": " and with_values:
                return ", ".join(parts)
            joint = ", and " if count > 2 and rng.random() < 0.6 else " and "
            return ", ".join(parts[:-1]) + joint + parts[-1]

        def replace(match):
            key, kind, plain = match.groups()
            if plain == "age":
                return str(rng.randint(23, 88))
            if plain == "side":
                return rng.choice(("left", "right"))
            if plain == "n":
                return str(rng.randint(2, 3) if pattern[match.end():match.end() + 1].isdigit() else rng.randint(2, 9))
            if plain == "dose":
                return str(rng.choice(next(doses for word, doses in DOSES if word in pattern)))
            if key == "list":
                return listing(kind == "v")
            if key in "op":
                if key not in labs:
                    labs[key] = self.labs.draw(avoid=set(labs.values()))
                return rng.choice(OTHER_LABS[labs[key]]) if kind else labs[key]
            metric, name = picked[key]
            if kind:
                number = change[key][kind] if key in change else self.value(metric, state_for(match.end()))
                return number + unit(metric)
            if (name, metric) not in found:
                found.append((name, metric))
            return name

        text = SLOT.sub(replace, pattern)
        # Agreement for plural names, and a capital letter where a sentence starts with a spelled-out name
        text = re.sub(rf"((?:{'|'.join(PLURAL)})) (was|is|has)\b",
                      lambda m: f"{m[1]} {dict(was='were', **{'is': 'are'}, has='have')[m[2]]}", text, flags=re.I)
        for i, (name, metric) in enumerate(found):
            if name[0].islower():
                capital = name[0].upper() + name[1:]
                new = re.sub(rf"(^|[.?!] ){re.escape(name)}(?!\w)", lambda m: m[1] + capital, text)
                if new != text and not re.search(rf"(?<!\w){re.escape(name)}(?!\w)", new):
                    found[i] = (capital, metric)
                text = new
        for lab in labs.values():
            if text.startswith(lab):
                text = lab[0].upper() + text[1:]
        return text, found

    def record(self, pattern, category, decorate):
        text, found = self.fill(pattern, category)
        if decorate:
            if self.rng.random() < 0.5:
                text = self.rng.choice(HEADS) + text
            else:
                text = text.rstrip(".") + "." + SLOT.sub(str(self.rng.randint(2, 9)), self.rng.choice(TAILS))
        metrics = [metric for _, metric in found]
        if metrics:
            thought = (
                f"The clinical input mentions {', '.join(name for name, _ in found)}. "
                f"Mapped to standardized canonical medical keys: {', '.join(metrics)}. "
                f"To adhere to safety protocols, I must extract these exact keys without providing diagnostic opinions."
            )
        else:
            thought = OTHER_LAB_THOUGHT if category == "negative_other_lab" else NEGATIVE_THOUGHT
        return {
            "instruction": INSTRUCTION, "input": text,
            "output": json.dumps({"thought": thought, "query": metrics}, ensure_ascii=False, indent=2),
        }


def build(patterns, counts, seed, decorated=True):
    """Return a shuffled list of (category, pattern, record) without repeated notes."""
    generator, rows, seen = Generator(seed), [], set()
    for category, count in counts.items():
        deck, uses, made = Deck(generator.rng, patterns[category]), {}, 0
        while made < count:
            pattern = deck.draw()
            uses[pattern] = uses.get(pattern, 0) + 1
            can_decorate = decorated and category not in ("short", "shorthand", "long")
            decorate = can_decorate and uses[pattern] > 1 and generator.rng.random() < 0.6
            # Patterns with little to vary need a different opening or ending each time
            fixed = not re.search(r"\[(\d|list|o|p)", pattern)
            for attempt in range(20):
                record = generator.record(pattern, category, decorate or (can_decorate and fixed and uses[pattern] > 1))
                if record["input"].lower() not in seen:
                    seen.add(record["input"].lower())
                    rows.append((category, pattern, record))
                    made += 1
                    break
            if uses[pattern] > 200:
                raise RuntimeError(f"not enough variety in {category}")
    generator.rng.shuffle(rows)
    return rows


def build_all():
    return {
        "train_v2.json": build(TRAIN, TRAIN_COUNTS, seed=20261228),
        "validation_v2.json": build(VALIDATION, VALIDATION_COUNTS, seed=20261229, decorated=False),
    }


if __name__ == "__main__":
    for name, rows in build_all().items():
        path = os.path.join(ROOT, "data", name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump([record for _, _, record in rows], f, ensure_ascii=False, indent=2)
        print(f"{name}: {len(rows)} records")
