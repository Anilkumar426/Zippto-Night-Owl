# Zippto Night Owl — Read-Only Dataset Inspection Report

**Inspection Date:** 2026-12-25  
**Mode:** Strictly read-only (no original files modified, no rows deleted, no data cleaning performed)  
**Source Directory:** `data/raw/`  
**Business Questions File:** `questions.md` (project root)

> **Important Note on Scope:** All counts below are **raw, uncleaned** inspection metrics verified directly against the files in `data/raw/`. No cleaning, filtering, imputation, or final answers to the 12 business questions have been applied yet. Any item that cannot be determined from the raw files alone is explicitly marked.

---

## 1. Dataset Inventory

All **7** dataset files are present inside `data/raw/` (plus `.gitkeep`), and `questions.md` is present in the project root.

| # | File Path | Format | Size | Rows | Columns | Primary Role |
| :- | :--- | :--- | ---: | ---: | ---: | :--- |
| 1 | `data/raw/orders.csv` | CSV | 35.2 MB | 340,249 | 15 | Fact table: orders, cancellations, inline negative refund rows (`-R`), and test orders |
| 2 | `data/raw/customers.csv` | CSV | 1.1 MB | 42,000 | 3 | Dimension table: customers, city, signup date |
| 3 | `data/raw/experiment_assignment.csv` | CSV | 1.2 MB | 42,000 | 3 | Experiment table: user-level A/B group assignment |
| 4 | `data/raw/riders.csv` | CSV | 4.0 KB | 240 | 2 | Dimension table: riders and assigned city |
| 5 | `data/raw/stores.csv` | CSV | 628 B | 28 | 3 | Dimension table: stores, city, and night-delivery capability |
| 6 | `data/raw/cost_rider_by_hour.csv` | CSV | 208 B | 24 | 2 | Lookup table: hourly rider cost per order (INR) |
| 7 | `data/raw/cost_sheet.json` | JSON | 324 B | 4 keys | — | Unit-economics parameters & net revenue formula notes |

**Additional root documentation found:**
- `questions.md` (1,811 bytes, 22 lines) — business definitions and all 12 hackathon questions.
- `DATASET_README.md` (3,445 bytes, 78 lines) — currently holds the earlier project initialization README text (no separate `README.md` is in the project root).

**What is NOT present as a separate file:**
- There is no separate `refunds.csv`. Refunds live inside `orders.csv` as negative-GMV rows with `status = 'REFUNDED'` and an `-R` suffix appended to `order_id`.

---

## 2. Row Counts & File-Level Duplicate Summary

| CSV File | Total Rows | Columns | Exact Duplicate Rows (`keep='first'`) | Candidate Primary Key |
| :--- | ---: | ---: | ---: | :--- |
| `orders.csv` | 340,249 | 15 | **1,133** | None yet (due to duplicate `order_id`s) |
| `customers.csv` | 42,000 | 3 | 0 | `customer_id` (42,000 unique, 0 nulls) |
| `experiment_assignment.csv` | 42,000 | 3 | 0 | `customer_id` (42,000 unique, 0 nulls) |
| `riders.csv` | 240 | 2 | 0 | `rider_id` (240 unique, 0 nulls) |
| `stores.csv` | 28 | 3 | 0 | `store_id` (28 unique, 0 nulls) |
| `cost_rider_by_hour.csv` | 24 | 2 | 0 | `hour` (24 unique, 0 nulls) |

---

## 3. Column Descriptions, Data Types & Missing Values

### 3.1 `orders.csv` (340,249 rows × 15 columns)

| Column | Pandas Dtype | Null Count | Null % | Unique Values | Observed Values / Range & Meaning |
| :--- | :--- | ---: | ---: | ---: | :--- |
| `order_id` | `object` | 0 | 0.0% | 336,547 | Order identifier; duplicate rows exist; refund rows end in `-R` |
| `customer_id` | `object` | 0 | 0.0% | 40,403 | Customer identifier (`C000000`–`...`), plus `C_TEST_QA` on test rows |
| `store_id` | `object` | 0 | 0.0% | 28 | Store identifier (`SBEN00`, `SMUM04`, `SGUR06`, etc.) |
| `rider_id` | `object` | 0 | 0.0% | 240 | Rider identifier (`RBEN000`, `RMUM037`, `RGUR039`, etc.) |
| `city` | `object` | 0 | 0.0% | 13 | Unstandardized city names (casing, aliases, trailing spaces) |
| `created_at` | `object` | 0 | 0.0% | 333,070 | Mixed timestamp formats: UTC (`...Z`) and naive IST |
| `source_system` | `object` | 0 | 0.0% | 2 | `'app'` (238,025 rows), `'legacy_pos'` (102,224 rows) |
| `status` | `object` | 0 | 0.0% | 3 | `'DELIVERED'` (321,328), `'REFUNDED'` (10,128), `'CANCELLED'` (8,793) |
| `gmv` | `float64` | 0 | 0.0% | 105,242 | Gross Merchandise Value: min `-3166.67`, max `4088.40` (10,128 negative rows, all `REFUNDED`; 0 zeros) |
| `discount` | `float64` | 0 | 0.0% | 5,120 | Discount amount: min `0.0`, max `75.0` (280,899 zeros; 0 negatives) |
| `delivery_fee` | `float64` | 0 | 0.0% | 3 | Values: `0.0` (26,806), `15.0` (299,102), `25.0` (14,341) |
| `promo_code` | `object` | **280,899** | **82.6%** | 2 | `'SAVE15'` (53,726), `'NIGHT15'` (5,624), `NaN` (280,899) |
| `promised_minutes` | `int64` | 0 | 0.0% | 2 | Values: `10` (307,854), `15` (32,395) |
| `delivered_minutes` | `float64` | **18,921** | **5.6%** | 24 | Min `4.0`, max `27.0`; populated for all `DELIVERED`, null for all `CANCELLED` & `REFUNDED` |
| `is_test` | `bool` | 0 | 0.0% | 2 | `False` (339,332), `True` (917) |

**Currency verification note:** `cost_sheet.json` explicitly labels `night_store_cost_per_store_per_night_inr`, confirming INR for store cost. Monetary units in `orders.csv` (`gmv`, `discount`, `delivery_fee`) and `cost_rider_by_hour.csv` (`rider_cost_per_order`) have no explicit currency label in column headers; INR is inferred only by project context (India cities & `cost_sheet.json`).

**Missing-value breakdown in `orders.csv`:**
- `promo_code` (280,899 nulls = 82.6%): Every single null matches `discount == 0.0` (0 rows have `discount > 0` with null `promo_code`; 0 rows have `discount == 0` with non-null `promo_code`). Nulls represent "no promo code applied", not missing data.
  - `'SAVE15'`: 53,726 rows, discount range `13.94` to `75.00`
  - `'NIGHT15'`: 5,624 rows, discount range `10.95` to `75.00`
- `delivered_minutes` (18,921 nulls = 5.6%):
  - `DELIVERED`: 321,328 rows, **0 nulls**
  - `CANCELLED`: 8,793 rows, **8,793 nulls** (100% null)
  - `REFUNDED`: 10,128 rows, **10,128 nulls** (100% null)
  - These nulls are structurally expected (cancelled orders were never delivered; refund rows are financial adjustments, not deliveries).

### 3.2 `customers.csv` (42,000 rows × 3 columns)

| Column | Pandas Dtype | Nulls | Unique | Observed Values / Range |
| :--- | :--- | ---: | ---: | :--- |
| `customer_id` | `object` | 0 | 42,000 | Unique primary key |
| `city` | `object` | 0 | 4 | `Bengaluru` (14,374), `Mumbai` (12,641), `Gurugram` (7,527), `Hyderabad` (7,458) |
| `signup_date` | `object` | 0 | 400 | `YYYY-MM-DD` (42,000/42,000 match regex); range `2025-06-30` to `2026-08-03` |

### 3.3 `experiment_assignment.csv` (42,000 rows × 3 columns)

| Column | Pandas Dtype | Nulls | Unique | Observed Values / Range |
| :--- | :--- | ---: | ---: | :--- |
| `customer_id` | `object` | 0 | 42,000 | Unique primary key; exact 1:1 match with `customers.csv` |
| `experiment_group` | `object` | 0 | 2 | `free_delivery` (21,098; 50.23%), `control` (20,902; 49.77%) |
| `assigned_at` | `object` | 0 | 1 | `YYYY-MM-DD` (42,000/42,000 match regex); single value `'2026-09-28'` |

**City-wise assignment distribution (raw counts):**

| City | `control` | `free_delivery` | Total |
| :--- | ---: | ---: | ---: |
| Bengaluru | 7,119 | 7,255 | 14,374 |
| Gurugram | 3,798 | 3,729 | 7,527 |
| Hyderabad | 3,731 | 3,727 | 7,458 |
| Mumbai | 6,254 | 6,387 | 12,641 |
| **Total** | **20,902** | **21,098** | **42,000** |

### 3.4 `riders.csv` (240 rows × 2 columns)

| Column | Pandas Dtype | Nulls | Unique | Observed Values |
| :--- | :--- | ---: | ---: | :--- |
| `rider_id` | `object` | 0 | 240 | Unique primary key |
| `city` | `object` | 0 | 4 | 60 riders each in `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` |

### 3.5 `stores.csv` (28 rows × 3 columns)

| Column | Pandas Dtype | Nulls | Unique | Observed Values |
| :--- | :--- | ---: | ---: | :--- |
| `store_id` | `object` | 0 | 28 | Unique primary key |
| `city` | `object` | 0 | 4 | 7 stores per city |
| `night_enabled` | `bool` | 0 | 2 | Per city: **4** `True`, **3** `False` (16 night-enabled, 12 day-only total) |

### 3.6 `cost_rider_by_hour.csv` (24 rows × 2 columns)

| Column | Pandas Dtype | Nulls | Unique | Observed Values |
| :--- | :--- | ---: | ---: | :--- |
| `hour` | `int64` | 0 | 24 | Integers `0` through `23` |
| `rider_cost_per_order` | `float64` | 0 | 3 | `58.0`, `42.0`, `34.0` |

---

## 4. Duplicate Order IDs & Duplicate Rows (`orders.csv`)

Two distinct duplication mechanisms exist in `orders.csv`:

1. **Exact row duplicates** (all 15 columns identical):
   - **`1,133` extra rows** (`keep='first'`)
   - Breakdown by `status`: `DELIVERED`: 1,053 | `REFUNDED`: 42 | `CANCELLED`: 38
   - Breakdown by `source_system`: `app`: 953 | `legacy_pos`: 180
   - Breakdown by `is_test`: `False`: 1,127 | `True`: 6
2. **Non-exact duplicate `order_id`s** (survive `drop_duplicates()`!):
   - After removing the 1,133 exact duplicates, **`2,569` `order_id`s still appear twice** (`2,569` extra rows; max occurrences per `order_id` is `2`).
   - Across those `2,569` pairs (`5,138` rows total):
     - By `source_system`: `app`: 3,331 | `legacy_pos`: 1,807
     - By `status`: `DELIVERED`: 4,848 | `REFUNDED`: 162 | `CANCELLED`: 128
     - By `is_test`: `False`: 5,116 | `True`: 22
   - **Critical verification:** After converting `created_at` to IST and normalizing `city` spelling, **all `2,569` non-exact duplicate pairs have ZERO differences** across `customer_id`, `store_id`, `rider_id`, `city_norm`, `ts_ist`, `status`, `gmv`, `discount`, `delivery_fee`, `promo_code`, `promised_minutes`, `delivered_minutes`, and `is_test`.
   - `1,794` of those pairs differ in raw `city` spelling, and cross-system pairs also differ in `source_system` and UTC-vs-IST timestamp format.
3. **Combined duplicate `order_id` total (raw file):**
   - `340,249` raw rows − `336,547` unique `order_id`s = **`3,702` total duplicate `order_id` rows** (`1,133` exact + `2,569` non-exact).
   - Every duplicated `order_id` occurs exactly **2** times (`332,845` IDs appear once; `3,702` IDs appear twice).

> **Cleaning caution:** Running `df.drop_duplicates()` alone would leave `2,569` duplicate rows in the dataset. Deduplication must normalize timestamps and city spellings first (or deduplicate by `order_id` directly after verifying identical normalized records). Note also whether `REFUNDED` duplicate rows (`42` exact + `81` non-exact = `123` extra refund rows) and `is_test` duplicate rows (`6` exact + `11` non-exact = `17` extra test rows) are counted separately or together when answering Q10 — confirm your preferred definition before cleaning.

---

## 5. Timestamp Format & UTC vs. IST Findings

Two exact timestamp formats exist in `orders.csv.created_at` with **0 malformed / unparseable strings**:

| Format Pattern | Timezone | Matching `source_system` | Raw Row Count | % of Raw Rows | Converted IST Range |
| :--- | :--- | :--- | ---: | ---: | :--- |
| `YYYY-MM-DDTHH:MM:SSZ` | **UTC** (`Z` suffix) | `legacy_pos` (100% exact 1:1 match) | **102,224** | 30.04% | `2026-08-03 06:00:34+05:30` to `2026-11-23 05:03:47+05:30` |
| `YYYY-MM-DD HH:MM:SS` | **Naive IST** (no suffix, implied UTC+05:30) | `app` (100% exact 1:1 match) | **238,025** | 69.96% | `2026-08-03 06:00:31+05:30` to `2026-11-23 04:33:26+05:30` |
| Other formats | — | — | **0** | 0.00% | — |

**Breakdown of raw UTC (`...Z`) rows:**
- By `status`: `DELIVERED`: 96,584 | `REFUNDED`: 2,996 | `CANCELLED`: 2,644
- By `is_test`: `False`: 101,970 | `True`: 254
- Exact duplicates among UTC rows: 180

**Critical evidence confirming naive `app` timestamps are IST:**
- On cross-system duplicate `order_id`s (e.g., `O0043043`), `app` records `'2026-08-21 16:59:37'` and `legacy_pos` records `'2026-08-21T11:29:37Z'` — an exact `+05:30` offset across every pair checked (`0` timestamp mismatches after converting UTC → `Asia/Kolkata`).

**Critical boundary-date discovery (prevents an off-by-one bug!):**
- All `DELIVERED` and `CANCELLED` rows fall strictly between **`2026-08-03` and `2026-11-22` IST** (112 days = **exact 16 weeks**, Mon–Sun).
- Launch date `2026-09-28 00:00 IST` to `2026-11-22` = **56 days = exact 8 weeks**.
- The **36** raw rows dated **`2026-11-23` IST** are **100% `REFUNDED` rows** generated exactly 6 hours after late-evening orders placed on `2026-11-22`.
- Similarly, hours **`04:00–05:59 IST`** contain **0 `DELIVERED` and 0 `CANCELLED` orders**; all **913** rows in hours `4–5` are `REFUNDED` rows (6 hours after `22:00–23:59 IST` orders).
- **Impact on store-night cost allocation:**
  - Using the true 56-night window (`2026-09-28` to `2026-11-22`): `16` night-enabled stores × `56` nights = **`896` store-nights**, and all `896` had ≥1 delivered night order (`0` zero-order store-nights).
  - Naively deriving the max date from all rows (including `2026-11-23` refund rows) would falsely add a 57th night and create `16` phantom zero-order store-nights.

**Other date columns:**
- `customers.signup_date`: 42,000/42,000 match `YYYY-MM-DD` (no timezone information; date-only).
- `experiment_assignment.assigned_at`: 42,000/42,000 match `YYYY-MM-DD` (`'2026-09-28'`, date-only; no time-of-day stored, though `questions.md` sets launch at `2026-09-28 00:00 IST`).

**Cannot be determined from raw files alone:** Whether any `delivered_minutes` or business-day boundary shifts affect refund accounting date vs. parent order date (refunds occur +6.0 hours after parent order — confirm whether refund attribution for "since launch" and "night vs day" should use the **parent order timestamp** rather than the refund row's own timestamp!).

---

## 6. City Spelling Inconsistencies (`orders.csv`)

`orders.csv` contains **13 distinct strings** mapping cleanly (0 unmapped rows) to the **4 canonical cities** used in `customers.csv`, `riders.csv`, and `stores.csv`:

| Canonical City | Raw Value in `orders.csv` | Raw Row Count | Issue Type |
| :--- | :--- | ---: | :--- |
| `Bengaluru` | `'Bengaluru'` | 80,300 | Canonical |
| `Bengaluru` | `'bengaluru '` | 11,624 | Lowercase + trailing space |
| `Bengaluru` | `'Bangalore'` | 11,578 | Former name alias |
| `Bengaluru` | `'BLR'` | 11,501 | Abbreviation |
| `Mumbai` | `'Mumbai'` | 72,839 | Canonical |
| `Mumbai` | `'Bombay'` | 15,687 | Former name alias |
| `Mumbai` | `'mumbai'` | 15,577 | Lowercase |
| `Gurugram` | `'Gurugram'` | 42,640 | Canonical |
| `Gurugram` | `'Gurgaon'` | 9,228 | Former name alias |
| `Gurugram` | `'gurugram'` | 9,088 | Lowercase |
| `Hyderabad` | `'Hyderabad'` | 42,111 | Canonical |
| `Hyderabad` | `'hyderabad '` | 9,041 | Lowercase + trailing space |
| `Hyderabad` | `'Hyd'` | 9,035 | Abbreviation |

**Cross-table verification after normalizing `orders.city`:**
- `orders.city_norm` vs. `stores.city`: **0 mismatches**
- `orders.city_norm` vs. `riders.city`: **0 mismatches**
- Non-test `orders.city_norm` vs. `customers.city`: **0 mismatches**

`customers.csv`, `riders.csv`, and `stores.csv` all contain only the 4 clean canonical spellings (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`).

---

## 7. Test Order Findings

- **Rows flagged `is_test == True`:** **`917` rows** (`900` unique `order_id`s; `6` exact duplicates + `11` non-exact duplicate `order_id`s = `17` extra duplicate rows).
- **`customer_id`:** **100%** (917/917) have `customer_id == 'C_TEST_QA'`.
- **Non-test check:** `0` rows with `is_test == False` contain `'TEST'` in `customer_id`.
- **Orphan alignment:** All `917` orphan `customer_id` rows (not found in `customers.csv`) are exactly these `917` `is_test == True` rows.
- **`status`:** `DELIVERED`: 886 | `CANCELLED`: 31 | `REFUNDED`: 0
- **`source_system`:** `app`: 663 | `legacy_pos`: 254
- **`gmv`:** Min `1.0`, max `1.0`, sum `917.0` (every test row is a placeholder `1.0` GMV).
- **`city`:** Contains the same 13 unstandardized city spellings as production orders.

---

## 8. Refund Records & Relationship with `order_id`

- **Raw refund rows (`status == 'REFUNDED'`):** **`10,128` rows** (`10,005` unique `order_id`s; `42` exact duplicate rows + `81` non-exact duplicate rows = `123` duplicate refund rows).
- **`order_id` format:** **100%** (10,128/10,128) end with `'-R'` (e.g., `O0306630-R` links to parent `O0306630`).
- **Parent linkage:** Stripping `'-R'` matches an existing parent order in `orders.csv` for **100%** (`10,005/10,005` unique refunds; `10,128/10,128` raw rows).
  - Parent `status`: **100%** (`10,005/10,005`) are `'DELIVERED'`.
  - Parent attribute match (`customer_id`, `store_id`, `rider_id`): **100%** (`10,005/10,005`) match their parent order.
  - Multiple refunds per parent order: **0** (at most 1 unique refund per base `order_id`).
- **Financial fields on refund rows:**
  - `gmv`: All negative (`-3166.67` max magnitude; min ratio `-refund_gmv / parent_gmv` = `0.20`, median = `0.60`, max = `1.00`).
    - Exact full refunds (`|refund_gmv + parent_gmv| <= 0.01`): `66` of `10,005`
    - Partial refunds (`-refund_gmv < parent_gmv - 0.01`): `9,939` of `10,005`
    - Refunds exceeding parent GMV: `0`
  - `discount`: `0.0` on all refund rows.
  - `delivery_fee`: `0.0` on all refund rows.
  - `promo_code`: `NaN` on all refund rows.
  - `delivered_minutes`: `NaN` on all refund rows.
- **Timestamp relationship:** Every unique refund timestamp is **exactly `+6.0` hours** after its parent order's IST timestamp (`min = 6.0 h`, `max = 6.0 h`).
  - **Crucial modeling observation:** Because refunds occur 6 hours after placement, a night order at `02:00 IST` has its refund stamped at `08:00 IST` (which looks like "day"!), and a late-evening order at `22:00 IST` has its refund stamped at `04:00 IST` (or on `2026-11-23`). Refund attribution to **night vs. day** and **since launch** must be confirmed (joining back to parent order timestamp avoids misclassifying night refunds as day refunds!).

**Cannot be determined from raw files alone:** Whether the `22%` gross margin in `cost_sheet.json` should be adjusted for refunded GMV (i.e., whether Zippto loses only the 22% margin on refunded goods or 100% of refunded GMV). This must be clarified carefully during modeling using `questions.md` and `cost_sheet.json`.

---

## 9. Customer, Rider & Store Relationships

```text
customers (42,000, PK: customer_id)
   ├── 1:1 ── experiment_assignment (42,000, PK: customer_id)  [0 mismatches]
   └── 1:N ── orders (340,249 raw; 917 orphans, ALL is_test=True / C_TEST_QA)

stores (28, PK: store_id; 16 night_enabled=True, 12 night_enabled=False)
   └── 1:N ── orders  [0 orphans; all 28 stores active]

riders (240, PK: rider_id; 60 per city)
   └── 1:N ── orders  [0 orphans; all 240 riders active]

orders (base order_id)
   └── 1:0..1 ── orders (refund rows: order_id = '<base_order_id>-R')  [10,005/10,005 matched]

cost_rider_by_hour (24, PK: hour 0–23)
   └── 1:N ── orders (joined on IST hour of created_at)
```

**Coverage highlights:**
- **Customers:** `40,402` of `42,000` real customers appear in `orders.csv` (`1,598` customers have 0 orders in the raw data — important denominator distinction for experiment Q12: *"per assigned user"* uses all assigned users in `experiment_assignment.csv`, not just ordering users!).
- **Riders:** All `240` of `240` riders appear in `orders.csv`.
- **Stores:** All `28` of `28` stores appear in `orders.csv`.
  - Night orders (`00:00–03:59 IST`, delivered, non-test) at `night_enabled == False` stores: **`0`**
  - Night orders (`00:00–03:59 IST`, delivered, non-test) at `night_enabled == True` stores: **`29,565`** (raw dedup-pending count)
  - Night orders (`00:00–03:59 IST`, delivered, non-test) **before** launch (`2026-09-28 00:00 IST`): **`0`**
- **Promised delivery time rule observed:** Across deduplicated delivered non-test orders, `promised_minutes == 15` corresponds 100% to night hours (`00:00–03:59 IST`), and `promised_minutes == 10` corresponds 100% to day hours (`06:00–23:59 IST`).

---

## 10. Cost Structure (`cost_sheet.json`)

Verbatim content of `data/raw/cost_sheet.json`:

| Parameter | Value | Explanation |
| :--- | ---: | :--- |
| `gross_margin_on_goods` | `0.22` (22%) | Platform gross margin earned on net goods value `(GMV - discount)` |
| `packaging_cost_per_order` | `7.0` | Variable packaging cost per order (INR inferred from file context) |
| `night_store_cost_per_store_per_night_inr` | `2300.0` INR | Fixed operating cost per night-enabled store per night (00:00–04:00 IST), applicable since launch (`2026-09-28`), spread across that store-night's orders |
| `notes` | text | *"Net revenue = 22% of (GMV - discount) + delivery fee. Night store cost applies to night-enabled stores for every night (00:00-04:00 IST) since launch, spread over that store-night's orders."* |

**Implied formula from `cost_sheet.json`:**
- `net_revenue = 0.22 * (gmv - discount) + delivery_fee`
- `variable_cost_per_order = rider_cost_per_order (by IST hour) + 7.0`
- `fixed_night_store_cost = 2300.0 INR per night_enabled store per night since launch` (16 stores × 56 nights = `896` store-nights = `2,060,800 INR` total over 8 weeks, spread across orders on that store-night)

**Cannot be determined from `cost_sheet.json` alone:**
- Exact treatment of refunds inside Q6 contribution margin (`questions.md` Q6 says *"net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders"* — does not explicitly state whether refunded GMV is deducted from GMV before taking 22%, deducted at 100%, or tracked separately in Q9). This should be confirmed before implementing `src/metrics.py`.
- Whether day stores carry any fixed store cost (not present in `cost_sheet.json`; appears treated as `0` for incremental night-vs-day comparison).
- Whether `rider_cost_per_order` and `packaging_cost_per_order` are incurred on `CANCELLED` orders (Q1/definitions restrict analysis to delivered orders).

---

## 11. Hourly Rider Cost Structure (`cost_rider_by_hour.csv`)

24 hourly rows (`hour` 0 to 23) grouped into **3 cost tiers**:

| IST Hour Window | Hours | `rider_cost_per_order` | Observed Raw Order Activity (Delivered, Non-Test) |
| :--- | :--- | ---: | :--- |
| **Late Night (Night Owl)** | `00:00–03:59` (`0, 1, 2, 3`) | **58.0** | Active (night delivery launched week 9) |
| **Early Morning Transition** | `04:00–05:59` (`4, 5`) | **42.0** | No `DELIVERED`/`CANCELLED` orders (only `REFUNDED` rows) |
| **Daytime** | `06:00–21:59` (`6`–`21`) | **34.0** | Active throughout |
| **Late Evening** | `22:00–23:59` (`22, 23`) | **42.0** | Active |

Key takeaway: Night riders (`00:00–03:59 IST`) cost **+24.0 (+70.6%) more per order** than daytime riders (`34.0`), and **+16.0 (+38.1%) more** than late-evening riders (`42.0`).

---

## 12. Confirmation of `questions.md` (All 12 Business Questions)

Global definitions stated in `questions.md`:
- **Night** = orders placed between `00:00` and `04:00 IST`. Everything else is **day**.
- **Since launch** = orders placed on or after **`2026-09-28 00:00 IST`** (week 9).
- Answer on **cleaned** data: delivered orders only, duplicates, test orders and city spellings fixed, timestamps in IST. Refunds are separate negative rows linked by `order_id`.
- Costs come from `cost_sheet.json` and `cost_rider_by_hour.csv`.

All 12 business questions confirmed verbatim:

1. How many **delivered orders** are there after cleaning (all 16 weeks)?
2. What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities.
3. What **share of orders** since launch are night orders (%)?
4. What is the **average order value** (GMV) of night orders and of day orders since launch?
5. What is the **on-time %** (delivered within the promised minutes) for night and for day orders since launch?
6. What is the **contribution margin per order** for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?
7. Which **city** has the most negative contribution margin per night order?
8. What is the **night repeat rate**: of customers with at least one night order since launch, what % placed 2 or more?
9. What is the **refund rate** (refunded GMV as % of GMV) for night and for day orders since launch?
10. How many **duplicate order rows** did you remove?
11. How many **raw rows** have timestamps stamped in UTC?
12. Experiment: how many **night orders per assigned user** did the free-delivery group and the control group place since launch, and what is the % lift?

---

## 13. Consolidated Potential Data-Quality & Modeling Risks

| # | Issue | Severity | Evidence | Handling Needed in Cleaning / Modeling |
| :- | :--- | :--- | :--- | :--- |
| 1 | Non-exact duplicate `order_id`s | **Critical** | `2,569` extra rows survive `drop_duplicates()` | Deduplicate after IST & city normalization (do not rely on `drop_duplicates()` alone) |
| 2 | Exact duplicate rows | **High** | `1,133` identical duplicate rows | Remove exact duplicates; reconcile with Q10 definition |
| 3 | Mixed UTC vs. IST timestamps | **Critical** | `102,224` `legacy_pos` rows in UTC (`Z`), `238,025` `app` rows in naive IST | Convert UTC → `Asia/Kolkata` and localize naive IST before hour/date logic |
| 4 | Unstandardized city spellings | **High** | 13 raw variants for 4 canonical cities | Map via explicit dictionary and assert 0 unmapped rows |
| 5 | Refund row linkage & `+6h` timestamp lag | **Critical** | `-R` suffix on `order_id`, negative `gmv`, timestamp `+6.0 h` after parent | Join refunds to parent order via stripped `base_order_id`; use **parent order** timestamp for night/day and launch-window attribution |
| 6 | Phantom `2026-11-23` boundary date | **High** | 36 rows on `2026-11-23` are 100% `REFUNDED` | Derive the 56-night store calendar from delivered order dates (`2026-09-28`–`2026-11-22`), not `max(created_at)` over refunds |
| 7 | Test/QA orders (`is_test == True`) | **High** | 917 rows (`C_TEST_QA`, `gmv = 1.0`) | Exclude before any metric, join, or experiment calculation |
| 8 | Zero-order customers in experiment denominator | **Medium** | `1,598` of `42,000` assigned users placed 0 orders | Use full `experiment_assignment.csv` (`42,000` users) as denominator for Q12 |
| 9 | Refund impact on contribution margin (Q6) | **Medium** | Not explicitly specified in `questions.md` or `cost_sheet.json` | Document & confirm exact treatment (with vs. without refund adjustment) before coding `src/metrics.py` |
| 10 | Missing `README.md` filename | **Low** | Root has `DATASET_README.md` instead of `README.md` | Optional cleanup after inspection approval |

---

*Awaiting your review and approval before starting data cleaning.*
