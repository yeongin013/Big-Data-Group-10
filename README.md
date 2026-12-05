# Basket Insight Agent

**Mining Frequent Itemsets from Online Retail Transactions with an Upstage Solar Agent**

빅데이터개론 Group 10 project.

## Team

| Student ID | Name | Role |
|---|---|---|
| 2022270655 | 최영인 | 거래 데이터 정제, 송장별 장바구니 생성, 분석 실행 환경 정리 |
| 2022271329 | 정고은 | Solar 에이전트 연결, 규칙 조회 API와 시연 화면 구현, 답변 확인 |
| 2023270643 | 유찬 | 이후 기간의 규칙 검증, 인기 상품 기준선 비교, 실행 시간과 메모리 측정 |
| 2023271305 | 이현섭 | A-Priori·PCY 구현, 상품 쌍과 삼중항 탐색, 연관규칙 계산과 결과 검증 |

Changes from the role proposal in plan §7: 정고은 and 이현섭 swapped the algorithm and agent roles, run-time and memory measurement moved to evaluation, and the reproduction rehearsals moved to data. The H3 question set is written and graded by the data and evaluation members, and the agent member does not see it before the `agent-v1` tag (plan §3.4). This rule was not fully kept: see "H3 grading" below.

## Problem

An online retailer records hundreds of thousands of transactions. Finding which products customers buy together by hand is not feasible at that scale. Association-rule mining also has two problems of its own. It produces thousands of rules, which no one can read through. And when that many candidate rules are tested, many of them hold only by chance. This project finds product associations that hold over time and makes them easy to query in plain language.

## Data

We use the [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) dataset. It contains about 1 million order lines (about 40,000 baskets) from a UK-based online retailer, recorded between December 2009 and December 2011, and is licensed under CC BY 4.0. We analyse 2009-12 to 2011-11 (year 1 against year 2) and drop the partial month 2011-12. We treat each invoice as one basket. We remove cancellations and non-product rows, and we replace the `Customer ID` with a local number only in the local cache. Result files keep only aggregates.

Citation: Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D. Used under CC BY 4.0. We removed rows and aggregated the data as described above.

Raw data is not committed to this repository. To download it, run:

```bash
python scripts/download_data.py
```

The script saves `data/raw/online_retail_II.xlsx` and checks its SHA-256 checksum. It uses the `certifi` CA bundle from `requirements.txt`, so install the requirements first. Without `certifi` it falls back to the system CA store. If that gives an SSL certificate error on macOS, run it as `SSL_CERT_FILE=/etc/ssl/cert.pem python scripts/download_data.py`.

## Method

1. **Frequent itemsets (MMDS Chapter 6):** Implement A-Priori and PCY to find frequent item pairs (for triples, only the number of frequent triples is reported, in `t5_descriptive.csv`). Derive association rules with support, confidence, and lift. Compare the two algorithms on memory use and run time.
2. **Validation:** Mine rules on an earlier time window and check whether they still hold on a later window (H1). Separately, a shuffle null and Fisher's exact test with a Bonferroni correction estimate how many rules could appear by chance (MMDS §1.2).
3. **Baseline:** Compare HitRate@5 on held-out items against a popularity baseline (the five most common year-1 products) and against unfiltered pair rules.
4. **LLM agent:** Build an agent on Upstage Solar with tool calls such as `rules_for(product)`, `top_rules(min_support, min_confidence)`, and `season_filter(period)`. The agent answers questions such as "Which rules have high confidence during the peak season?" and cites the supporting support and confidence values.

## Results

The criteria were fixed before the results were seen (tag `plan-v0.6`). The numbers are from the reference machine and are in `results/`. The report draft is [`reviews/report_draft.md`](reviews/report_draft.md) (Korean).

| Hypothesis | Criterion for "yes" | Result |
|---|---|---|
| H1 stability over time | mean D = R_split − R_time½ ≤ 10 percentage points (10 seeds) | **No.** Mean D is 16.2 points (10.8 to 21.4) |
| H2 better than popularity | lower bound of the customer-level 95% CI ≥ +2 points in all 5 masking seeds | **Yes.** The difference is +4.8 to +5.1 points, and the smallest lower bound is +4.36 points. The unfiltered pair rules (B1) score higher than both: 17.3 to 17.6%, against 7.4 to 7.6% for the rules and 2.4 to 2.7% for popularity |
| H3 tool agent | question accuracy ≥ 80%, and more hard questions right than the keyword router | **No.** 17 of 30 questions right (56.7%), below 24 of 30. Hard questions: tool 1 of 13, router 0 of 13 |
| H4 (extension) Solar chooses the mining setting | same frequent pairs, and a shorter total time than the rule baseline in at least one condition | **No.** The rule baseline is the fastest in all four conditions |

## Reproduce

No API key is needed. From a clean checkout:

```bash
python3.14 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_data.py && python -m src.run_all   # about 12 minutes on the reference machine; T3 (shuffle null) is the longest step
python -m src.run_all --only F2                           # one table or figure: T1 to T6, F1, F2
```

If `python3.14` is not a command on your machine, make the environment with any Python 3.14 (`python -m venv .venv`). On Windows, activate it with `.venv\Scripts\activate`.

After a full run, `git status` shows `results/null_check.csv`, `results/t5_sensitivity.csv` and `results/timings.csv` as changed. Only their run-time columns differ (and the machine columns of `timings.csv` on another machine). Every other result file comes out the same as the committed one. One exception is possible on a slow machine: when one shuffle run of T3 takes more than 10 seconds, the code uses 20 shuffles in place of 100 (plan §3.3), and the null columns of `null_check.csv` then differ.

Run the tests (no pytest needed):

```bash
python -m tests.test_textbook && python -m tests.test_pcy_hash && python -m tests.test_evaluate && python -m tests.test_answer_key
python -m tests.test_answer_check && python -m tests.test_api && python -m tests.test_agent_tools   # agent, API and answer check, offline
python -m tests.test_role2_integration && python -m tests.test_mining_job
python -m tests.test_mining_selection && python -m tests.test_jobs   # H4 selection and job server, offline
python -m tests.test_slide_numbers   # every number in results/slide_numbers.csv equals its source cell
```

| ID | Output in `results/` |
|---|---|
| T1 | `cleaning_log.csv` |
| T2 | `pcy_compare.csv`, `timings.csv` (machine-dependent) |
| T3 | `h1_seeds.csv`, `h1_summary.csv`, `null_check.csv` |
| T4 | `h2.csv`, `h2_strata.csv` |
| T5 | `t5_sensitivity.csv`, `t5_descriptive.csv` |
| F1 | `f1_monthly_baskets.csv`, `f1_monthly_baskets.png` |
| F2 | `f2_conf_y1_y2.csv`, `f2_conf_y1_y2.png` |
| T6 | `h3_summary.csv` (built from `agent_runs.jsonl` and `h3_grades.csv`) |
| Agent tables | `rules_y1.csv`, `rules_season.csv` (rebuilt by a full `run_all`) |

The files in `results/` were rebuilt on the reference machine on 2026-11-24, after all member branches were merged. `selection_compare.csv` is from the H4 run on 2026-11-28, and `slide_numbers.csv` was added on 2026-11-29. The H3 grades and T6 (`h3_grades.csv`, `h3_summary.csv`) were added on 12/5. The numbers are frozen at tag `results-v1` (2026-12-05; the plan date was 12/3). A full `run_all` on the reference machine that day gave the committed files again, apart from the run-time columns. The third reproduction rehearsal passed on Windows on 12/3 (issue #9). `timings.csv` and the `seconds` columns depend on the machine. The merge record and the open points for the report are in [`reviews/integration_1124.md`](reviews/integration_1124.md).

**H3 grading (`results/h3_grades.csv`).** The sheet has one row per graded answer, with the columns `method` (`tool`, `paste` or `router`), `run`, `question_id`, `hard` (1 for a renamed-product or multi-call question), `grader1`, `grader2`, `agreed` (0 or 1) and `answer_key_sha256`. From the team decision on 2026-11-20 until the grading ended, the questions, the answer key and every file made from them stayed outside the repository. Before that, the question set was pushed to a public branch twice (11/8 and 11/18). The first set was thrown away. The agent is graded at `agent-v1`, a commit from 11/17, one day before the final set was pushed. Known problems, found after the grading and not corrected: two questions (Q02 and Q07) were cut at an unquoted comma when the file was read, so the agent got a shorter question; the router answer to Q28 has the agreed grade 0, while the same refusal sentence has the grade 1 in five other questions; and the SHA-256 values were committed on 11/18, one day after the `agent-v1` commit, not before the tag as plan §3.4 says. None of these changes the H3 verdict (see the limits in section 7 of the report draft). The run records (appended to `results/agent_runs.jsonl`), the grades and `h3_summary.csv` were committed on 12/5. The question file and the answer key (`tests/h3_questions.csv`, `tests/h3_answer_key.csv`) were committed the same day, and their SHA-256 values equal the ones in `reviews/h3_questions_sha256.txt`. The steps:

1. Run the agent in a checkout of the `agent-v1` tag: `python -m src.agent --eval QUESTIONS.csv --key ANSWER_KEY.csv --out RUNS.jsonl`, then `--router` with the same files. This gives 210 records (30 questions × 2 Solar methods × 3 runs, and 30 router answers).
2. `python -m src.answer_check RUNS.jsonl --questions QUESTIONS.csv --out ANSWER_CHECK.csv` labels each answer (see "Answer check" below).
3. `python scripts/h3_grade_view.py RUNS.jsonl QUESTIONS.csv ANSWER_KEY.csv VIEW.csv ANSWER_CHECK.csv` makes the view the graders read: the question, the rules the answer-key queries return, the answer and its tool calls. Set `H3_AGENT_ROOT` to the `agent-v1` checkout so the key queries run with that agent.
4. Each of the two graders fills `grade` (0 or 1 in every row) and `hard` in a copy of the view, without seeing the other copy.
5. `python scripts/h3_grade_merge.py GRADER1_VIEW.csv GRADER2_VIEW.csv RUNS.jsonl h3_grades.csv` builds the sheet. It leaves `agreed` empty where the graders differ and lists those rows. The graders settle them and fill `agreed` by hand.
6. With the runs appended to `results/agent_runs.jsonl` and the sheet at `results/h3_grades.csv`, `python -m src.run_all --only T6` builds `h3_summary.csv`. T6 fails while an `agreed` cell is empty, and when the SHA-256 of `tests/h3_answer_key.csv` or the SHA in the grade sheet differs from the one committed in `reviews/h3_questions_sha256.txt`.

`scripts/h3_grade_sheet.py RUNS.jsonl OUT.csv` makes the same sheet empty, for grading without the view. `scripts/grade_h3.py` grades only the keyword router and writes a different file (`h3_router_grading.csv`, outside the repository by default).

## Solar agent setup

The agent needs your own Upstage API key. Copy `.env.example` to `.env` and put the key after `UPSTAGE_API_KEY=`. Never commit `.env`. Then run:

```bash
pip install -r requirements.txt
python -m src.agent --ask "What goes with WHITE HANGING HEART T-LIGHT HOLDER?"
```

TLS uses the `certifi` CA bundle, so no certificate setup is needed.

Connection test (plan §3.4, due 11/17). It sends one plain message and one tool-call request, then appends the model ID, the date, and whether a tool call came back to `results/agent_runs.jsonl`:

```bash
python -m src.agent --ping
```

## Demo and rule API

The demo page and the rule API use only the Python standard library. Start them with:

```bash
python -m src.api            # http://127.0.0.1:8000
```

- **Ask the agent:** type a question and choose Solar with tools, Solar with the pasted table, or the keyword router. The page shows the answer, every tool call with the rules it returned, and an answer check. Without a key, only the router is available.
- **Browse rules:** the three agent tools (`rules_for`, `top_rules`, `season_filter`) as forms.
- **API:** `GET /api/rules_for?product=`, `GET /api/top_rules?min_support=&min_confidence=&limit=`, `GET /api/season_filter?period=`, `POST /api/ask {"question", "method"}`, `GET /api/health`. See `src/api.py`.

- **Job history (H4 extension):** submit a mining job with a dataset (`y1` or `all`), a support, a memory budget and a selection strategy (`rules`, `solar_once` or `solar_pilot`). The server stores the job in SQLite (`data/jobs/jobs.sqlite`), a worker thread chooses the setting, and a separate Python process does the full count. The page shows the memory estimate of each setting against the budget, the selection steps, the timings, and the top pairs with product names. A job can be opened by address, for example `http://127.0.0.1:8000/#jobs/7`. API: `POST /api/jobs`, `GET /api/jobs` (20 newest), `GET /api/jobs/{id}`, `GET /api/jobs/{id}/results` (add `?format=csv` for a download, `&limit=` for the first rows). See `src/jobs.py` and [`reviews/h4_progress.md`](reviews/h4_progress.md). Offline test: `python -m tests.test_jobs`. PCY jobs also record the time of each pass. The comparison experiment is `python scripts/run_selection_compare.py` (calls Solar, reference machine only). It stops at the start if `UPSTAGE_API_KEY` is missing, keeps its jobs in `data/jobs/selection_compare/` apart from the jobs of the page, and writes `results/selection_compare.csv` with the commit and the run time in every row. The columns are described in [`plan/selection_compare.md`](plan/selection_compare.md).

**Answer check (`src/answer_check.py`).** It applies the plan §3.4 number rules automatically. Every number in an answer must appear in the question or in the output of a tool called for that answer. Ratios may differ by ±0.005, counts must match exactly, and 43% counts as 0.43. Answers are labelled `ok`, `invented` (a number with no source), `no_numbers` (rules were found but none are cited), `refusal`, or `unclear`. To check a whole run log:

```bash
python -m src.answer_check results/agent_runs.jsonl --questions QUESTIONS.csv --out answer_check.csv
```

This is a check, not the H3 grade. The graders still compare answers with the answer key. The example questions on the demo page were written for the demo and do not come from the H3 question set.

## Plan

The project plan is in [`plan/plan_v0.6.md`](plan/plan_v0.6.md) (Korean). The evaluation criteria were frozen at tag `plan-v0.6` (commit `685efa9`). After the tag, the file changed only to drop rubric-point labels and internal review scores, and to add the agile process section in §6. The criteria in §1 are unchanged (check with `git diff plan-v0.6 HEAD -- plan/plan_v0.6.md`).

## Documents

| File | Content |
|---|---|
| [`plan/plan_v0.6.md`](plan/plan_v0.6.md) | The frozen plan. `plan_v0.1.md` to `plan_v0.5.md` are the earlier versions |
| [`plan/selection_compare.md`](plan/selection_compare.md) | H4 comparison: conditions, columns of `selection_compare.csv`, full result tables |
| [`plan/solar_mining_tools.md`](plan/solar_mining_tools.md), [`plan/solar_selection_integration.md`](plan/solar_selection_integration.md) | H4 interfaces: `MiningJob` and `MiningSelector` |
| [`reviews/report_draft.md`](reviews/report_draft.md) | Final report draft with the H4 appendix |
| [`reviews/h4_progress.md`](reviews/h4_progress.md) | H4 decisions and dated work record |
| [`reviews/integration_1124.md`](reviews/integration_1124.md) | Merge of the member branches, rebuilt results, second rehearsal, H3 run record |
| [`reviews/change_requests.md`](reviews/change_requests.md) | Requests to each member and the branch checks (11/14 to 11/25) |
| [`reviews/merge_review.md`](reviews/merge_review.md), [`reviews/draft1_review.md`](reviews/draft1_review.md) | Earlier reviews (11/11 and 11/5) |
| [`reviews/h3_questions_sha256.txt`](reviews/h3_questions_sha256.txt), [`reviews/goeun_h3_check.md`](reviews/goeun_h3_check.md), [`reviews/upstage_terms_check.md`](reviews/upstage_terms_check.md) | H3 file hashes, the H3 exposure check, the Upstage terms check |

## Deliverables

- A reproducible pipeline with fixed seeds, runnable from a clean checkout, that covers preprocessing, A-Priori, and PCY
- A performance comparison of A-Priori and PCY (memory and time)
- A year-1 rule set with the year-2 confidence of each rule (`results/f2_conf_y1_y2.csv`). H1 is "no", so the set is not called validated
- A Solar-based agent that answers questions about the rules
- An extension (H4, outside the frozen plan): a job server in which Solar chooses the mining setting (A-Priori, or PCY with one of two bucket counts), and a comparison of three selection strategies. Result (11/28, reference machine, [`results/selection_compare.csv`](results/selection_compare.csv)): the frequent pairs are the same as in the fixed runs in all 60 jobs, and the rule baseline has the shortest total time in all four conditions, so the answer to H4 is "no". In the two conditions with support 0.25% only one setting (`pcy_large`) fits the memory budget, so there Solar has nothing to choose and the difference is the selection time alone
- A final report and presentation that cover the rubric items: question and scope, method and justification, what the method discards, reproducibility, and delivery
