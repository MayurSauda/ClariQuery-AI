import re
import sqlite3
from pathlib import Path

import pandas as pd

from src.config import DB_PATH, UPLOADS_PATH


def get_connection(read_only=True, db_path=None):
    path = Path(db_path or DB_PATH)
    if read_only:
        return sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    return sqlite3.connect(path)


def _table_names(cur):
    return [
        r[0]
        for r in cur.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    ]


def get_schema(sample_rows=2, db_path=None):
    conn = get_connection(db_path=db_path)
    cur = conn.cursor()
    lines = []
    for t in _table_names(cur):
        cols = cur.execute(f'PRAGMA table_info("{t}")').fetchall()
        col_text = ", ".join(f"{c[1]} ({c[2]})" for c in cols)
        lines.append(f"Table {t}: {col_text}")

        for fk in cur.execute(f'PRAGMA foreign_key_list("{t}")').fetchall():
            lines.append(f"  link: {t}.{fk[3]} -> {fk[2]}.{fk[4]}")

        rows = cur.execute(f'SELECT * FROM "{t}" LIMIT {sample_rows}').fetchall()
        if rows:
            lines.append(f"  sample rows: {rows}")
    conn.close()
    return "\n".join(lines)


def get_schema_dict(db_path=None):
    """Returns {table_name: {column names}} in lowercase."""
    conn = get_connection(db_path=db_path)
    cur = conn.cursor()
    schema = {}
    for t in _table_names(cur):
        cols = cur.execute(f'PRAGMA table_info("{t}")').fetchall()
        schema[t.lower()] = {c[1].lower() for c in cols}
    conn.close()
    return schema


def run_query(sql, db_path=None):
    """Returns (table, error). One of them is always None."""
    conn = get_connection(db_path=db_path)
    try:
        return pd.read_sql_query(sql, conn), None
    except Exception as e:
        return None, str(e)
    finally:
        conn.close()


def _clean(name):
    """Make a safe table or column name: letters, numbers and underscores only."""
    name = re.sub(r"[^a-zA-Z0-9_]", "_", str(name).strip()).strip("_").lower()
    if not name or name[0].isdigit():
        name = "t_" + name
    return name


def import_file(file, filename):
    """Load a CSV, TSV, Excel or JSON file into the uploads database.
    Returns a list of (table_name, row_count). Excel files give one table per sheet."""
    base = Path(filename).stem
    ext = Path(filename).suffix.lower().lstrip(".")

    if ext == "csv":
        frames = {base: pd.read_csv(file)}
    elif ext == "tsv":
        frames = {base: pd.read_csv(file, sep="\t")}
    elif ext in ("xlsx", "xls"):
        sheets = pd.read_excel(file, sheet_name=None)    # {sheet name: table}
        if len(sheets) == 1:
            frames = {base: next(iter(sheets.values()))}
        else:
            frames = {f"{base}_{sheet}": df for sheet, df in sheets.items()}
    elif ext == "json":
        frames = {base: pd.read_json(file)}
    else:
        raise ValueError(f"Unsupported file type: .{ext}")

    conn = get_connection(read_only=False, db_path=UPLOADS_PATH)
    results = []
    try:
        for raw_name, df in frames.items():
            name = _clean(raw_name)
            cols, seen = [], {}
            for c in df.columns:                 # clean names and avoid duplicates
                c = _clean(c)
                seen[c] = seen.get(c, 0) + 1
                cols.append(c if seen[c] == 1 else f"{c}_{seen[c]}")
            df.columns = cols
            df.to_sql(name, conn, if_exists="replace", index=False)
            results.append((name, len(df)))
    finally:
        conn.close()
    return results