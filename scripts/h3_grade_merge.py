"""Put the two graders' filled views into the H3 grading sheet (plan §3.4: two graders grade separately).

    python scripts/h3_grade_merge.py GRADER1_VIEW.csv GRADER2_VIEW.csv RUNS.jsonl OUT.csv

Each view is a copy of the file of scripts/h3_grade_view.py with the grade column filled (0 or 1
in every row). A grader may give the grading sheet (scripts/h3_grade_sheet.py) instead: the grade is
then read from the column of that grader's position (grader1 for the first file, grader2 for the second).
OUT.csv has the columns of results/h3_grades.csv. agreed is filled where the two
graders gave the same grade and left empty where they differ: the graders settle those rows and
fill agreed by hand. A question is hard when grader 1 marked hard in at least one of its rows.
The script stops without writing when a grade is missing or the two views do not hold the same answers.
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.h3_grade_view import _read  # noqa: E402
from src.evaluate import H3_GRADE_COLUMNS  # noqa: E402


def _bit(x):
    """'1', '1.0' or ' 0 ' as 0/1; anything else is None."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return int(v) if v in (0, 1) else None


def _key(r):
    return r["method"], int(float(r["run"])), r["question_id"]


def merge(view1, view2, records):
    """Returns (sheet rows, problems that stop the merge, notes for the graders)."""
    # a view has a grade column; a grading sheet holds the grade in grader1 or grader2
    g1, g2 = ({_key(r): {**r, "grade": r["grade"] if "grade" in r else r[col]} for r in v}
              for v, col in ((view1, "grader1"), (view2, "grader2")))
    sha = {_key(r): r.get("answer_key_sha256") or "" for r in records if r.get("method") in ("tool", "paste", "router")}
    problems = [f"{name} and the runs do not hold the same answers: {sorted(set(g) ^ set(sha))[:5]}"
                for name, g in (("grader 1", g1), ("grader 2", g2)) if set(g) != set(sha)]
    for name, g in (("grader 1", g1), ("grader 2", g2)):
        blank = [k for k, r in g.items() if _bit(r["grade"]) is None]
        if blank:
            problems.append(f"{name}: {len(blank)} rows without a 0/1 grade, first {blank[:5]}")
    if problems:
        return [], problems, []
    hard = [{k[2] for k, r in g.items() if _bit(r["hard"]) == 1} for g in (g1, g2)]
    rows, differ = [], []
    for k in sorted(sha, key=lambda k: (k[0], k[2], k[1])):
        a, b = _bit(g1[k]["grade"]), _bit(g2[k]["grade"])
        if a != b:
            differ.append(k)
        rows.append({"method": k[0], "run": k[1], "question_id": k[2], "hard": int(k[2] in hard[0]),
                     "grader1": a, "grader2": b, "agreed": a if a == b else "", "answer_key_sha256": sha[k]})
    notes = [f"hard questions (grader 1): {len(hard[0])} {sorted(hard[0])}"]
    if hard[0] != hard[1]:
        notes.append(f"hard differs between the graders, grader 1 is used: {sorted(hard[0] ^ hard[1])}")
    notes.append(f"grader disagreements: {len(differ)} of {len(rows)} rows; fill agreed in these rows by hand")
    notes += [f"  {m} run {run} {q}" for m, run, q in differ]
    return rows, [], notes


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    with open(sys.argv[3], encoding="utf-8") as f:
        records = [json.loads(line) for line in f if line.strip()]
    sheet, problems, notes = merge(_read(sys.argv[1]), _read(sys.argv[2]), records)
    if problems:
        sys.exit("\n".join(problems))
    with open(sys.argv[4], "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=H3_GRADE_COLUMNS)
        w.writeheader()
        w.writerows(sheet)
    print("\n".join(notes))
    print(f"Wrote {len(sheet)} rows to {sys.argv[4]}")
