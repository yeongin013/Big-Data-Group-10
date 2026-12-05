"""Every number on the slides comes from a results file (plan v0.6, section 5).

results/slide_numbers.csv has one row for each number:
  slide   slide number in slides/slides.md (empty until the slides exist)
  shown   the text on the slide, for example 71% or 1,067,371
  source  a CSV file in results/
  row     which row: column=value pairs joined with ";" (empty when the file has one row)
  column  a column name, or mean(col), median(col), min(col), max(col), count() over the matching rows
  format  a Python format string for the value, for example {:.0%} or {:,}
  note    what the number is

Check 1: the source value, formatted, is exactly the text in `shown`.
Check 2: every number in slides/slides.md is in a `shown` cell. A line with [[nocheck]] is skipped
(page numbers, dates, student numbers, and numbers that depend on the machine).
"""
import csv
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "results" / "slide_numbers.csv"
SLIDES = ROOT / "slides" / "slides.md"
AGG = {"mean": statistics.mean, "median": statistics.median, "min": min, "max": max}
NUMBER = re.compile(r"(?<![A-Za-z@\d.])(?:\d[\d,.]*\d|\d)")  # H1, T6, B0.25 and HitRate@5 are names, not numbers


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def num(text):
    try:
        return int(text)
    except ValueError:
        return float(text)


def value(source, row, column):
    rows = read(ROOT / "results" / source)
    for part in filter(None, row.split(";")):
        key, _, want = part.partition("=")
        rows = [r for r in rows if r[key] == want]
    agg = re.fullmatch(r"(\w+)\((\w*)\)", column)
    if not agg:
        assert len(rows) == 1, f"{source} [{row}] matches {len(rows)} rows, need exactly 1"
        return num(rows[0][column])
    name, col = agg.groups()
    if name == "count":
        return len(rows)
    assert rows, f"{source} [{row}] matches no rows"
    return AGG[name]([num(r[col]) for r in rows])


def unlisted(lines, shown):
    """Numbers in the slide lines that are in no `shown` cell. Lines with [[nocheck]] are skipped."""
    known = {n for s in shown for n in NUMBER.findall(s)}
    return [(i, n) for i, line in enumerate(lines, 1) if "[[nocheck]]" not in line
            for n in NUMBER.findall(line) if n not in known]


def test_values_match_sources():
    table = read(TABLE)
    assert table, "slide_numbers.csv is empty"
    for r in table:
        got = r["format"].format(value(r["source"], r["row"], r["column"]))
        assert got == r["shown"], f"{r['note']}: slide says {r['shown']}, {r['source']} gives {got}"


def test_unlisted():
    shown = ["71%", "1,067,371", "+4.8%p"]
    assert unlisted(["규칙의 71%가 유지됐다", "원본 1,067,371행"], shown) == []
    assert unlisted(["규칙의 72%가 유지됐다"], shown) == [(1, "72")]
    assert unlisted(["12/8 발표 [[nocheck]]", "차이는 +4.8%p"], shown) == []
    assert unlisted(["H2는 예, HitRate@5, T6, B0.25, H10"], shown) == []


def test_slides_use_listed_numbers():
    if not SLIDES.exists():  # the slides are due on 12/5
        return
    missing = unlisted(SLIDES.read_text(encoding="utf-8").splitlines(), [r["shown"] for r in read(TABLE)])
    assert not missing, f"numbers in slides.md that are not in slide_numbers.csv (line, number): {missing}"


if __name__ == "__main__":
    for name, f in sorted(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
