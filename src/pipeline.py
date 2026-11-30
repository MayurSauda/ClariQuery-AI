import re
from src.clarifier import check_question
from src.database import get_schema, get_schema_dict, run_query
from src.sql_generator import generate_sql
from src.validator import validate
import sqlglot
from sqlglot import exp

MAX_RETRIES = 2

def mentions_schema(question, schema_dict):
    """True if the question uses a real table or column name (singular or plural)."""
    names = set(schema_dict)
    for cols in schema_dict.values():
        names |= cols
    words = set(re.findall(r"[a-z_]+", question.lower()))
    return any(w in names or w + "s" in names for w in words)

def missing_mentioned_tables(question, sql, schema_dict):
    """Tables named in the question that the SQL never uses."""
    try:
        tree = sqlglot.parse_one(sql, read="sqlite")
    except Exception:
        return []
    used = {t.name.lower() for t in tree.find_all(exp.Table)}
    words = set(re.findall(r"[a-z]+", question.lower()))
    return [
        table for table in schema_dict
        if (table in words or table + "s" in words) and table not in used
    ]

def mentioned_columns(question, schema_dict):
    """Columns the question names directly (like 'email'), so the data may exist."""
    generic = {"id", "name", "total", "title", "date"}
    words = set(re.findall(r"[a-z]+", question.lower()))
    return [
        f"{table}.{col}"
        for table, cols in schema_dict.items()
        for col in cols
        if col in words and col not in generic
    ]

def answer_question(question, skip_clarify=False, db_path=None):
    schema_text = get_schema(db_path=db_path)
    schema_dict = get_schema_dict(db_path=db_path)

    sql = generate_sql(question, schema_text)
    if sql == "UNANSWERABLE":
        columns = mentioned_columns(question, schema_dict)
        if columns:
            # the question names a real column, so don't give up: try again with a hint
            sql = generate_sql(
                question, schema_text, bad_sql="UNANSWERABLE",
                error="The schema does contain: " + ", ".join(columns)
                      + ". Write a SELECT query that uses them.",
            )
        elif not mentions_schema(question, schema_dict):
            return {"status": "unanswerable", "sql": sql}

    if not skip_clarify:
        check = check_question(question, schema_text)
        if check["needs_clarification"]:
            return {"status": "clarify", "message": check["question"]}

    problem = ""
    for attempt in range(MAX_RETRIES + 1):
        if sql == "UNANSWERABLE":
            return {"status": "unanswerable", "sql": sql}

        ok, result = validate(sql, schema_dict)
        if ok:
            missing = missing_mentioned_tables(question, result, schema_dict)
            if missing and attempt < MAX_RETRIES:
                sql = result
                problem = (
                    "The question mentions " + ", ".join(missing) +
                    " but your SQL does not use those tables. Rewrite it using them."
                )
            else:
                df, error = run_query(result, db_path=db_path)
                if error is None:
                    return {"status": "success", "sql": result, "table": df}
                sql, problem = result, error
        else:
            problem = result

        if attempt < MAX_RETRIES:
            sql = generate_sql(question, schema_text, bad_sql=sql, error=problem)

    return {"status": "error", "sql": sql, "message": problem}
