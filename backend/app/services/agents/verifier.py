"""Deterministic numeric grounding check (the 'verifier' stage). No LLM involved.

Every number in the answer must appear in the evidence (tool results or retrieved text) or be derivable
from two evidence numbers by +, -, *, or / (e.g. reorder = 120 - 30). Anything else is reported, not hidden.
Limits: it checks numbers only, not that the surrounding sentence is correct.
"""
import itertools
import re

NUM = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?")
LABEL = re.compile(r"\[C\d+\]")
LIST_MARKER = re.compile(r"(?m)^\s*\d+[.)]\s+")


def _numbers(text: str) -> set[float]:
    found = set()
    for raw in NUM.findall(text):
        try:
            found.add(round(float(raw.replace(",", "")), 2))
        except ValueError:
            pass
    return found


def verify_numbers(answer: str, evidence: list[str]) -> dict:
    claimed = _numbers(LIST_MARKER.sub("", LABEL.sub("", answer)))
    base: set[float] = set()
    for e in evidence:
        base |= _numbers(e)
    allowed = set(base)
    small = sorted(base)[:80]
    for a, b in itertools.combinations(small, 2):
        allowed |= {round(a + b, 2), round(abs(a - b), 2), round(a * b, 2)}
        if b:
            allowed.add(round(a / b, 2))
        if a:
            allowed.add(round(b / a, 2))
    allowed |= {-x for x in list(allowed)}
    unverified = sorted(n for n in claimed if n not in allowed)
    return {"checked": len(claimed), "unverified": unverified, "all_verified": not unverified}
