-- One row per order with everything the other analyses need. Created as a view so every
-- query below starts from the same definitions (GMV, lateness, first order...).
create or replace view order_facts as
with item_totals as (
    select order_id,
           sum(quantity * unit_price)          as gmv,
           count(*)                            as lines,
           count(distinct seller_id)           as sellers,
           min(seller_id)                      as any_seller
    from order_items group by 1
),
first_orders as (
    select customer_id, min(purchased_at) as first_purchase
    from orders where status = 'delivered' group by 1
)
select
    o.order_id,
    o.customer_id,
    c.state,
    o.purchased_at,
    date_trunc('month', o.purchased_at)::date                                     as month,
    o.status,
    t.gmv,
    t.lines,
    t.sellers,
    p.method                                                                       as payment_method,
    p.installments,
    s.delivered_at,
    s.estimated_delivery,
    date_diff('hour', o.purchased_at, s.delivered_at) / 24.0                      as delivery_days,
    date_diff('hour', o.purchased_at, s.shipped_at) / 24.0                        as handling_days,
    greatest(date_diff('hour', s.estimated_delivery, s.delivered_at) / 24.0, 0)   as days_late,
    s.delivered_at > s.estimated_delivery                                          as is_late,
    r.score                                                                        as review_score,
    o.purchased_at = f.first_purchase                                              as is_first_order,
    month(o.purchased_at) = 10 and day(o.purchased_at) between 8 and 20            as festive_sale
from orders o
join customers c using (customer_id)
join item_totals t using (order_id)
join payments p using (order_id)
left join shipments s using (order_id)
left join reviews r using (order_id)
left join first_orders f using (customer_id);
