# Zippto Night Owl: Late-Night Delivery Profitability & Experiment Analysis

**India AI Hackathon — Data Analyst (Gen AI) Track**

Zippto is a 10-minute grocery delivery service operating across four Indian cities (`Bengaluru`, `Mumbai`, `Gurugram`, and `Hyderabad`). Following the Week 9 launch of midnight-to-4 AM delivery (`00:00–04:00 IST`, **"Night Owl"**) on `2026-09-28` and a randomized free-delivery A/B experiment across `42,000` assigned users, this project evaluates whether late-night orders generate profit or loss and provides an evidence-backed recommendation for the CFO.

---

## Executive Decision & Key Findings

**Recommendation:** **Do not roll out permanent blanket free delivery for late-night orders.** Pause the unconditional ₹25 fee waiver and test targeted pricing (e.g., minimum basket thresholds) alongside operating-hour optimization for the low-volume `02:00–04:00 IST` window.

### 1. Data Reconciliation & Cleaning (`340,249` Raw Rows → `316,981` Delivered Orders)
- **Zero silent drops:** `340,249` raw rows in `data/raw/orders.csv` reconcile exactly to `316,981` delivered orders (`173,726` since launch), `10,005` negative refund rows (`-R` suffix linked via `parent_order_id`), `8,661` cancelled orders, `900` isolated QA/test orders (`C_TEST_QA`), and `3,702` removed duplicates (`1,133` exact + `2,569` non-exact `order_id` duplicates with zero double-counting).
- **Timestamp & city standardization:** All `102,224` raw UTC (`...Z`) timestamps from `legacy_pos` were converted to `Asia/Kolkata` (`+05:30`), and `13` raw city spellings were standardized to `4` canonical cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`).

### 2. Late-Night Unit Economics (Post-Launch: `2026-09-28` to `2026-11-22 IST`)
- **Night order share:** `29,343` of `173,726` post-launch delivered orders (`16.89%`) occurred between `00:00` and `04:00 IST`.
- **Contribution margin (strict `cost_sheet.json` formula, including all `896` store-nights = `₹2,060,800.00` fixed cost):**
  - **Night CM per order:** **−₹21.52** (`−₹631,513.43` total; margin-refund-adjusted sensitivity: **−₹24.36**, full-refund-adjusted sensitivity: **−₹34.44**).
  - **Day CM per order:** **+₹97.17** (margin-refund-adjusted: **+₹94.88**, full-refund-adjusted: **+₹86.76**).
- **City performance (night CM/order):** **Hyderabad (−₹52.14)** and **Gurugram (−₹50.65)** had the deepest losses due to lower order density against the fixed `₹2,300/store-night` cost, compared with **Mumbai (−₹9.41)** and **Bengaluru (−₹1.77)**.
- **Night vs. Day operational metrics:**
  - **AOV:** `₹475.08` (night) vs. `₹575.30` (day) — `₹100.22` smaller basket at night.
  - **On-time delivery:** `80.31%` (15-min night promise) vs. `66.58%` (10-min day promise).
  - **Refund rate (% of GMV, parent-order attributed):** `2.72%` (night) vs. `1.81%` (day).
  - **Night repeat rate:** `85.72%` (`7,687` of `8,968` night customers placed `>= 2` night orders).
- **Hourly sensitivity (`₹575/store-hour` equal-hour view):** Under equal-hour store-cost allocation, `00:00–00:59 IST` is profitable (`+₹6.90/order`), whereas `03:00–03:59 IST` loses `−₹124.64/order`.

### 3. Free-Delivery A/B Experiment (`21,098` Treatment vs. `20,902` Control)
- **Order frequency lift:** Night orders per assigned user increased **+14.85%** (`0.7467` vs. `0.6501`, Welch `p = 1.66 × 10⁻¹⁰`; Mann-Whitney `p = 0.0160`).
- **Conversion & AOV flat:** Night user conversion moved `+1.67%` (`21.53%` vs. `21.18%`, `p = 0.3773`, not significant) and night AOV remained flat (`₹475.54` vs. `₹474.54`, `p = 0.7081`).
- **Profit erosion:** Waiving the `₹25` night delivery fee reduced **variable contribution margin per assigned user by ₹12.48** (`₹27.82` vs. `₹40.30`, `p < 1e-16`) and **full allocated contribution margin per assigned user by ₹19.17** (`−₹24.58` vs. `−₹5.41`, `p < 1e-16`).
- **Novelty effect fade:** Weekly order lift declined steadily from **+36.57%** in Week 9 (`p < 1e-16`) to **+7.47%** in Week 15 (`p = 0.0620`) and **−0.03%** in Week 16 (`p = 0.9940`), with a linear trend slope of `−4.258` percentage points/week (`R² = 0.814`, `p = 0.0022`).

---

## Methodology

1. **Read-Only Raw Data Profiling (`src/inspect_data.py`, `src/load_data.py`):** Inventories all raw CSV/JSON inputs inside `data/raw/`, records SHA-256 checksums to enforce raw data immutability, and profiles schemas and anomalies.
2. **Reproducible Cleaning & Auditing (`src/data_cleaning.py`):** Deduplicates exact and non-exact `order_id` rows without double-counting, converts mixed UTC/IST timestamps to `Asia/Kolkata`, normalizes city variants (`src/config.py`), isolates `is_test` records, links `-R` refund rows to parent orders, and constructs the 896-row `store_night_calendar.csv` spine (`16` night-enabled stores × `56` nights).
3. **Automated Data Quality Testing (`tests/test_data_cleaning.py`):** Verifies raw-file hashes, zero-drop row reconciliation, uniqueness, IST offsets, refund linkage, foreign keys, and store-night calendar bounds via `pytest`.
4. **Relational SQL Modeling & Cross-Validation (`sql/schema.sql`, `sql/q01`–`q17`, `src/sql_analysis.py`, `src/cm_validation.py`):** Builds `data/processed/zippto_analytics.db` with foreign-key enforcement (`PRAGMA foreign_keys = ON`), executes all KPI and unit-economics queries, cross-checks every SQL output against independent Pandas calculations, and documents strict plus refund-adjusted CM sensitivities.
5. **Statistical Experimentation (`src/experiment_analysis.py`):** Runs randomization balance checks (SRM, city distribution, tenure, pre-launch day activity), two-proportion z-tests, Welch's t-tests, Mann-Whitney U tests, customer-clustered standard errors, daytime spillover checks, and OLS weekly novelty-trend tests using SciPy and NumPy.
6. **Interactive Executive Dashboard (`dashboard/app.py`):** Read-only SQLite-backed Streamlit + Plotly application featuring seven vertical sidebar sections (`Overview`, `Trends`, `Cities`, `Economics`, `Experiment`, `Quality`, `Reports`) and interactive filters (`City`, `Include pre-launch`, `Week`, `Period`, `Experiment Group`, `Margin Basis`).

---

## Technology Stack

- **Data Engineering & Analytics:** Python, Pandas, NumPy
- **Database & Querying:** SQLite (`PRAGMA foreign_keys = ON`), SQL (CTEs, window functions), SQLAlchemy
- **Statistical Testing:** SciPy, NumPy *(Statsmodels listed as optional in `requirements.txt`)*
- **Dashboard & Visualization:** Streamlit, Plotly
- **Testing & Exploratory Workflows:** pytest, Jupyter (`requirements.txt`)

---

## Project Structure

```text
Zippto-Night-Owl/
├── dashboard/
│   └── app.py                         # Interactive 7-section Streamlit + Plotly CFO dashboard
├── data/
│   ├── raw/                           # Original immutable hackathon CSV/JSON inputs
│   ├── processed/                     # Generated cleaned CSVs, audit JSON & SQLite DB (gitignored)
│   └── tests/                         # Copy of data-cleaning test module
├── notebooks/                         # Exploratory analysis workspace
├── reports/                           # CFO memos, SQL results, experiment & validation reports
│   ├── cfo_memo.md
│   ├── cfo_decision_memo.md
│   ├── experiment_analysis.md
│   ├── sql_analysis_results.md
│   ├── contribution_margin_validation.md
│   ├── data_quality_report.md
│   ├── dataset_inspection.md
│   ├── final_cleaning_verification.md
│   ├── dashboard_validation.md
│   └── ai_judgment.md
├── sql/
│   ├── schema.sql                     # Normalized 12-table SQLite DDL
│   └── q01_*.sql ... q17_*.sql        # Standalone KPI, CM, and experiment SQL queries
├── src/
│   ├── config.py                      # Canonical city map, timezone, and cost-sheet loaders
│   ├── inspect_data.py                # Read-only raw schema & inventory profiler
│   ├── load_data.py                   # Read-only dataset loader & SHA-256 verification
│   ├── data_cleaning.py               # Reproducible cleaning, deduplication & audit pipeline
│   ├── sql_analysis.py                # SQLite builder & Q1–Q12 Pandas cross-validator
│   ├── cm_validation.py               # Hour × city CM validation & equal-hour sensitivity
│   └── experiment_analysis.py         # M4 statistical hypothesis tests & novelty checks
├── tests/
│   └── test_data_cleaning.py          # Automated pytest suite (12 validation checks)
├── questions.md                       # Official 12 business questions & definitions
├── requirements.txt                   # Python dependencies
├── .gitignore
└── README.md
```

---

## Setup & Execution Instructions

> **Note:** Intermediate generated files under `data/processed/` (such as `orders_cleaned.csv`) are excluded via `.gitignore`, while the verified SQLite analytics database (`data/processed/zippto_analytics.db`) is tracked so the Streamlit dashboard runs directly upon deployment. You can also regenerate all outputs locally from `data/raw/` using the steps below.

### 1. Create Environment & Install Dependencies

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Run the Reproducible Pipeline & Tests

```powershell
# 1. Inspect raw datasets (read-only)
python -m src.inspect_data

# 2. Run data cleaning, deduplication, and quality audit (generates data/processed/*.csv & cleaning_audit.json)
python -m src.data_cleaning

# 3. Run automated data quality tests
python -m pytest tests/test_data_cleaning.py -v

# 4. Build SQLite database (data/processed/zippto_analytics.db) & validate Q1–Q12 SQL vs. Pandas
python -m src.sql_analysis

# 5. Validate hour/city contribution margin (Q17) & sensitivity analysis
python -m src.cm_validation

# 6. Run A/B experiment statistical tests & weekly novelty checks (Q13–Q16)
python -m src.experiment_analysis
```

### 3. Launch the CFO Dashboard

```powershell
streamlit run dashboard/app.py
```
