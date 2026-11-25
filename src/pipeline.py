import re
from src.clarifier import check_question
from src.database import get_schema, get_schema_dict, run_query
from src.sql_generator import generate_sql
from src.validator import validate

MAX_RETRIES = 2

def mentions_schema(question, schema_dict):
    """True if the question uses a real table or column name (singular or plural)."""
    names = set(schema_dict)
    for cols in schema_dict.values():
        names |= cols
    words = set(re.findall(r"[a-z_]+", question.lower()))
    return any(w in names or w + "s" in names for w in words)

def answer_question(question, skip_clarify=False):
    schema_text = get_schema()
    schema_dict = get_schema_dict()

    # 1. Draft the SQL. Stop early only if the data clearly doesn't exist.
    sql = generate_sql(question, schema_text)
    if sql == "UNANSWERABLE" and not mentions_schema(question, schema_dict):
        return {"status": "unanswerable", "sql": sql}

    # 2. Check whether the question is too vague.
    if not skip_clarify:
        check = check_question(question, schema_text)
        if check["needs_clarification"]:
            return {"status": "clarify", "message": check["question"]}

    # 3. Validate, run, and retry if needed.
    problem = ""
    for attempt in range(MAX_RETRIES + 1):
        if sql == "UNANSWERABLE":
            return {"status": "unanswerable", "sql": sql}

        ok, result = validate(sql, schema_dict)
        if ok:
            df, error = run_query(result)
            if error is None:
                return {"status": "success", "sql": result, "table": df}
            sql, problem = result, error
        else:
            problem = result

        if attempt < MAX_RETRIES:
            sql = generate_sql(question, schema_text, bad_sql=sql, error=problem)

    return {"status": "error", "sql": sql, "message": problem}