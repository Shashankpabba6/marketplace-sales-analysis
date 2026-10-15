"""Runs every SQL analysis, adds the statistics, writes figures, insights.md and an Excel workbook.

    python -m analysis.report
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SQL, FIG, DB = ROOT / "sql", ROOT / "reports" / "figures", ROOT / "data" / "bazaar.duckdb"
BLUE, ORANGE, GREY, RED = "#3b6ea5", "#e07b39", "#9aa0a6", "#c0392b"
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "font.size": 9.5})


def connect() -> duckdb.DuckDBPyConnection:
    if not DB.exists():
        from .simulate import write
        write(DB)
    con = duckdb.connect(str(DB))
    con.execute((SQL / "00_order_facts.sql").read_text())
    return con


def q(con, name) -> pd.DataFrame:
    return con.execute((SQL / name).read_text()).df()


def late_effect(con, n_boot: int = 1000, seed: int = 0) -> dict:
    """Late vs on-time review gap *within* category x state strata, weighted by late-order count.
    Controls for "late deliveries are concentrated in categories/regions that review worse anyway"."""
    df = con.execute("""
        select f.order_id, f.state, f.is_late, f.review_score,
               (select p.category from order_items i join products p using (product_id)
                where i.order_id = f.order_id order by i.line_no limit 1) as category
        from order_facts f
        where f.status = 'delivered' and f.review_score is not null
    """).df()
    naive = df[df.is_late].review_score.mean() - df[~df.is_late].review_score.mean()

    def stratified(d):
        g = d.groupby(["category", "state", "is_late"]).review_score.agg(["mean", "size"]).unstack("is_late")
        g = g.dropna()
        diff = g[("mean", True)] - g[("mean", False)]
        w = g[("size", True)]
        return float((diff * w).sum() / w.sum())

    point = stratified(df)
    # for scale: how far apart are categories, looking only at on-time orders?
    by_cat = df[~df.is_late].groupby("category").review_score.mean()
    cat_spread = float(by_cat.max() - by_cat.min())
    worst_cat = str(by_cat.idxmin())
    rng = np.random.default_rng(seed)
    boots = [stratified(df.iloc[rng.integers(0, len(df), len(df))]) for _ in range(n_boot)]
    return {"naive_gap": float(naive), "stratified_gap": point, "category_spread": cat_spread, "worst_category": worst_cat, "ci_low": float(np.quantile(boots, 0.025)),
            "ci_high": float(np.quantile(boots, 0.975)), "orders": len(df)}


def figures(kpi, lateness, sellers, affinity, pay, by_state):
    FIG.mkdir(parents=True, exist_ok=True)
    m = pd.to_datetime(kpi.month)

    fig, ax = plt.subplots(figsize=(9, 3.4))
    ax.bar(m, kpi.gmv / 1e6, width=20, color=BLUE, label="GMV (₹ mn)")
    ax2 = ax.twinx()
    ax2.plot(m, kpi.aov, color=ORANGE, marker="o", ms=3, label="AOV (₹)")
    ax2.grid(False)
    ax.set_title("Monthly GMV and average order value (October = festive sale)")
    ax.set_ylabel("₹ mn"); ax2.set_ylabel("₹")
    h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper left")
    fig.tight_layout(); fig.savefig(FIG / "gmv_aov.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.bar(lateness.lateness.str[3:], lateness.avg_score, color=[BLUE] + [RED] * (len(lateness) - 1))
    for i, r in lateness.reset_index(drop=True).iterrows():
        ax.text(i, r.avg_score + 0.05, f"{r.avg_score:.2f}\n{r.share_1_2_star:.0%} 1-2★", ha="center", fontsize=8)
    ax.set(ylim=(0, 5.2), ylabel="avg review (1-5)", title="Review score collapses the moment an order is late")
    fig.tight_layout(); fig.savefig(FIG / "lateness_reviews.png"); plt.close(fig)

    s = sellers.sort_values("gmv", ascending=False).reset_index(drop=True)
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
    ax[0].plot(np.arange(1, len(s) + 1) / len(s) * 100, s.cumulative_gmv_share * 100, color=BLUE)
    ax[0].axvline(10, color=GREY, ls=":")
    ax[0].set(xlabel="% of sellers (largest first)", ylabel="% of GMV", title="GMV concentration")
    big = s[s.gmv_rank <= 60]
    ax[1].scatter(s.avg_handling_days, s.late_rate * 100, s=8, color=GREY, alpha=0.5, label="all sellers")
    ax[1].scatter(big.avg_handling_days, big.late_rate * 100, s=np.sqrt(big.gmv) / 20, color=BLUE, alpha=0.7,
                  label="top 10% by GMV (size = GMV)")
    ax[1].set(xlabel="seller avg handling days (order → shipped)", ylabel="% orders late",
              title="Lateness is driven by seller handling time")
    ax[1].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(FIG / "sellers.png"); plt.close(fig)

    a = affinity[affinity.antecedent < affinity.consequent].head(8)
    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.barh(a.antecedent + " + " + a.consequent, a.lift, color=BLUE)
    ax.axvline(1, color="k", lw=0.8)
    ax.invert_yaxis()
    ax.set(xlabel="lift (1 = no affinity)", title="Categories bought together")
    fig.tight_layout(); fig.savefig(FIG / "category_affinity.png"); plt.close(fig)


def pct(x, d=1):
    return f"{x * 100:.{d}f}%"


def inr(x):
    return f"₹{x / 1e7:.2f} cr" if x >= 1e7 else f"₹{x / 1e5:.1f} L"


def write_insights(kpi, lateness, eff, sellers, affinity, repeat, pay, by_state):
    tot_gmv = kpi.gmv.sum()
    months = pd.to_datetime(kpi.month)
    h1 = kpi[(months >= "2025-01-01") & (months < "2025-07-01")]
    h2 = kpi[months >= "2026-01-01"]
    yoy = h2.gmv.sum() / h1.gmv.sum() - 1
    octo = kpi[pd.to_datetime(kpi.month).dt.month == 10].iloc[0]
    on_time = lateness.iloc[0]
    late = lateness.iloc[1:]
    late_avg = (late.avg_score * late.reviewed_orders).sum() / late.reviewed_orders.sum()
    late_bad = (late.share_1_2_star * late.reviewed_orders).sum() / late.reviewed_orders.sum()
    top10 = sellers[sellers.gmv_rank <= max(1, round(len(sellers) * 0.1))]
    risky = sellers[sellers.at_risk_top_seller]
    r_f = repeat.set_index("cohort")
    cod = pay.set_index("payment_method").loc["cod"]
    prepaid_cancel = pay[pay.payment_method != "cod"].eval("orders * cancel_rate").sum() / pay[pay.payment_method != "cod"].orders.sum()
    best_pair = affinity[affinity.antecedent < affinity.consequent].iloc[0]
    phones = affinity[(affinity.antecedent == "mobiles") & (affinity.consequent == "mobile_accessories")].iloc[0]
    corr = float(np.corrcoef(sellers.avg_handling_days, sellers.late_rate)[0, 1])

    md = f"""# Bazaar marketplace: sales & operations deep dive

_Generated {date.today().isoformat()} by `python -m analysis.report` from `data/bazaar.duckdb`. Every number is computed._

## TL;DR

1. **{inr(tot_gmv)} GMV over 18 months.** H1-2026 GMV is **{pct(yoy, 0)} above H1-2025**. The October festive sale did
   {inr(octo.gmv)} in one month at a **{pct(1 - octo.aov / kpi.aov.median(), 0)} lower AOV** (discounting).
2. **Late delivery is what drives bad reviews.** On-time orders average **{on_time.avg_score:.2f}★**, while late
   ones average **{late_avg:.2f}★**, and {pct(late_bad, 0)} of late orders get 1-2★ (vs {pct(on_time.share_1_2_star)} on time). Comparing
   like with like (same category, same state), late costs **{eff['stratified_gap']:.2f}★**
   (95% CI {eff['ci_low']:.2f} to {eff['ci_high']:.2f}), essentially the same as the naive gap ({eff['naive_gap']:.2f}). So it isn't a
   category or geography artefact. For scale, the gap between the best and worst category on on-time orders is only
   {eff['category_spread']:.2f}★ ({eff['worst_category']} is lowest).
3. **Lateness is a seller problem, not a geography problem.** Seller handling time (order → shipped) correlates **{corr:.2f}**
   with seller late-rate, while late rates by state are flat-ish (promise dates already pad for distance).
4. **The top 10% of sellers do {pct(top10.gmv.sum() / tot_gmv, 0)} of GMV.** {len(risky)} of them have >35% of orders late. That's the shortlist for
   a fulfilment-SLA conversation.
5. **Festive-sale customers are lower quality:** {pct(r_f.loc['first order in festive sale', 'repeat_90d'], 0)} reorder within 90 days vs
   {pct(r_f.loc['first order outside sale', 'repeat_90d'], 0)} for customers acquired at full price.
6. **Cash-on-delivery cancels at {pct(cod.cancel_rate)}** vs {pct(prepaid_cancel)} prepaid ({cod.cancel_rate / prepaid_cancel:.1f}x). COD is
   {pct(cod.share, 0)} of orders.
7. **Cross-sell:** {best_pair.antecedent} + {best_pair.consequent} has lift **{best_pair.lift:.1f}**. {pct(phones.confidence, 0)} of phone orders
   already include an accessory, and the other ~{pct(1 - phones.confidence, 0)} are the obvious bundle target.

## Growth

![gmv](figures/gmv_aov.png)

| month | orders | GMV | AOV | buyers | repeat-buyer share | cancel rate | late rate | avg review |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
""" + "\n".join(
        f"| {pd.Timestamp(r.month):%b %Y} | {r.orders:,} | {inr(r.gmv)} | ₹{r.aov:,.0f} | {r.buyers:,} | {pct(r.repeat_buyer_share)} | "
        f"{pct(r.cancel_rate)} | {pct(r.late_rate)} | {r.avg_review:.2f} |" for r in kpi.itertuples()
    ) + f"""

## Delivery experience → reviews

![late](figures/lateness_reviews.png)

| lateness | reviewed orders | avg ★ | 1-2★ share | 5★ share |
|---|---:|---:|---:|---:|
""" + "\n".join(
        f"| {r.lateness[3:]} | {r.reviewed_orders:,} | {r.avg_score:.2f} | {pct(r.share_1_2_star)} | {pct(r.share_5_star)} |"
        for r in lateness.itertuples()
    ) + f"""

The drop is a **cliff, not a slope**: being a few hours late costs almost as much as being three days late. The
promise matters more than the speed, which argues for **more conservative delivery estimates** on slow sellers,
not just faster shipping.

**By customer state** (late rate is fairly even, and distant states get longer promises):

| state | orders | late rate | median days | p90 days | avg ★ |
|---|---:|---:|---:|---:|---:|
""" + "\n".join(
        f"| {r.state} | {r.delivered_orders:,} | {pct(r.late_rate)} | {r.median_delivery_days} | {r.p90_delivery_days} | {r.avg_review:.2f} |"
        for r in by_state.itertuples()
    ) + f"""

## Sellers

![sellers](figures/sellers.png)

**Top sellers with a delivery problem** (top 10% by GMV, >35% late):

| seller | category | GMV share | orders | avg handling days | late rate | avg ★ |
|---|---|---:|---:|---:|---:|---:|
""" + ("\n".join(
        f"| {r.seller_id} | {r.main_category} | {pct(r.gmv_share, 2)} | {r.orders:,} | {r.avg_handling_days} | {pct(r.late_rate)} | {r.avg_review:.2f} |"
        for r in risky.itertuples()) or "| none | | | | | | |") + f"""

## Basket analysis

![affinity](figures/category_affinity.png)

| pair | orders together | support | confidence (A→B) | lift |
|---|---:|---:|---:|---:|
""" + "\n".join(
        f"| {r.antecedent} → {r.consequent} | {r.orders_with_both:,} | {pct(r.support, 2)} | {pct(r.confidence)} | {r.lift:.2f} |"
        for r in affinity.head(10).itertuples()
    ) + """

## Payments

| method | share | AOV | cancel rate | EMI share |
|---|---:|---:|---:|---:|
""" + "\n".join(
        f"| {r.payment_method} | {pct(r.share)} | ₹{r.aov:,.0f} | {pct(r.cancel_rate)} | {pct(r.emi_share)} |" for r in pay.itertuples()
    ) + """

## Recommendations

1. **Seller SLA programme** for the at-risk top sellers: handling-time targets, plus a pre-dispatch nudge when an order sits > 2 days.
2. **Promise dates per seller**, not per region. Add the seller's p80 handling time to the estimate, so being "late" means
   something went wrong rather than that the promise was optimistic.
3. **Phone + accessory bundle** at checkout (and baby care + toys).
4. **COD friction**: a small prepaid discount, or OTP-confirmed COD for first orders, to cut refusals at the door.
5. **Judge festive campaigns on 90-day value**, not on first-order count. Their customers come back less.
"""
    (ROOT / "reports" / "insights.md").write_text(md)


def excel(sheets: dict[str, pd.DataFrame]):
    path = ROOT / "reports" / "bazaar_kpis.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name[:31], index=False)
            ws = xw.sheets[name[:31]]
            ws.freeze_panes = "A2"
            for col in ws.columns:
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 40)
    return path


def main():
    con = connect()
    kpi = q(con, "01_monthly_kpis.sql")
    lateness = q(con, "02_delivery_vs_reviews.sql")
    by_state = q(con, "03_late_by_state.sql")
    sellers = q(con, "04_seller_scorecard.sql")
    affinity = q(con, "05_category_affinity.sql")
    repeat = q(con, "06_repeat_purchase.sql")
    pay = q(con, "07_payments.sql")
    eff = late_effect(con)
    figures(kpi, lateness, sellers, affinity, pay, by_state)
    write_insights(kpi, lateness, eff, sellers, affinity, repeat, pay, by_state)
    excel({"monthly_kpis": kpi, "lateness_vs_reviews": lateness, "late_by_state": by_state,
           "seller_scorecard": sellers, "category_affinity": affinity, "repeat_purchase": repeat, "payments": pay})
    print("late effect:", {k: round(v, 3) if isinstance(v, float) else v for k, v in eff.items()})
    print("wrote reports/insights.md, reports/bazaar_kpis.xlsx, reports/figures/")


if __name__ == "__main__":
    main()
