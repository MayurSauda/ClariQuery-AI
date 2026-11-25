import json
from src.llm import ask_llm
from src.prompts import CLARIFIER_SYSTEM_PROMPT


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
        pass  # if anything goes wrong, don't block the user: just answer
    return {"needs_clarification": False, "question": ""}