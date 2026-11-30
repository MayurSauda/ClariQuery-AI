import json
import re

from src.llm import ask_llm
from src.prompts import CLARIFIER_SYSTEM_PROMPT

VAGUE_WORDS = {
    "top", "best", "biggest", "popular", "star", "valuable", "recent",
    "latest", "new", "newest", "perform", "performing", "successful", "important",
}
MEASURE_HINTS = {
    "by", "per", "total", "count", "number", "average", "sum",
    "most", "least", "highest", "lowest", "last", "past",
}


def vague_word_in(question):
    """Backup rule: a vague word with no measure given. Returns the word or None."""
    words = re.findall(r"[a-z]+", question.lower())
    found = [w for w in words if w in VAGUE_WORDS]
    if found and not any(w in MEASURE_HINTS for w in words):
        return found[0]
    return None


def check_question(question, schema):
    """Returns {"needs_clarification": bool, "question": str}."""
    system = CLARIFIER_SYSTEM_PROMPT.replace("{schema}", schema)
    try:
        raw = ask_llm(system, f"Question: {question}", json_mode=True)
        data = json.loads(raw)
        follow_up = str(data.get("question", "")).strip()
        if data.get("needs_clarification") is True and follow_up:
            return {"needs_clarification": True, "question": follow_up}
    except Exception:
        pass  # a broken reply should never block the user

    word = vague_word_in(question)          # the model said "clear": double-check
    if word:
        return {
            "needs_clarification": True,
            "question": (f"What do you mean by '{word}'? For example, by total "
                         "amount, by number of records, or within a time period?"),
        }
    return {"needs_clarification": False, "question": ""}