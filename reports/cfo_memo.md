# Zippto Night Owl: CFO Decision Memo

**Subject:** Late-Night Delivery Profitability & Free-Delivery Experiment  
**Period:** September 28 – November 22, 2026 (Weeks 9–16, IST)  
**Prepared by:** Data Analytics Team

---

## 1. Executive Decision

**Do not roll out permanent free delivery across all late-night orders.**

Zippto's midnight-to-4 AM service ("Night Owl") is currently loss-making across all four cities. While the free-delivery experiment increased night order frequency, it significantly reduced profitability per assigned user, and the volume lift faded away by Week 16. Zippto should pause blanket free delivery and instead run a controlled experiment testing targeted pricing and shorter late-night operating hours.

---

## 2. Key Findings

### Finding 1: Late-night operations are currently unprofitable across all cities
- Across the 8 weeks since launch, Zippto delivered **29,343 night orders** (`16.89%` of **173,726** delivered orders; **316,981** delivered orders across the full 16-week dataset).
- Under the primary `cost_sheet.json` formula (including all **896** store-nights = **₹2,060,800.00** fixed cost), night contribution margin was **−₹21.52 per order** (**−₹631,513.43** total) versus **+₹97.17 per order** during the day. *(Alternative refund-adjusted sensitivities are worse: **−₹24.36** margin-refund-adjusted and **−₹34.44** full-refund-adjusted.)*
- **Hyderabad (−₹52.14/order)** and **Gurugram (−₹50.65/order)** performed worst, compared with **Mumbai (−₹9.41/order)** and **Bengaluru (−₹1.77/order)**, driven by lower order density spreading the fixed **₹2,300/store-night** cost over fewer orders.

### Finding 2: Free delivery raised order frequency, but significantly hurt profit
- Using all **42,000** assigned users as denominator (**21,098** free delivery vs. **20,902** control), night orders per assigned user rose **+14.85%** (**0.7467** vs. **0.6501**, `p = 1.66 × 10⁻¹⁰`, statistically significant).
- However, night conversion rose only **+1.67%** (**21.53%** vs. **21.18%**, `p = 0.3773`, **not** significant), and night AOV was flat (**₹475.54** vs. **₹474.54**, `p = 0.7081`, **not** significant).
- Waiving the **₹25** night delivery fee reduced **variable contribution margin per assigned user by ₹12.48** (**₹27.82** vs. **₹40.30**, `p < 1e-16`) and **full allocated contribution margin per assigned user by ₹19.17** (**−₹24.58** vs. **−₹5.41**, `p < 1e-16`).

### Finding 3: The volume lift faded over time (novelty effect)
- Weekly lift in night orders per assigned user dropped sharply from **+36.57% in Week 9** (`p < 1e-16`) to **+7.47% in Week 15** (`p = 0.0620`, not significant) and **−0.03% in Week 16** (`p = 0.9940`, not significant).
- The linear trend slope is **−4.258 percentage points per week** (`R² = 0.814`, `p = 0.0022`), indicating the early boost was temporary while the ₹25/order fee waiver was permanent.

---

## 3. Business Risks

- **Lower basket size & higher variable costs:** Night AOV is **₹100.22 lower** than daytime (**₹475.08** vs. **₹575.30**), while night rider cost is **₹58.00/order** vs. **₹34.00/order** during daytime.
- **High fixed-cost burden in low-density cities:** Fixed store-night cost averages **₹101.80/order** in Hyderabad and **₹98.34/order** in Gurugram, nearly double Bengaluru (**₹51.16/order**).
- **Higher refund rate at night:** Refunded GMV is **2.72%** at night vs. **1.81%** during the day, and economic ownership of refunded goods is not documented in `cost_sheet.json` (so refund-adjusted sensitivities must stay visible).
- **Off-peak tail burn:** Under an equal-hour cost view (**₹575/store-hour**), `00:00–00:59 IST` is profitable (**+₹6.90/order**), whereas `03:00–03:59 IST` loses **−₹124.64/order**.
- **Permanent margin erosion:** Scaling a fading volume lift with a permanent ₹25/order subsidy deepens losses without expanding the customer base.

---

## 4. Actionable Recommendations

1. **Halt blanket free night delivery** and restore the ₹25 night fee as the baseline while new tests are designed.
2. **Test targeted, threshold-based offers** (e.g., free delivery only above a higher minimum basket value) to lift AOV and protect contribution margin.
3. **Evaluate trimming operating hours during the low-volume 02:00–04:00 IST tail**, where fixed store and rider costs outweigh order volume.
4. **Prioritize Hyderabad and Gurugram** for store consolidation, rider pooling, or reduced night-enabled store counts before expanding Night Owl further.
5. **Track unit economics weekly** (contribution margin per order, night repeat rate — currently **85.72%** — conversion, and refund-adjusted sensitivities) via the CFO dashboard (`streamlit run dashboard/app.py`).
6. **Run a controlled follow-up experiment** before making any permanent pricing or expansion decision.

---

## 5. Final Business Decision

**Do not roll out blanket free delivery for late-night orders.** Order volume alone does not guarantee profit. Zippto should focus on protecting contribution margin per order, optimizing late-night operating hours, and improving city-level store density before scaling Night Owl.
