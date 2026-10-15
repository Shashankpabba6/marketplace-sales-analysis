# Bazaar marketplace: sales & operations deep dive

_Generated 2026-10-15 by `python -m analysis.report` from `data/bazaar.duckdb`. Every number is computed._

## TL;DR

1. **₹27.02 cr GMV over 18 months.** H1-2026 GMV is **54% above H1-2025**. The October festive sale did
   ₹2.24 cr in one month at a **15% lower AOV** (discounting).
2. **Late delivery is what drives bad reviews.** On-time orders average **4.34★**, while late
   ones average **2.69★**, and 40% of late orders get 1-2★ (vs 0.6% on time). Comparing
   like with like (same category, same state), late costs **-1.64★**
   (95% CI -1.66 to -1.62), essentially the same as the naive gap (-1.64). So it isn't a
   category or geography artefact. For scale, the gap between the best and worst category on on-time orders is only
   0.18★ (fashion is lowest).
3. **Lateness is a seller problem, not a geography problem.** Seller handling time (order → shipped) correlates **0.90**
   with seller late-rate, while late rates by state are flat-ish (promise dates already pad for distance).
4. **The top 10% of sellers do 75% of GMV.** 4 of them have >35% of orders late. That's the shortlist for
   a fulfilment-SLA conversation.
5. **Festive-sale customers are lower quality:** 23% reorder within 90 days vs
   30% for customers acquired at full price.
6. **Cash-on-delivery cancels at 9.0%** vs 2.5% prepaid (3.6x). COD is
   20% of orders.
7. **Cross-sell:** baby_care + toys has lift **3.6**. 42% of phone orders
   already include an accessory, and the other ~58% are the obvious bundle target.

## Growth

![gmv](figures/gmv_aov.png)

| month | orders | GMV | AOV | buyers | repeat-buyer share | cancel rate | late rate | avg review |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Jan 2025 | 2,992 | ₹1.02 cr | ₹3,393 | 1,440 | 0.0% | 3.7% | 9.8% | 4.20 |
| Feb 2025 | 2,952 | ₹97.0 L | ₹3,284 | 1,934 | 27.6% | 4.0% | 10.6% | 4.15 |
| Mar 2025 | 3,321 | ₹1.12 cr | ₹3,377 | 2,396 | 34.4% | 4.4% | 10.6% | 4.18 |
| Apr 2025 | 3,276 | ₹1.22 cr | ₹3,729 | 2,516 | 42.7% | 4.0% | 9.9% | 4.19 |
| May 2025 | 3,659 | ₹1.26 cr | ₹3,452 | 2,871 | 42.5% | 3.7% | 10.4% | 4.17 |
| Jun 2025 | 3,677 | ₹1.27 cr | ₹3,454 | 3,013 | 44.3% | 3.3% | 10.4% | 4.16 |
| Jul 2025 | 3,854 | ₹1.30 cr | ₹3,374 | 3,236 | 45.6% | 3.6% | 9.8% | 4.17 |
| Aug 2025 | 4,188 | ₹1.47 cr | ₹3,510 | 3,606 | 46.8% | 3.5% | 10.7% | 4.17 |
| Sep 2025 | 4,031 | ₹1.38 cr | ₹3,411 | 3,510 | 47.9% | 4.2% | 9.7% | 4.18 |
| Oct 2025 | 7,627 | ₹2.24 cr | ₹2,940 | 6,220 | 43.6% | 3.9% | 7.5% | 4.21 |
| Nov 2025 | 4,423 | ₹1.59 cr | ₹3,591 | 3,937 | 48.5% | 3.9% | 10.8% | 4.15 |
| Dec 2025 | 4,640 | ₹1.64 cr | ₹3,531 | 4,136 | 49.4% | 4.0% | 10.7% | 4.17 |
| Jan 2026 | 4,832 | ₹1.61 cr | ₹3,342 | 4,359 | 48.9% | 3.2% | 9.6% | 4.16 |
| Feb 2026 | 4,550 | ₹1.62 cr | ₹3,555 | 4,155 | 50.8% | 3.6% | 10.1% | 4.16 |
| Mar 2026 | 5,228 | ₹1.79 cr | ₹3,425 | 4,756 | 49.3% | 3.8% | 10.0% | 4.20 |
| Apr 2026 | 5,048 | ₹1.75 cr | ₹3,463 | 4,604 | 50.6% | 3.5% | 10.2% | 4.18 |
| May 2026 | 5,411 | ₹1.89 cr | ₹3,486 | 4,981 | 49.0% | 4.2% | 9.8% | 4.16 |
| Jun 2026 | 5,352 | ₹1.88 cr | ₹3,516 | 4,963 | 50.4% | 3.9% | 8.7% | 4.19 |

## Delivery experience → reviews

![late](figures/lateness_reviews.png)

| lateness | reviewed orders | avg ★ | 1-2★ share | 5★ share |
|---|---:|---:|---:|---:|
| on time | 49,394 | 4.34 | 0.6% | 45.4% |
| < 1 day late | 2,718 | 2.79 | 35.1% | 1.0% |
| 1-3 days late | 2,098 | 2.64 | 43.0% | 0.9% |
| 3-7 days late | 533 | 2.43 | 55.0% | 0.4% |
| 7+ days late | 7 | 2.14 | 85.7% | 0.0% |

The drop is a **cliff, not a slope**: being a few hours late costs almost as much as being three days late. The
promise matters more than the speed, which argues for **more conservative delivery estimates** on slow sellers,
not just faster shipping.

**By customer state** (late rate is fairly even, and distant states get longer promises):

| state | orders | late rate | median days | p90 days | avg ★ |
|---|---:|---:|---:|---:|---:|
| Delhi | 7,741 | 12.1% | 4.7 | 6.9 | 4.14 |
| Rajasthan | 4,572 | 11.7% | 5.7 | 7.8 | 4.14 |
| Karnataka | 8,711 | 11.6% | 4.7 | 6.8 | 4.13 |
| Jammu & Kashmir | 1,226 | 11.5% | 7.5 | 10.0 | 4.18 |
| Maharashtra | 12,064 | 11.5% | 4.7 | 6.8 | 4.15 |
| Uttar Pradesh | 9,335 | 10.2% | 5.5 | 7.8 | 4.19 |
| West Bengal | 6,231 | 9.3% | 5.4 | 7.6 | 4.18 |
| Bihar | 4,207 | 9.3% | 6.3 | 8.6 | 4.18 |
| Kerala | 4,623 | 9.0% | 5.3 | 7.5 | 4.18 |
| Assam | 1,987 | 8.2% | 7.3 | 9.4 | 4.18 |
| Tamil Nadu | 7,042 | 7.5% | 5.0 | 7.3 | 4.20 |
| Telangana | 5,678 | 6.6% | 4.9 | 7.1 | 4.25 |
| Gujarat | 5,644 | 6.5% | 4.9 | 7.1 | 4.24 |

## Sellers

![sellers](figures/sellers.png)

**Top sellers with a delivery problem** (top 10% by GMV, >35% late):

| seller | category | GMV share | orders | avg handling days | late rate | avg ★ |
|---|---|---:|---:|---:|---:|---:|
| 13 | mobiles | 1.27% | 520 | 3.82 | 46.5% | 3.63 |
| 480 | mobiles | 0.43% | 71 | 3.8 | 46.5% | 3.69 |
| 355 | electronics | 0.34% | 233 | 5.0 | 96.5% | 2.80 |
| 82 | home_kitchen | 0.22% | 452 | 7.1 | 100.0% | 2.44 |

## Basket analysis

![affinity](figures/category_affinity.png)

| pair | orders together | support | confidence (A→B) | lift |
|---|---:|---:|---:|---:|
| toys → baby_care | 1,273 | 1.55% | 20.0% | 3.56 |
| baby_care → toys | 1,273 | 1.55% | 27.6% | 3.56 |
| home_kitchen → grocery | 1,570 | 1.91% | 14.4% | 2.32 |
| grocery → home_kitchen | 1,570 | 1.91% | 30.7% | 2.32 |
| mobile_accessories → mobiles | 3,848 | 4.68% | 25.0% | 2.24 |
| mobiles → mobile_accessories | 3,848 | 4.68% | 42.0% | 2.24 |
| sports → footwear | 897 | 1.09% | 23.5% | 1.86 |
| footwear → sports | 897 | 1.09% | 8.6% | 1.86 |
| fashion → footwear | 3,421 | 4.16% | 21.3% | 1.69 |
| footwear → fashion | 3,421 | 4.16% | 33.0% | 1.69 |

## Payments

| method | share | AOV | cancel rate | EMI share |
|---|---:|---:|---:|---:|
| upi | 47.7% | ₹3,429 | 2.5% | 0.0% |
| cod | 20.0% | ₹3,370 | 9.0% | 0.0% |
| card | 17.8% | ₹3,446 | 2.5% | 0.0% |
| wallet | 8.2% | ₹3,402 | 2.4% | 0.0% |
| emi | 6.2% | ₹3,351 | 2.9% | 15.5% |

## Recommendations

1. **Seller SLA programme** for the at-risk top sellers: handling-time targets, plus a pre-dispatch nudge when an order sits > 2 days.
2. **Promise dates per seller**, not per region. Add the seller's p80 handling time to the estimate, so being "late" means
   something went wrong rather than that the promise was optimistic.
3. **Phone + accessory bundle** at checkout (and baby care + toys).
4. **COD friction**: a small prepaid discount, or OTP-confirmed COD for first orders, to cut refusals at the door.
5. **Judge festive campaigns on 90-day value**, not on first-order count. Their customers come back less.
