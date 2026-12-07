"""AI Classification Assist: suggests content flags. It is a recommendation, never a decision.

Design boundary (NFR-07, NFR-08): this module imports nothing from registry, gate, override or
service. It has no database handle and no write path. The Campaign Manager must confirm or edit
its output before the Rules Engine sees it (enforced in service.register_asset).

The shipped Classifier is a transparent keyword heuristic so the prototype runs offline with
no API keys. The Classifier protocol is the seam where an LLM-backed implementation plugs in.
"""
import re
from typing import Protocol

MAX_TEXT = 5000
LABEL = "SUGGESTION ONLY - a human must confirm or edit these flags"

_PATTERNS = {
    "contains_pricing": [r"\$\s?\d", r"\d+\s?%\s?off", r"\bdiscount\b", r"\bprice[sd]?\b", r"\bfree trial\b",
                         r"\bper month\b", r"/mo\b", r"\bsale\b", r"\bapr\b"],
    "contains_claims": [r"\bguarantee[sd]?\b", r"\bbest\b", r"#\s?1\b", r"\bclinically\b", r"\bproven\b",
                        r"\brisk-free\b", r"\bfastest\b", r"\bcure[sd]?\b", r"\bresults\b", r"\bnever\b"],
    "regulated_content": [r"\bloan\b", r"\bcredit\b", r"\binsurance\b", r"\binvest(ment)?\b", r"\bmedical\b",
                          r"\bpharma", r"\bsupplement\b", r"\bgambling\b", r"\balcohol\b", r"\bhealth\b"],
}


class Classifier(Protocol):
    def suggest(self, text: str) -> dict: ...


class KeywordClassifier:
    def suggest(self, text: str) -> dict:
        text = (text or "")[:MAX_TEXT]
        out = {}
        for flag, patterns in _PATTERNS.items():
            hits = sorted({m.group(0).lower() for p in patterns for m in re.finditer(p, text, re.I)})
            out[flag] = {"suggested": bool(hits), "confidence": round(min(0.95, 0.55 + 0.1 * len(hits)), 2) if hits else 0.30,
                         "evidence": hits[:5]}
        return {"label": LABEL, "available": True, "flags": out,
                "note": "Low confidence on 'false' means nothing was detected, not that it is safe."}


def suggest_flags(classifier: Classifier, text: str) -> dict:
    """Never raises. If the assistant fails, the caller falls back to manual entry (NFR-07)."""
    try:
        result = classifier.suggest(text)
        result["available"] = True
        return result
    except Exception as exc:  # noqa: BLE001 - a non-critical helper must not break intake
        return {"label": LABEL, "available": False, "flags": {},
                "note": f"AI assist unavailable ({type(exc).__name__}); enter flags manually."}
