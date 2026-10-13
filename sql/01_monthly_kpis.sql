select
    month,
    count(*) filter (where status = 'delivered')                                   as orders,
    round(sum(gmv) filter (where status = 'delivered'), 0)                         as gmv,
    round(avg(gmv) filter (where status = 'delivered'), 0)                         as aov,
    count(distinct customer_id) filter (where status = 'delivered')                as buyers,
    count(*) filter (where is_first_order)                                         as new_buyers,
    round(1 - count(*) filter (where is_first_order)
              / nullif(count(distinct customer_id) filter (where status = 'delivered'), 0), 4) as repeat_buyer_share,
    round(avg((status = 'cancelled')::int), 4)                                     as cancel_rate,
    round(avg(is_late::int) filter (where status = 'delivered'), 4)                as late_rate,
    round(avg(review_score), 2)                                                    as avg_review
from order_facts
group by 1
order by 1;
