import sqlglot
from sqlglot import exp
from src.config import MAX_ROWS


def validate(sql, schema):
    """schema = {table: {columns}}. Returns (True, clean_sql) or (False, reason)."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="sqlite") if s]
    except Exception as e:
        return False, f"The SQL could not be parsed: {e}"

    if len(statements) != 1:
        return False, "Write exactly one SQL statement."

    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union)):
        return False, "Only SELECT queries are allowed."

    # 1. every table must exist (names created by WITH are allowed)
    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    used_tables = set()
    for t in tree.find_all(exp.Table):
        name = t.name.lower()
        if name in cte_names:
            continue
        if name not in schema:
            return False, (
                f"Table '{t.name}' does not exist. "
                f"Available tables: {', '.join(schema)}."
            )
        used_tables.add(name)

    # 2. every column must exist in the tables used (or be an alias you defined)
    valid_columns = set()
    for name in used_tables:
        valid_columns |= schema[name]
    aliases = {a.alias.lower() for a in tree.find_all(exp.Alias) if a.alias}
    for col in tree.find_all(exp.Column):
        if isinstance(col.this, exp.Star):
            continue
        name = col.name.lower()
        if name not in valid_columns and name not in aliases:
            return False, (
                f"Column '{col.name}' does not exist. "
                f"Available columns: {', '.join(sorted(valid_columns))}."
            )

    # 3. add a row limit if missing
    if isinstance(tree, exp.Select) and not tree.args.get("limit"):
        tree = tree.limit(MAX_ROWS)

    return True, tree.sql(dialect="sqlite")