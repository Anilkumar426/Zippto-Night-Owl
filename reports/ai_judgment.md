# Zippto Night Owl: AI Judgment Documentation (M7)

**Project:** Zippto Night Owl — India AI Hackathon  
**Track:** Data Analyst (Gen AI)  
**Document Purpose:** Honest reflection on where AI helped, how every output was verified, a real mistake caught during development, and where human judgment was essential.

*(Note: The project root currently contains `DATASET_README.md` instead of `README.md`.)*

---

## 1. Where AI Helped

- **Dataset understanding and inspection:** AI-assisted development was used to build and run a read-only profiler (`src/inspect_data.py`) to inspect the 7 raw data files in `data/raw/` (excluding metadata files such as `.gitkeep`) and `questions.md`, discovering row counts, schemas, 13 raw city spellings, mixed UTC vs. naive IST timestamps, inline `-R` refund rows, and the 917 test rows (`C_TEST_QA`). Results were saved in `reports/dataset_inspection.md`.
- **Data cleaning and quality checks:** AI-assisted development was used to build the modular pipeline in `src/data_cleaning.py` and the automated test suite in `tests/test_data_cleaning.py` (`12 passed in 2.84 seconds`). It standardized timestamps to `Asia/Kolkata`, normalized cities to 4 canonical names, removed 3,702 duplicates without double-counting (`1,133` exact + `2,569` non-exact), isolated 900 unique test orders, and built the 896-row `store_night_calendar.csv` spine.
- **SQL query development:** AI designed the normalized SQLite schema (`sql/schema.sql`, 12 tables, `PRAGMA foreign_keys = ON`, 0 foreign-key violations) and wrote 17 standalone SQL queries (`sql/q01`–`sql/q17`) covering all 12 hackathon questions, experiment checks, and hour/city contribution margin.
- **Contribution margin analysis:** AI implemented `src/cm_validation.py` and `sql/q17_contribution_margin_hour_city.sql`, separating strict `cost_sheet.json` contribution margin (`−₹21.52/order` night vs. `+₹97.17/order` day) from two refund sensitivities and adding an equal-hour fixed-cost allocation view (`₹575/store-hour`).
- **A/B experiment analysis:** AI built `src/experiment_analysis.py` to run `q13`–`q16`, perform randomization balance checks (SRM, city, tenure, pre-launch orders/GMV), compute 95% confidence intervals and p-values using SciPy/NumPy (including cluster-robust SEs by `customer_id`), and check weekly novelty effects across Weeks 9–16.
- **Dashboard development:** AI built the 6-tab Streamlit + Plotly CFO dashboard in `dashboard/app.py` (`Summary`, `Comparison`, `Cities`, `Hours`, `Experiment`, `Quality`) reading strictly read-only from `data/processed/zippto_analytics.db` with interactive filters.
- **Report and CFO memo preparation:** AI drafted structured markdown reports (`reports/data_quality_report.md`, `reports/final_cleaning_verification.md`, `reports/sql_analysis_results.md`, `reports/experiment_analysis.md`, `reports/contribution_margin_validation.md`, `reports/dashboard_validation.md`, and `reports/cfo_memo.md`).

---

## 2. How We Verified AI Output

We never accepted AI-generated numbers on trust. Every stage had an independent check:

- **SQL results cross-checked using Pandas:** In `src/sql_analysis.py`, every single one of Q1–Q12 was recomputed independently in Pandas directly from the cleaned CSVs and asserted to match SQLite (`12 / 12 PASSED`).
- **Contribution margin calculations independently validated:** In `src/cm_validation.py`, Q17 results at the hour, city × hour (16 cells), city all-night, and total-night grains were cross-checked against Pandas (max diff `₹0.0047`), Q6 (`diff = 0.0000`), and Q7 (`diff = 0.0000`).
- **Fixed store costs checked for duplication:** Verified that `store_night_calendar` contains exact `16 × 56 = 896` rows (`0` missing, `0` extra, `0` non-night-enabled stores) and that total fixed night store cost equals **`₹2,060,800.00`** across every single SQL grain (`HOUR`, `CITY_HOUR`, `CITY_ALL_NIGHT`, `TOTAL_NIGHT`) with zero join duplication.
- **Raw data immutability & duplicate audit:** `src/data_cleaning.py` verified byte-for-byte SHA-256 checksums on the 7 raw data files before and after cleaning, and `reports/final_cleaning_verification.md` independently checked all `3,702` duplicates, `102,224` UTC rows, `900` test orders, and `10,005` refund links (`8 / 8 PASS`).
- **Dashboard metrics compared against SQL reports:** Called `load_all_data()` from `dashboard/app.py` (no standalone dashboard validation Python script) and verified 14 core KPIs (Q1–Q7, Q9, Q17) matched the SQL analysis reports identically (`14 / 14 PASS`; evidence documented in `reports/dashboard_validation.md`, lines 49–62).
- **Dashboard runtime tested using Streamlit AppTest:** Executed `AppTest.from_file('dashboard/app.py', default_timeout=30).run()`, confirming `0` exceptions, `0` errors, `0` warnings, and all `6` tabs rendering cleanly.

---

## 3. One Mistake or Risk

**Actual mistake caught during development (hardcoded narrative text vs. computed statistics):**

- **What happened:** In the first version of `src/experiment_analysis.py`, the plain-language summary text under the weekly novelty check was written assuming no trend existed — it printed *"no statistically significant downward trend (`p = 0.0022`)"* even though the actual computed slope was **`−4.258` percentage points/week** with **`p = 0.0022`** (a *very strong* fading novelty effect dropping from `+36.57%` in Week 9 to `−0.03%` in Week 16).
- **Also caught in the same review:** The randomization balance text initially claimed all 5 checks had `p >= 0.05`, even though average tenure had a small statistically significant difference (`−2.95` days, `p = 0.0088`).
- **How it was detected:** By reading the generated `reports/experiment_analysis.md` line by line and comparing every written sentence directly against the actual p-values and table rows.
- **How it was corrected:** Both text blocks in `src/experiment_analysis.py` were updated to reflect the true statistical output (using `stats.norm.sf` / `stats.t.sf` for tiny p-values so they format as `< 1e-16` instead of `0.00e+00`), and the script was re-run to regenerate a clean, accurate report.

*(A second genuine risk caught early: `df.drop_duplicates()` alone would have missed `2,569` non-exact duplicate `order_id` rows caused by UTC-vs-IST formats and raw city spelling variants. Normalizing timestamps and cities first removed all `3,702` duplicates cleanly.)*

---

## 4. Human Judgment

AI can write fast code and clean charts, but several key business decisions required human interpretation:

- **Choosing the right experiment metric:** Looking only at the headline `+14.85%` order lift makes free delivery look successful. Human judgment was required to focus on **variable contribution margin per assigned user** (`−₹12.48/user`, `p < 1e-16`) because waived ₹25 fees directly erode profit while fixed store costs remain sunk whether a user is in control or treatment.
- **Why higher order volume does not automatically mean higher profit:** Each extra free-delivery night order still had a **₹58** rider cost and **₹7** packaging cost, with flat AOV (`₹475.54` vs. `₹474.54`). Without a fee or a larger basket, extra orders simply spread the loss differently — and by Week 16, the extra volume vanished completely.
- **Refund ownership and cost assumptions:** `cost_sheet.json` did not state whether Zippto absorbs `0%`, `22%` margin loss, or `100%` of refunded GMV. Rather than letting AI invent a business rule, we kept the literal `cost_sheet.json` formula as primary and reported both refund-adjusted options side by side as sensitivities.
- **Understanding fixed-cost allocation limits:** Under `cost_sheet.json`'s order-weighted allocation, all 4 night hours looked equally unprofitable (~`−₹21/order`). Adding an equal-hour **sensitivity analysis** (`₹575/store-hour` — not a proven operating-cost fact) suggested that `00:00–00:59 IST` could be profitable (`+₹6.90/order`) while `03:00–03:59 IST` burns `−₹124.64/order`. Shorter operating hours (`00:00–02:00 IST`) should therefore be treated as a **proposal for a controlled follow-up experiment**, not an immediate assumed saving.

---

## 5. Final Reflection

- **What I learned:** AI is a huge force multiplier for data profiling, modular Python, SQL generation, and building a clean Streamlit dashboard quickly. However, AI can still produce confident-sounding text that contradicts its own numbers (like our novelty-trend text bug), so **reading every report, cross-checking SQL with Pandas, and questioning every assumption** are non-negotiable.
- **What I would improve in the next version:**
  1. Replace any remaining static prose in Python report generators with strictly conditional templates driven directly by computed p-values and signs.
  2. Install `statsmodels` so cluster-robust regressions and CUPED tenure-adjusted experiment checks can be validated against a standard library implementation.
  3. Add a `README.md` in the root (currently named `DATASET_README.md`) summarizing how to reproduce the full pipeline from raw data to dashboard.
  4. Propose a **controlled follow-up experiment** testing a minimum-basket threshold and shorter operating hours (`00:00–02:00 IST`) before making permanent changes.


### Automated Test Verification

The data-cleaning test suite was executed using:

`python -m pytest tests/test_data_cleaning.py -v`

Result: 12 passed in 2.84 seconds.

All 12 tests passed, covering output files, raw-data preservation,
row reconciliation, duplicate handling, test-order exclusion,
city standardization, IST timestamps, refund linkage,
foreign-key integrity, imputation checks, and store-night calendar bounds.

No test failures were reported.