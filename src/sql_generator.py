import re
from datetime import date
from src.llm import ask_llm
from src.prompts import SQL_SYSTEM_PROMPT


def clean_sql(text):
    """Remove markdown fences, 'SQL:' labels and extra statements."""
    if "UNANSWERABLE" in text.upper():
        return "UNANSWERABLE"
    text = re.sub(r"```(?:sql)?", "", text, flags=re.IGNORECASE).strip()
    if text.upper().startswith("SQL:"):
        text = text[4:].strip()
    return text.split(";")[0].strip()


def generate_sql(question, schema, bad_sql=None, error=None, hint=None):
    system = SQL_SYSTEM_PROMPT.format(
        today=date.today().isoformat(), schema=schema
    )
    user = f"Question: {question}"
    if hint:  # tell the model the data exists
        user += (f"\n\nImportant: {hint} "
                 "Do not reply UNANSWERABLE. Write the SELECT query.")
    if bad_sql and error:  # retry mode: show the AI its own mistake
        user += (
            f"\n\nYour previous SQL was:\n{bad_sql}\n"
            f"It failed with this error: {error}\n"
            "Write a corrected SQL query."
        )
    return clean_sql(ask_llm(system, user))