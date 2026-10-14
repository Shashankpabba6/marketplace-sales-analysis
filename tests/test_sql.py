"""SQL invariants on a small simulated marketplace."""
from pathlib import Path

import duckdb
import pytest

from analysis import simulate

SQL = Path(__file__).resolve().parent.parent / "sql"


@pytest.fixture(scope="module")
def con():
    c = duckdb.connect()
    for name, df in simulate.simulate(seed=2, n_customers=8000, n_sellers=120).items():
        c.register("t", df)
        c.execute(f"create table {name} as select * from t")
        c.unregister("t")
    c.execute((SQL / "00_order_facts.sql").read_text())
    return c


def run(con, f):
    return con.execute((SQL / f).read_text()).df()


def test_order_facts_one_row_per_order(con):
    n_orders = con.execute("select count(*) from orders").fetchone()[0]
    n, distinct = con.execute("select count(*), count(distinct order_id) from order_facts").fetchone()
    assert n == distinct == n_orders


def test_gmv_reconciles_with_items(con):
    kpi = run(con, "01_monthly_kpis.sql")
    items = con.execute("""select sum(quantity * unit_price) from order_items i join orders o using (order_id)
                           where o.status = 'delivered'""").fetchone()[0]
    assert kpi.gmv.sum() == pytest.approx(items, rel=1e-6)


def test_lateness_buckets_cover_all_reviews(con):
    lt = run(con, "02_delivery_vs_reviews.sql")
    reviewed = con.execute("select count(*) from order_facts where status='delivered' and review_score is not null").fetchone()[0]
    assert lt.reviewed_orders.sum() == reviewed
    assert lt.iloc[0].avg_score > lt.iloc[1:].avg_score.max()   # on-time reviews best


def test_seller_scorecard_shares(con):
    s = run(con, "04_seller_scorecard.sql")
    assert s.gmv_share.sum() == pytest.approx(1, abs=1e-3)
    assert s.cumulative_gmv_share.is_monotonic_increasing
    assert s.late_rate.between(0, 1).all()


def test_affinity_lift_is_symmetric(con):
    a = run(con, "05_category_affinity.sql").set_index(["antecedent", "consequent"])
    for (x, y), r in a.iterrows():
        if (y, x) in a.index:
            assert r.lift == pytest.approx(a.loc[(y, x)].lift, abs=0.01)


def test_repeat_rate_counts_customers_without_second_order(con):
    """Regression test: avg() over NULL used to drop one-time buyers from the denominator."""
    r = run(con, "06_repeat_purchase.sql")
    one_and_done = con.execute("""
        select count(*) from (select customer_id from orders where status='delivered' group by 1 having count(*) = 1)
    """).fetchone()[0]
    assert one_and_done > 0
    assert (r.repeat_90d < 0.9).all()
