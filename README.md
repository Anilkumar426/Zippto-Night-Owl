# Zippto Night Owl: Are Late-Night Orders Making or Losing Money?

India AI Hackathon — Data Analyst (Gen AI) Track

## Business Problem

Zippto is a 10-minute grocery delivery application operating in four cities. It launched midnight-to-4 AM delivery ("Night Owl") and introduced a random free-delivery experiment for half of its assigned users.

The CFO wants to understand whether late-night deliveries generate profit or losses.

## Project Status

**Stage: Initialized (awaiting raw datasets)**

- Project directory structure and base files are initialized.
- No raw dataset files were found in `data/raw/` yet, and `questions.md` has not been located yet.
- No data cleaning, SQL modeling, statistical analysis, or dashboard implementation has been started yet.

## Project Structure

```text
Zippto-Night-Owl/
├── data/
│   ├── raw/              # Original, immutable source files (never edit directly)
│   └── processed/        # Cleaned, validated, and analysis-ready datasets
├── notebooks/            # Exploratory Data Analysis (EDA) notebooks
├── src/                  # Reusable Python modules (one task per module)
│   ├── __init__.py
│   └── inspect_data.py   # Read-only raw dataset inventory & schema profiler
├── sql/                  # SQLite/PostgreSQL DDL, ingestion, and KPI queries
├── dashboard/            # Streamlit + Plotly app (to be built after analysis)
├── reports/              # Exported summaries, charts, and executive briefs
├── tests/                # Unit and data-quality validation tests (pytest)
├── .gitignore
├── requirements.txt
└── README.md
```

## Technology Stack

- **Data Manipulation:** Python, Pandas, NumPy
- **Database & Querying:** SQL, SQLite (local default) / PostgreSQL (optional)
- **Statistics & Experimentation:** SciPy, Statsmodels
- **Visualization & App:** Plotly, Streamlit
- **Testing & Notebooks:** pytest, Jupyter

## Setup Instructions (Windows PowerShell)

```powershell
# 1. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Copy the original hackathon files into data/raw/
#    (and place questions.md in the project root or data/raw/)

# 4. Run the read-only raw data inspection script
python -m src.inspect_data
```

## Rules & Principles

1. **Preserve Raw Data:** Files in `data/raw/` are strictly read-only.
2. **No Assumptions:** Do not assume column names, joins, missing-value meanings, or business rules before inspecting the actual files.
3. **Reproducibility:** Separate ingestion, cleaning, feature engineering, statistical testing, and visualization into dedicated modules under `src/`.
4. **Traceability:** Comment non-obvious calculations and keep SQL/Python definitions aligned.

## Planned Workflow

1. Place raw files in `data/raw/` and inspect inventory, schemas, keys, and quality issues.
2. Review and confirm findings, join rules, and business definitions (especially from `questions.md`).
3. Build modular cleaning & validation pipeline (`src/`) and load into SQLite/PostgreSQL (`sql/`).
4. Compute unit economics, night vs. day comparisons, and A/B test results (SciPy/Statsmodels).
5. Answer the 12 business questions with reproducible SQL + Python evidence.
6. Build the interactive CFO dashboard (`dashboard/`) and final report (`reports/`).
"# Zippto-Nigt-Owl" 
