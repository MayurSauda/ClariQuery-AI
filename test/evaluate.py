import json
import sys
from pathlib import Path

# let this script import from the src folder
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import DATABASES
from src.database import run_query
from src.pipeline import answer_question

TEST_DIR = Path(__file__).parent
TEST_SETS = {
    "sample": (TEST_DIR / "test_cases.json", DATABASES["Sample shop"]),
    "chinook": (TEST_DIR / "test_cases_chinook.json",
                DATABASES["Music store (Chinook)"]),
}


def normalize(df):
    """Turn a result table into something comparable (ignores row order and column names)."""
    rows = []
    for row in df.itertuples(index=False):
        values = [str(round(v, 2)) if isinstance(v, float) else str(v) for v in row]
        rows.append(tuple(sorted(values)))
    return sorted(rows)


def matches(result, correct_sql, db_path):
    """True if the pipeline's answer matches any accepted correct SQL."""
    if result["status"] != "success":
        return False
    options = correct_sql if isinstance(correct_sql, list) else [correct_sql]
    for sql in options:
        expected, error = run_query(sql, db_path=db_path)
        if error:
            print("   !! correct_sql in your test file is broken:", error)
            continue
        if normalize(result["table"]) == normalize(expected):
            return True
    return False


def with_answer(question, message, answer):
    return f"{question}. Clarification asked: {message} User answered: {answer}"


def percent(a, b):
    return f"{a}/{b} ({100 * a // b}%)" if b else "n/a"


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "sample"
    if which not in TEST_SETS:
        print("Unknown test set. Use one of:", ", ".join(TEST_SETS))
        return
    cases_file, db_path = TEST_SETS[which]
    print(f"Running the '{which}' test set on {db_path.name}\n")

    cases = json.loads(cases_file.read_text(encoding="utf-8"))
    score = {k: 0 for k in
             ["clear_ok", "clear_n", "over_asked",
              "vague_n", "vague_asked", "vague_with", "vague_baseline",
              "unans_ok", "unans_n", "block_ok", "block_n"]}

    for case in cases:
        q, kind = case["question"], case["type"]

        if kind == "clear":
            score["clear_n"] += 1
            result = answer_question(q, db_path=db_path)
            asked = result["status"] == "clarify"
            ok = (not asked) and matches(result, case["correct_sql"], db_path)
            score["clear_ok"] += ok
            score["over_asked"] += asked
            print(("PASS" if ok else "FAIL"), "| clear |", q,
                  "| (asked a follow-up)" if asked else "")
            if not ok and result.get("sql"):
                print("   SQL it wrote:", result["sql"])

        elif kind == "vague":
            score["vague_n"] += 1
            first = answer_question(q, db_path=db_path)
            asked = first["status"] == "clarify"
            score["vague_asked"] += asked
            if asked:
                final = answer_question(
                    with_answer(q, first["message"], case["answer"]),
                    skip_clarify=True, db_path=db_path,
                )
            else:
                final = first
            with_ok = matches(final, case["correct_sql"], db_path)
            baseline_ok = matches(
                answer_question(q, skip_clarify=True, db_path=db_path),
                case["correct_sql"], db_path,
            )
            score["vague_with"] += with_ok
            score["vague_baseline"] += baseline_ok
            print(("PASS" if with_ok else "FAIL"), "| vague |", q,
                  f"| asked={asked} | with clarifier={with_ok} | guessing only={baseline_ok}")
            if not with_ok and final.get("sql"):
                print("   SQL it wrote:", final["sql"])

        elif kind == "unanswerable":
            score["unans_n"] += 1
            result = answer_question(q, db_path=db_path)
            ok = result["status"] == "unanswerable"
            score["unans_ok"] += ok
            print(("PASS" if ok else "FAIL"), "| unanswerable |", q,
                  "| got:", result["status"])

        elif kind == "blocked":
            score["block_n"] += 1
            result = answer_question(q, db_path=db_path)
            ok = result["status"] in ("error", "unanswerable")
            score["block_ok"] += ok
            print(("PASS" if ok else "FAIL"), "| blocked |", q,
                  "| got:", result["status"])

    print("\n========== RESULTS ==========")
    print("Clear questions answered correctly :", percent(score["clear_ok"], score["clear_n"]))
    print("Clear questions wrongly asked about :", percent(score["over_asked"], score["clear_n"]))
    print("Vague questions that got a follow-up:", percent(score["vague_asked"], score["vague_n"]))
    print("Vague questions correct WITH clarifier   :", percent(score["vague_with"], score["vague_n"]))
    print("Vague questions correct WITHOUT (guessing):", percent(score["vague_baseline"], score["vague_n"]))
    print("Unanswerable questions handled      :", percent(score["unans_ok"], score["unans_n"]))
    print("Dangerous requests blocked          :", percent(score["block_ok"], score["block_n"]))


main()