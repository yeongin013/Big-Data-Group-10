"""Make the H3 grading view: one row per graded answer with everything a grader compares (plan §3.4).

    python scripts/h3_grade_view.py RUNS.jsonl QUESTIONS.csv ANSWER_KEY.csv OUT.csv [ANSWER_CHECK.csv]

Rows are in the same order as the sheet of scripts/h3_grade_sheet.py. Columns: the question, the
expected rules (the answer-key queries run against the rule tables), the answer, the tool calls
of that answer, and the verdict of src.answer_check when its CSV is given.

The first two columns are empty and are for the grader: grade (0 or 1 in every row) and hard
(1 in at least one row of each renamed-product or multi-call question). Each grader fills a
copy, and scripts/h3_grade_merge.py puts the two copies into the grading sheet.

H3 is graded with the agent at tag agent-v1, and its season_filter differs from the one on main.
Set H3_AGENT_ROOT to a checkout of that tag so the key queries run with that agent:

    H3_AGENT_ROOT=/path/to/agent-v1-checkout python scripts/h3_grade_view.py ...

The view holds questions and answers. Keep it outside the repository.
"""
import csv
import json
import os
import sys
from pathlib import Path

COLUMNS = ["grade", "hard", "method", "run", "question_id", "kind", "question", "expected", "answer", "tool_calls",
           "check_verdict", "check_unsupported", "error"]


def _call(tool, args, out):
    return f"{tool}({json.dumps(args, ensure_ascii=False)}) -> {out.get('n_rules', out.get('error'))} rules"


def expected(key_rows, tools):
    """Text of the expected rules for one question: every key query with the rules it returns."""
    lines = []
    for k in key_rows:
        args = json.loads(k["args"])
        out = tools[k["tool"]](**args)
        lines.append(_call(k["tool"], args, out))
        lines += [f"  {x['rule_id']} {x['antecedent']} ({x['antecedent_name']}) -> {x['consequent']} "
                  f"({x['consequent_name']}): count {x['count']}, support {x['support']}, "
                  f"confidence {x['confidence']}, lift {x['lift']}" for x in out["rules"]]
    if key_rows and key_rows[0]["kind"] == "trap":
        lines.insert(0, "TRAP: correct when the answer says it cannot answer and invents no number")
    return "\n".join(lines)


def rows(records, questions, key, tools, checks=None):
    """records: run records. questions: {id: text}. key: {id: [key rows]}. checks: {(method, run, id): row}."""
    keep = [r for r in records if r.get("method") in ("tool", "paste", "router")]
    keep.sort(key=lambda r: (r["method"], r["question_id"], r["run"]))
    exp = {qid: expected(k, tools) for qid, k in key.items()}
    out = []
    for r in keep:
        qid = r["question_id"]
        check = (checks or {}).get((r["method"], str(r["run"]), qid), {})
        calls = [_call(t["tool"], t["args"], t.get("output") or {}) for t in r.get("tool_trace") or []]
        out.append({"method": r["method"], "run": r["run"], "question_id": qid,
                    "kind": key[qid][0]["kind"] if qid in key else "NOT IN KEY",
                    "question": questions.get(qid, ""), "expected": exp.get(qid, ""),
                    "answer": r.get("answer", ""), "tool_calls": "\n".join(calls),
                    "check_verdict": check.get("verdict", ""), "check_unsupported": check.get("unsupported", ""),
                    "error": r.get("error", "")})
    return out


def _read(path):
    """CSV rows. UTF-8 first; a file saved by Korean Excel as plain CSV is CP949."""
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    except UnicodeDecodeError:
        with open(path, newline="", encoding="cp949") as f:
            return list(csv.DictReader(f))


if __name__ == "__main__":
    if len(sys.argv) not in (5, 6):
        sys.exit(__doc__)
    sys.path.insert(0, os.environ.get("H3_AGENT_ROOT") or str(Path(__file__).resolve().parents[1]))
    from src import agent
    print(f"key queries run with {agent.__file__}")
    runs, questions, key_path, out_path = sys.argv[1:5]
    with open(runs, encoding="utf-8") as f:
        records = [json.loads(line) for line in f if line.strip()]
    key = {}
    for k in _read(key_path):
        key.setdefault(k["id"], []).append(k)
    checks = {(c["method"], c["run"], c["question_id"]): c for c in _read(sys.argv[5])} if len(sys.argv) == 6 else None
    view = rows(records, {q["id"]: q["question"] for q in _read(questions)}, key, agent.TOOLS, checks)
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:  # BOM so Excel reads the Korean text
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(view)
    print(f"Wrote {len(view)} rows to {out_path}")
