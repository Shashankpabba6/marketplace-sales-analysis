# Marketplace Sales & Operations Analysis

A SQL-first analysis of **Bazaar**, a simulated multi-seller Indian e-commerce marketplace: 82k orders,
600 sellers, 18 months. It covers growth, the delivery experience and what it does to reviews, seller concentration
and performance, basket analysis, repeat purchasing, and payments. The output is a written readout, charts, and an
**Excel KPI workbook** for business teams.

**Full readout: [reports/insights.md](reports/insights.md)** (regenerated from the data on every run).

## Key findings

1. **Late delivery is what drives bad reviews.** On-time orders average **4.34★**, late ones **2.69★**, and 40% of late
   orders get 1-2★ (vs 0.6%). Comparing like with like (same category and state), late costs **−1.64★
   (95% CI −1.67 to −1.62)**. For scale, the gap between the best and worst category is just 0.18★.
2. **It's a cliff, not a slope.** A few hours late costs almost as much as three days late. The promise date
   matters more than the speed.
3. **Lateness is a seller problem, not a geography problem.** Seller handling time correlates **0.90** with seller
   late rate. By state, late rates vary much less, because promise dates already pad for distance.
4. **The top 10% of sellers do 75% of GMV**, and 4 of them are late on more than 35% of orders.
5. **Festive-sale customers come back less:** 23% reorder within 90 days vs 30% for full-price acquisitions.
6. **COD orders cancel 3.6× as often** as prepaid ones (9.0% vs 2.5%).
7. **Cross-sell:** baby care + toys has lift 3.6, and mobiles + accessories 2.2. 58% of phone orders don't include
   an accessory yet.

<p float="left">
  <img src="reports/figures/lateness_reviews.png" width="49%" />
  <img src="reports/figures/category_affinity.png" width="49%" />
</p>

![sellers](reports/figures/sellers.png)

## SQL

Everything starts from **one shared view**, `order_facts` (`sql/00_order_facts.sql`): one row per order, with GMV,
delivery timing, lateness, review, first-order flag and festive flag. Every analysis then uses the same
definitions of "GMV" and "late".

| file | technique |
|---|---|
| `01_monthly_kpis.sql` | conditional aggregation (`filter`), new vs repeat buyers |
| `02_delivery_vs_reviews.sql` | bucketing with `case`, distribution of scores per bucket |
| `03_late_by_state.sql` | `median`, `quantile_cont` (p90 delivery days) |
| `04_seller_scorecard.sql` | `distinct` to avoid fan-out, window functions for GMV share, cumulative share (Pareto) and rank, plus a risk flag |
| `05_category_affinity.sql` | market-basket analysis in pure SQL: self-join for pairs, support / confidence / lift |
| `06_repeat_purchase.sql` | cohorting on the first order, 90-day repeat rate with a complete-follow-up filter |
| `07_payments.sql` | window share-of-total, cancellation and EMI by method |

**A bug worth mentioning:** the first version of `06` reported a 70% repeat rate. Customers with no second
order produced `NULL` for "reordered within 90 days", and `avg()` silently skips NULLs, so one-time buyers
disappeared from the denominator. With `coalesce(..., false)` the rate is 30%. A regression test now pins it down.

## Statistics

`analysis/report.py` checks that the late-delivery effect isn't confounded. Late orders might be concentrated in
categories or states that review worse anyway, so it computes the late-vs-on-time gap **within each
category × state stratum**, weights by late orders, and bootstraps a 95% CI (1,000 resamples). The stratified and
naive gaps match, so the effect is genuinely about lateness.

## Outputs

- `reports/insights.md`: TL;DR, tables, charts, recommendations
- `reports/bazaar_kpis.xlsx`: one sheet per analysis (frozen headers, sized columns) for teams that live in Excel
- `reports/figures/*.png`
- `data/*.csv` + `data/bazaar.duckdb`: the raw tables, for Power BI / Tableau / ad-hoc SQL

## Running it

```bash
make report   # docker: simulate -> SQL -> stats -> reports/
make test
```

Locally: `pip install -r requirements.txt && python -m analysis.report`.

## Tests (`tests/test_sql.py`)

`order_facts` has exactly one row per order (no join fan-out), monthly GMV reconciles to order items, lateness
buckets cover every reviewed order, seller GMV shares sum to 1, lift is symmetric, and the repeat-rate regression
test above.
