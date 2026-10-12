""""Bazaar" - a multi-seller Indian e-commerce marketplace, Jan 2025 - Jun 2026.

Tables: customers, sellers, products, orders, order_items, payments, shipments, reviews.

Baked in for the analysis to find (not told):
* late deliveries tank review scores, much more than anything else does
* delivery lateness depends on seller fulfilment quality and on distance (NE states, J&K)
* a handful of sellers drive a large share of GMV, and a few big sellers are chronically late
* categories have real cross-sell affinity (phones -> accessories, baby -> toys, ...)
* the big sale (Oct, "festive") pulls forward demand, and festive first-time buyers repeat less
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
START, END = pd.Timestamp("2025-01-01"), pd.Timestamp("2026-07-01")

STATES = {  # share of customers, logistics difficulty (extra days)
    "Maharashtra": (0.15, 0.0), "Karnataka": (0.11, 0.0), "Delhi": (0.10, 0.0), "Tamil Nadu": (0.09, 0.3),
    "Uttar Pradesh": (0.12, 0.8), "Gujarat": (0.07, 0.2), "West Bengal": (0.08, 0.7), "Telangana": (0.07, 0.2),
    "Kerala": (0.06, 0.6), "Rajasthan": (0.06, 1.0), "Bihar": (0.05, 1.6), "Assam": (0.025, 2.6),
    "Jammu & Kashmir": (0.015, 2.8),
}
CATS = {  # share of items, price median, weight
    "mobiles": (0.10, 14000), "mobile_accessories": (0.13, 600), "electronics": (0.07, 3500),
    "fashion": (0.18, 900), "footwear": (0.07, 1400), "home_kitchen": (0.12, 1100), "beauty": (0.09, 450),
    "books": (0.06, 350), "baby_care": (0.05, 700), "toys": (0.05, 800), "sports": (0.04, 1300), "grocery": (0.04, 500),
}
AFFINITY = [("mobiles", "mobile_accessories", 0.45), ("baby_care", "toys", 0.30), ("fashion", "footwear", 0.22),
            ("sports", "footwear", 0.25), ("home_kitchen", "grocery", 0.15), ("books", "toys", 0.10)]


def simulate(seed: int = 4, n_customers: int = 70000, n_sellers: int = 600) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    st_names = list(STATES)
    st_p = np.array([v[0] for v in STATES.values()]); st_p /= st_p.sum()
    customers = pd.DataFrame({"customer_id": np.arange(1, n_customers + 1),
                              "state": rng.choice(st_names, n_customers, p=st_p),
                              "signup_date": START + pd.to_timedelta(rng.integers(0, (END - START).days, n_customers), "D")})

    # seller size is heavy-tailed; fulfilment quality varies, and is NOT correlated with size
    sellers = pd.DataFrame({"seller_id": np.arange(1, n_sellers + 1),
                            "seller_state": rng.choice(["Maharashtra", "Karnataka", "Delhi", "Gujarat", "Tamil Nadu",
                                                         "Uttar Pradesh"], n_sellers),
                            "size": rng.pareto(2.2, n_sellers) + 1,
                            "handling_days": np.clip(rng.gamma(2.0, 0.8, n_sellers), 0.3, 8).round(1),
                            "main_category": rng.choice(list(CATS), n_sellers,
                                                        p=np.array([v[0] for v in CATS.values()]) / sum(v[0] for v in CATS.values()))})
    products = []
    pid = 1
    for s in sellers.itertuples():
        n = int(np.clip(s.size * 4, 3, 120))
        cats = np.where(rng.random(n) < 0.8, s.main_category, rng.choice(list(CATS), n))
        for c in cats:
            products.append((pid, s.seller_id, c, round(float(CATS[c][1] * rng.lognormal(0, 0.5)), 0)))
            pid += 1
    products = pd.DataFrame(products, columns=["product_id", "seller_id", "category", "list_price"])
    prod_by_cat = {c: g for c, g in products.groupby("category")}
    seller_w = sellers.set_index("seller_id")["size"]

    def pick_product(cat):
        g = prod_by_cat[cat]
        w = seller_w.reindex(g.seller_id).to_numpy()
        return g.iloc[rng.choice(len(g), p=w / w.sum())]

    days = pd.date_range(START, END - pd.Timedelta(days=1), freq="D")
    cat_names = list(CATS)
    cat_p = np.array([v[0] for v in CATS.values()]); cat_p /= cat_p.sum()
    active = customers.copy()
    cust_quality = rng.gamma(0.5, 1.0, n_customers)   # propensity to repurchase (most buy once or twice)
    has_bought = np.zeros(n_customers, bool)
    orders, items, pays, ships, reviews = [], [], [], [], []
    for d in days:
        growth = 1 + (d - START).days / 540 * 0.9
        festive = 2.8 if (d.month == 10 and 8 <= d.day <= 20) else 1.0
        weekend = 1.15 if d.day_of_week >= 5 else 1.0
        n_orders = rng.poisson(95 * growth * festive * weekend)
        eligible = customers.customer_id[customers.signup_date <= d].to_numpy()
        if len(eligible) == 0:
            continue
        # ~45% of orders come from first-time buyers (acquisition, drawn uniformly); the rest
        # are repeat orders from past buyers, weighted by how loyal each one is
        fresh = eligible[~has_bought[eligible - 1]]
        past = np.flatnonzero(has_bought) + 1
        n_new = min(len(fresh), rng.binomial(n_orders, 0.45 if len(past) else 1.0))
        buyers = list(rng.choice(fresh, n_new, replace=False)) if n_new else []
        if len(past) and n_orders > n_new:
            w = cust_quality[past - 1]
            buyers += list(rng.choice(past, n_orders - n_new, p=w / w.sum()))
        for cust in buyers:
            oid = len(orders) + 1
            state = customers.state.iat[cust - 1]
            first_cat = rng.choice(cat_names, p=cat_p)
            basket = [first_cat]
            for a, b, p in AFFINITY:
                if first_cat == a and rng.random() < p:
                    basket.append(b)
            if rng.random() < 0.12:
                basket.append(rng.choice(cat_names, p=cat_p))
            ts = d + pd.Timedelta(seconds=int(rng.integers(0, 86400)))
            total = 0.0
            sellers_in_order = []
            for line, c in enumerate(basket, 1):
                p = pick_product(c)
                disc = 0.25 if festive > 1 else rng.choice([0, 0, 0.05, 0.1])
                price = round(p.list_price * (1 - disc), 2)
                qty = 1 if p.list_price > 2000 else int(rng.choice([1, 1, 1, 2, 3]))
                items.append((oid, line, int(p.product_id), int(p.seller_id), qty, price))
                total += price * qty
                sellers_in_order.append(int(p.seller_id))
            method = rng.choice(["upi", "card", "cod", "emi", "wallet"], p=[0.48, 0.18, 0.2, 0.06, 0.08])
            # cash-on-delivery orders get refused at the door far more often
            cancelled = rng.random() < (0.09 if method == "cod" else 0.025)
            status = "cancelled" if cancelled else "delivered"
            orders.append((oid, int(cust), ts, status))
            has_bought[cust - 1] = True
            inst = int(rng.choice([3, 6, 9, 12])) if method == "emi" and total > 5000 else 1
            pays.append((oid, method, inst, round(total, 2)))
            if cancelled:
                continue
            # delivery time = slowest seller's handling + transit (distance) + noise; festive congestion
            hd = max(sellers.handling_days.iat[s - 1] for s in sellers_in_order)
            transit = 2.0 + STATES[state][1] + rng.gamma(1.5, 0.8) + (1.5 if festive > 1 else 0)
            actual = hd + transit
            promised = 6 + int(np.ceil(STATES[state][1])) + (2 if festive > 1 else 0)
            delivered = ts + pd.Timedelta(days=float(actual))
            estimate = (ts + pd.Timedelta(days=promised)).normalize() + pd.Timedelta(hours=23, minutes=59)
            if delivered >= END:
                continue
            ships.append((oid, ts + pd.Timedelta(days=float(hd)), delivered, estimate))
            late_days = (delivered - estimate).total_seconds() / 86400
            if rng.random() < 0.7:  # not everyone reviews
                base = 4.45 - 0.25 * (c == "fashion")   # fashion: fit/size complaints
                score = base - (1.6 + 0.12 * min(late_days, 10) if late_days > 0 else 0) + rng.normal(0, 0.75)
                score = int(np.clip(round(score), 1, 5))
                reviews.append((oid, score, delivered + pd.Timedelta(days=float(rng.integers(0, 6)))))
            # festive-acquired, low-propensity customers churn: dampen their future buying
            if festive > 1 and cust_quality[cust - 1] < 0.6:
                cust_quality[cust - 1] *= 0.5

    out = {
        "customers": customers,
        "sellers": sellers.drop(columns=["size", "handling_days"]),
        "products": products,
        "orders": pd.DataFrame(orders, columns=["order_id", "customer_id", "purchased_at", "status"]),
        "order_items": pd.DataFrame(items, columns=["order_id", "line_no", "product_id", "seller_id", "quantity", "unit_price"]),
        "payments": pd.DataFrame(pays, columns=["order_id", "method", "installments", "amount"]),
        "shipments": pd.DataFrame(ships, columns=["order_id", "shipped_at", "delivered_at", "estimated_delivery"]),
        "reviews": pd.DataFrame(reviews, columns=["order_id", "score", "reviewed_at"]),
    }
    return out


def write(db_path: Path = ROOT / "data" / "bazaar.duckdb") -> Path:
    import duckdb

    db_path.parent.mkdir(parents=True, exist_ok=True)
    db_path.unlink(missing_ok=True)
    con = duckdb.connect(str(db_path))
    for name, df in simulate().items():
        con.register("t", df)
        con.execute(f"create table {name} as select * from t")
        con.unregister("t")
        df.to_csv(db_path.parent / f"{name}.csv", index=False)
    con.close()
    return db_path


if __name__ == "__main__":
    import duckdb
    p = write()
    con = duckdb.connect(str(p), read_only=True)
    for t in ["customers", "sellers", "products", "orders", "order_items", "payments", "shipments", "reviews"]:
        print(f"{t:<12} {con.execute(f'select count(*) from {t}').fetchone()[0]:>9,}")
