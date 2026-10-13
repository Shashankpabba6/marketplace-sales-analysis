select
    state,
    count(*)                                         as delivered_orders,
    round(avg(is_late::int), 4)                      as late_rate,
    round(median(delivery_days), 1)                  as median_delivery_days,
    round(quantile_cont(delivery_days, 0.9), 1)      as p90_delivery_days,
    round(avg(review_score), 2)                      as avg_review
from order_facts
where status = 'delivered'
group by 1
order by late_rate desc;
