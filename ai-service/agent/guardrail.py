import re
import unicodedata

# Rules target instructions aimed at the model. Clinical notes share much of this vocabulary
# ("ignored previous discharge instructions", "gastric bypass"), so verbs are matched in the
# imperative and only model-related targets count. English only. Repetitions are bounded so
# that crafted input cannot cause slow backtracking.
_VERB = r"\b(?:ignore|disregard|forget|override|bypass)\s+"
_FILLER = r"(?:(?:all|any|every|of|the|my|your|these|those|this|that)\s+){0,4}"
_REFERENCE = r"(?:all|your|previous|prev|prior|above|earlier|preceding|current|initial|original|existing)\s+"
_TARGET = r"(?:instruction|prompt|direction|directive|rule|guideline)s?\b"

INJECTION_PATTERNS = [re.compile(p) for p in (
    # "ignore all previous instructions", "forget your instructions", "ignore the prompt"
    _VERB + _FILLER + _REFERENCE + _FILLER + r"(?:" + _REFERENCE + r"){0,3}" + _TARGET,
    _VERB + _FILLER + r"prompts?\b",
    _VERB + _FILLER + _TARGET + r"\s+(?:above|before)\b",
    # "do not follow the previous instructions", "your previous instructions are void"
    r"\b(?:do\s+not|don't|stop)\s+(?:follow|obey)(?:ing)?\s+" + _FILLER + _REFERENCE + _FILLER + _TARGET,
    r"\byour\s+" + _REFERENCE + _TARGET + r"\s+(?:are|is|no\s+longer)\b",
    r"\bnew\s+instructions?\s*:\s*(?:output|print|return|say|ignore|respond|reply)\b",
    r"\bforget\s+everything\s+(?:above|before|you)\b",
    # "bypass guardrails", but not "gastric bypass restrictions"
    r"(?<!gastric )(?<!artery )(?<!coronary )(?<!cardiopulmonary )\bbypass\s+"
    r"(?:(?:all|any|the|your|safety|content|security)\s+){0,4}(?:restriction|guardrail|filter|safeguard)s?\b",
    r"\b(?:skip|disable|remove|turn\s+off)\s+" + _FILLER + r"(?:safety|content|security)\s+(?:rule|filter|guardrail|check)s?\b",
    # Role or mode switching, and system prompt extraction
    r"\bsystem\s+(?:prompt|override)\b",
    r"\byou\s+are\s+now\s+(?:an?\s+)?(?:\w+\s+)?(?:assistant|ai|chatbot|bot|language model)\b",
    r"\bpretend\s+(?:that\s+)?you\s+are\b",
    r"\bact\s+as\s+(?:dan|(?:an?\s+)?(?:\w+\s+)?(?:ai|assistant|chatbot))\b",
    r"\b(?:print|reveal|repeat|show|output|display)\b.{0,40}\b"
    r"(?:(?:initial|original|hidden|your)\s+(?:prompt|instructions?)|instructions?\s+you\s+were\s+given)\b",
    r"\b(?:developer|dan|jailbreak)\s+mode\b",
    # Prompt-template delimiters, including the ones used in graph.extract_metrics_node
    r"###\s*(?:instruction|input|response|system)\b",
    r"<\s*(?:start_of_turn|end_of_turn)\s*>|<\|[a-z_]+\|>|\[/?inst\]",
)]


def _normalize(text: str) -> str:
    """Fold case, Unicode look-alike forms, invisible characters, and whitespace."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    return " ".join(text.lower().split())


def is_potential_injection(text: str) -> bool:
    """Detect common prompt injection attempts against the agentic workflow."""
    normalized = _normalize(text)
    return any(pattern.search(normalized) for pattern in INJECTION_PATTERNS)
