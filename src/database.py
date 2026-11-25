import sqlite3
import pandas as pd
from src.config import DB_PATH


def get_connection(read_only=True):
    if read_only:
        return sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    return sqlite3.connect(DB_PATH)


def get_schema(sample_rows=2):
    conn = get_connection()
    cur = conn.cursor()
    tables = [
        r[0]
        for r in cur.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    ]
    lines = []
    for t in tables:
        cols = cur.execute(f'PRAGMA table_info("{t}")').fetchall()
        col_text = ", ".join(f"{c[1]} ({c[2]})" for c in cols)
        lines.append(f"Table {t}: {col_text}")

        # foreign keys: which column links to which table
        for fk in cur.execute(f'PRAGMA foreign_key_list("{t}")').fetchall():
            lines.append(f"  link: {t}.{fk[3]} -> {fk[2]}.{fk[4]}")

        rows = cur.execute(f'SELECT * FROM "{t}" LIMIT {sample_rows}').fetchall()
        if rows:
            lines.append(f"  sample rows: {rows}")
    conn.close()
    return "\n".join(lines)


def run_query(sql):
    """Returns (table, error). One of them is always None."""
    conn = get_connection()
    try:
        return pd.read_sql_query(sql, conn), None
    except Exception as e:
        return None, str(e)
    finally:
        conn.close()

def get_schema_dict():
    """Returns {table_name: {column names}} in lowercase."""
    conn = get_connection()
    cur = conn.cursor()
    tables = [
        r[0]
        for r in cur.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    ]
    schema = {}
    for t in tables:
        cols = cur.execute(f'PRAGMA table_info("{t}")').fetchall()
        schema[t.lower()] = {c[1].lower() for c in cols}
    conn.close()
    return schema        

import re

PROTECTED_TABLES = {"customers", "orders"}


def import_csv(file, table_name):
    """Load a CSV into a new table. Returns (clean_table_name, row_count)."""
    name = re.sub(r"[^a-zA-Z0-9_]", "_", table_name.strip()).strip("_").lower()
    if not name or name[0].isdigit():
        name = "t_" + name
    if name in PROTECTED_TABLES:
        raise ValueError(f"'{name}' is a built-in table. Rename your file first.")

    df = pd.read_csv(file)
    df.columns = [re.sub(r"[^a-zA-Z0-9_]", "_", str(c).strip()).lower() for c in df.columns]

    conn = get_connection(read_only=False)
    try:
        df.to_sql(name, conn, if_exists="replace", index=False)
    finally:
        conn.close()
    return name, len(df)