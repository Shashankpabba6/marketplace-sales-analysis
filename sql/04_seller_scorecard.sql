-- Seller scorecard + GMV concentration. Late / review are attributed to every seller in the
-- order (multi-seller orders are ~10%, small enough not to blur the picture).
with seller_orders as (
    select distinct i.seller_id, f.order_id, f.is_late, f.handling_days, f.review_score, f.status
    from order_items i join order_facts f using (order_id)
),
seller_gmv as (
    select i.seller_id, sum(i.quantity * i.unit_price) as gmv
    from order_items i join orders o using (order_id)
    where o.status = 'delivered'
    group by 1
),
card as (
    select
        s.seller_id,
        any_value(sl.main_category)                                  as main_category,
        g.gmv,
        count(*) filter (where s.status = 'delivered')               as orders,
        round(avg(s.handling_days), 2)                               as avg_handling_days,
        round(avg(s.is_late::int), 4)                                as late_rate,
        round(avg(s.review_score), 2)                                as avg_review,
        count(s.review_score)                                        as reviews
    from seller_orders s
    join sellers sl using (seller_id)
    join seller_gmv g using (seller_id)
    group by s.seller_id, g.gmv
)
select
    *,
    round(gmv / sum(gmv) over (), 5)                                                   as gmv_share,
    round(sum(gmv) over (order by gmv desc rows unbounded preceding) / sum(gmv) over (), 4) as cumulative_gmv_share,
    row_number() over (order by gmv desc)                                              as gmv_rank,
    -- flag: big enough to matter, and hurting the customer experience
    gmv >= quantile_cont(gmv, 0.9) over () and late_rate > 0.35                       as at_risk_top_seller
from card
order by gmv desc;
