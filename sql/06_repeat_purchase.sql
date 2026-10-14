-- Do customers acquired in the festive sale come back? 90-day repeat rate by first-order type.
with firsts as (
    select customer_id, purchased_at as first_at, festive_sale as first_in_sale, month as first_month
    from order_facts
    where is_first_order
),
nexts as (
    select f.customer_id,
           min(o.purchased_at) filter (where o.purchased_at > f.first_at)         as second_at
    from firsts f join order_facts o using (customer_id)
    where o.status = 'delivered'
    group by 1
)
select
    case when f.first_in_sale then 'first order in festive sale' else 'first order outside sale' end as cohort,
    count(*)                                                                         as customers,
    -- coalesce matters: customers with no 2nd order give NULL, and avg() would silently drop them
    round(avg(coalesce(n.second_at <= f.first_at + interval 90 day, false)::int), 4) as repeat_90d,
    round(median(date_diff('day', f.first_at, n.second_at)), 0)                       as median_days_to_2nd
from firsts f
left join nexts n using (customer_id)
-- need 90 days of follow-up
where f.first_at < (select max(purchased_at) from order_facts) - interval 90 day
group by 1;
