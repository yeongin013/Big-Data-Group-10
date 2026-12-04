"""Small hand-made checks for src/evaluate.py and src/null_model.py. Run: python -m tests.test_evaluate"""
import math
from collections import Counter
from unittest.mock import patch

import numpy as np
import pandas as pd

from src import evaluate as ev, null_model as nm


def _b(*baskets):
    return pd.DataFrame({"items": [tuple(sorted(t)) for t in baskets]})


def _r(*pairs):
    return pd.DataFrame(pairs, columns=["antecedent", "consequent"])


def test_holds_edge_cases():
    ev_b = _b("ab", "ab", "ab", "a", "c", "c")  # a in 4, b in 3, both 3 -> conf .75, lift .75/(3/6) = 1.5
    h = ev.holds(_r(("a", "b"), ("a", "z"), ("z", "a")), ev_b, min_ante=1)
    assert list(h) == [True, False, False]  # consequent z absent; antecedent z absent
    assert not ev.holds(_r(("a", "b")), ev_b, min_ante=5).iloc[0]  # antecedent in 4 < 5 baskets
    # consequent in every basket: conf 1 but lift = 1 -> not held
    assert not ev.holds(_r(("a", "b")), _b("ab", "ab", "b"), min_ante=1).iloc[0]


def test_recommend_and_hitrate():
    idx = {"a": [("b", 0.9, 0.1), ("c", 0.8, 0.2)], "d": [("c", 0.9, 0.3), ("e", 0.9, 0.1)]}
    b0 = ["z", "a", "y", "b"]
    # c: max conf .9 via d (support .3) beats b (.9, .1) and e (.9, .1); b < e by code; fill from B0 skipping visible
    assert ev.recommend(("a", "d"), idx, b0) == ["c", "b", "e", "z", "y"]
    assert ev.recommend(("a",), {}, b0) == ["z", "y", "b"]  # B0 alone, visible a removed
    # toy HitRate: mask one item per basket
    cases = [(("a",), "b"), (("a",), "q"), (("d",), "e")]
    hits = [m in ev.recommend(v, idx, b0, k=2) for v, m in cases]
    assert hits == [True, False, True] and abs(np.mean(hits) - 2 / 3) < 1e-12


def test_fisher_small_case():
    # N=10, K=4, m=4, a=3: P(X>=3) = [C(4,3)C(6,1) + C(4,4)C(6,0)] / C(10,4) = 25/210
    assert abs(nm.fisher_greater(3, 4, 4, 10) - 25 / 210) < 1e-12
    assert abs(nm.fisher_greater(0, 4, 4, 10) - 1.0) < 1e-12
    assert abs(nm.fisher_greater(4, 4, 4, 10) - 1 / math.comb(10, 4)) < 1e-12


def test_max_product_support():
    assert nm.max_product_support([]) == 0.0
    assert nm.max_product_support([(1, 2), (1,), (2,)]) == 2 / 3


def test_shuffle_keeps_margins():
    bs = [tuple("abc"), tuple("ab"), tuple("acd"), tuple("bd"), tuple("a")]
    out, left = nm.shuffle(bs, np.random.default_rng(0))
    assert left == 0 and all(len(set(t)) == len(t) for t in out)
    assert sorted(map(len, out)) == sorted(map(len, bs))
    assert Counter(i for t in out for i in t) == Counter(i for t in bs for i in t)


def test_split_reaches_target():
    df = pd.DataFrame({"customer": [3, 3, 1, -1, -1, 2], "invoice": ["6", "5", "4", "3", "2", "1"]})
    ids, sizes = ev._units(df)
    assert list(ids) == [2, 2, 0, 4, 3, 1] and list(sizes) == [1, 1, 2, 1, 1]  # members by number, then guests by invoice
    m = ev._split(ids, sizes, 3, np.random.default_rng(0))
    assert m.sum() >= 3 and m[0] == m[1]  # same customer stays on one side


def test_ci_is_reproducible():
    d = np.array([0.0, 1.0, 1.0, 0.0])
    unit = np.array(["a", "a", "b", "b"])
    assert np.array_equal(ev._ci(d, unit, 100, seed=7), ev._ci(d, unit, 100, seed=7))


def test_sensitivity_helpers():
    baskets = pd.DataFrame({
        "items": [("a", "b"), ("a", "c"), ("a", "b"), ("d",)],
        "year": [1, 1, 2, 2],
        "customer": [1, 2, 1, -1],
    })
    rules = pd.DataFrame({"antecedent": ["a"], "consequent": ["b"]})
    assert len(ev.top5_filter(rules, baskets)) <= 1
    trimmed = ev.drop_top1pct(baskets)
    assert set(trimmed.columns) == set(baskets.columns)


def test_merge_same_day_combines_member_invoices_but_not_guests():
    lines = pd.DataFrame({
        "invoice": ["m1", "m2", "g1", "g2"],
        "code": ["A", "B", "A", "B"],
        "description": ["a", "b", "a", "b"],
        "quantity": [1, 1, 1, 1],
        "date": pd.to_datetime(["2010-01-01 09:00", "2010-01-01 15:00",
                                 "2010-01-01 09:00", "2010-01-01 15:00"]),
        "price": [1.0] * 4,
        "customer": [7, 7, -1, -1],
        "country": ["UK"] * 4,
    })
    baskets = ev.merge_same_day(lines)
    member = baskets[baskets.customer == 7].iloc[0]
    assert tuple(member["items"]) == ("A", "B")
    assert len(baskets[baskets.customer == 7]) == 1
    assert len(baskets[baskets.customer == -1]) == 2


def test_sensitivity_changed_flag():
    b = pd.DataFrame({
        "items": [("a", "b"), ("a", "c")],
        "year": [1, 2],
        "customer": [1, 1],
        "country": ["UK", "UK"],
    })
    calls = {"h1": 0, "h2": 0}

    def fake_h1(*args, **kwargs):
        calls["h1"] += 1
        summary = {"mean_D": 0.10, "H1_yes": calls["h1"] == 1, "n_rules_full": 1}
        return pd.DataFrame({"n_rules": [1]}), summary

    def fake_h2(*args, **kwargs):
        calls["h2"] += 1
        per = pd.DataFrame({"diff": [0.05], "ci_cust_lo": [0.03],
                            "H2_yes": [calls["h2"] == 1]})
        return per, pd.DataFrame()

    with patch.object(ev, "h1", side_effect=fake_h1), \
         patch.object(ev, "h2", side_effect=fake_h2), \
         patch.object(ev, "merge_same_day", return_value=b):
        out = ev.sensitivity(b, lines=pd.DataFrame(), h1_seeds=range(1), mask_seeds=range(1), n_boot=1)
    assert not bool(out.loc[0, "changed"])
    assert out["changed"].iloc[1:].all()


def test_qty_overlap():
    # rule a->b is in 2 baskets with 1 unit each (weight 4); rule c->d is in 1 basket with 50 units each (weight 100)
    lines = pd.DataFrame({"invoice": [1, 1, 2, 2, 3, 3], "code": list("ababcd"), "quantity": [1, 1, 1, 1, 50, 50]})
    rules = pd.DataFrame({"antecedent": ["a", "c"], "consequent": ["b", "d"], "support": [0.2, 0.1]})
    assert ev.qty_overlap(rules, lines, k=1) == 0  # top by support is a->b, top by quantity is c->d
    assert ev.qty_overlap(rules, lines, k=2) == 2


def test_h3_table():
    assert [round(x, 3) for x in ev.wilson(24, 30)] == [0.627, 0.905]  # plan §1: about 63~90%
    assert ev.mcnemar_exact(0, 0) == 1.0 and math.isclose(ev.mcnemar_exact(5, 0), 2 / 32)
    # 5 questions, Q1 and Q2 hard. tool: Q1..Q4 right in 2 of 3 runs, Q5 in 1 of 3. paste: only Q3 right. router: Q2, Q3.
    right = {"tool": {"Q1": 2, "Q2": 2, "Q3": 2, "Q4": 2, "Q5": 1}, "paste": {"Q3": 3}, "router": {"Q2": 1, "Q3": 1}}
    rows, runs = [], [{"method": "ping"}]
    for method, n_runs in (("tool", 3), ("paste", 3), ("router", 1)):
        for q in ("Q1", "Q2", "Q3", "Q4", "Q5"):
            for run in range(1, n_runs + 1):
                ok = int(run <= right[method].get(q, 0))
                rows.append([method, run, q, int(q in ("Q1", "Q2")), ok, ok, ok, "k"])
                runs.append({"method": method, "run": run, "question_id": q, "answer_key_sha256": "k"})
    g = pd.DataFrame(rows, columns=ev.H3_GRADE_COLUMNS)
    g.loc[0, "grader2"] = 0  # one disagreement, settled as right
    t, v = ev.h3_table(g, runs, "k")
    t = t.set_index("method")
    assert list(t.n_correct[["tool", "paste", "router"]]) == [4, 1, 2]
    assert t.n_split_questions["tool"] == 5 and t.n_grader_disagreements["tool"] == 1
    assert list(t.n_hard_correct[["tool", "router"]]) == [2, 1]
    assert v["cond1_accuracy_ge_80"] and v["cond2_hard_beats_router"] and v["H3_yes"]
    assert math.isclose(v["mcnemar_p_tool_vs_paste"], 0.25)  # tool-only right: Q1, Q2, Q4; paste-only: none
    from scripts import h3_grade_sheet
    sheet = pd.DataFrame(h3_grade_sheet.rows(runs))  # empty sheet: same answers as the grades, ping skipped
    assert list(sheet.columns) == ev.H3_GRADE_COLUMNS and len(sheet) == len(g)
    assert set(zip(sheet.method, sheet.run, sheet.question_id)) == set(zip(g.method, g.run, g.question_id))
    from scripts import h3_grade_view  # grading view: same rows in the same order, with the expected rules
    rule = dict.fromkeys(["antecedent", "antecedent_name", "consequent", "consequent_name", "count", "lift"], "x")
    tools = {"t": lambda product: {"n_rules": 1, "rules": [{**rule, "rule_id": "Y001", "support": 0.02,
                                                            "confidence": 0.6}]} if product == "a" else
             {"n_rules": 0, "rules": []}}
    key = {"Q1": [{"id": "Q1", "kind": "answer", "tool": "t", "args": '{"product": "a"}'}],
           "Q2": [{"id": "Q2", "kind": "trap", "tool": "t", "args": '{"product": "none"}'}]}
    view = h3_grade_view.rows(runs, {"Q1": "what?"}, key, tools, {("tool", "1", "Q1"): {"verdict": "ok"}})
    assert [(r["method"], r["run"], r["question_id"]) for r in view] == list(zip(sheet.method, sheet.run, sheet.question_id))
    first = next(r for r in view if (r["method"], r["run"], r["question_id"]) == ("tool", 1, "Q1"))
    assert first["question"] == "what?" and first["check_verdict"] == "ok" and first["kind"] == "answer"
    assert "Y001" in first["expected"] and "confidence 0.6" in first["expected"]
    trap = next(r for r in view if r["question_id"] == "Q2")
    assert trap["expected"].startswith("TRAP") and "-> 0 rules" in trap["expected"]
    assert next(r for r in view if r["question_id"] == "Q3")["kind"] == "NOT IN KEY"
    from scripts import h3_grade_merge  # two filled views -> the sheet; agreed stays empty where the graders differ
    grade = {c: dict(zip(zip(g.method, g.run, g.question_id), g[c])) for c in ("grader1", "grader2")}
    filled = [[{**r, "grade": str(grade[c][(r["method"], r["run"], r["question_id"])]), "run": str(r["run"]),
                "hard": "1" if r["question_id"] in ("Q1", "Q2") and r["run"] == 1 else ""} for r in view]
              for c in ("grader1", "grader2")]
    merged, problems, notes = h3_grade_merge.merge(filled[0], filled[1], runs)
    m = pd.DataFrame(merged)
    assert not problems and list(m.columns) == ev.H3_GRADE_COLUMNS and any("disagreements: 1 of" in n for n in notes)
    assert list(m.agreed).count("") == 1 and list(m.hard) == list(sheet.question_id.isin(["Q1", "Q2"]).astype(int))
    try:
        ev.h3_table(m, runs, "k")
        raise AssertionError("an empty agreed cell must fail")
    except ValueError:
        pass
    m["agreed"] = m.agreed.replace("", 1)  # the graders settle the one disagreement as right
    assert ev.h3_table(m, runs, "k")[1] == v
    as_sheet = [{"method": r["method"], "run": r["run"], "question_id": r["question_id"], "hard": r["hard"],
                 "grader1": r["grade"], "grader2": "", "agreed": ""} for r in filled[0]]  # grader 1 filled the sheet
    assert h3_grade_merge.merge(as_sheet, filled[1], runs)[0] == merged
    filled[1][0]["grade"] = ""
    assert h3_grade_merge.merge(filled[0], filled[1], runs)[1] and h3_grade_merge.merge(filled[0][1:], filled[0], runs)[1]
    for bad in (lambda: ev.h3_table(g, runs, "other"), lambda: ev.h3_table(g, runs[:-1], "k")):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError("mismatched key or missing run must fail")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
