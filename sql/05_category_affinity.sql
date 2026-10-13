-- Market-basket analysis on categories: support, confidence, lift for category pairs bought together
with order_cats as (
    select distinct i.order_id, p.category
    from order_items i join products p using (product_id)
),
n as (select count(distinct order_id) as orders from order_cats),
single as (
    select category, count(*) as orders_with from order_cats group by 1
),
pairs as (
    select a.category as antecedent, b.category as consequent, count(*) as orders_with_both
    from order_cats a join order_cats b on a.order_id = b.order_id and a.category <> b.category
    group by 1, 2
)
select
    p.antecedent,
    p.consequent,
    p.orders_with_both,
    round(p.orders_with_both / n.orders, 5)                                            as support,
    round(p.orders_with_both / sa.orders_with, 4)                                      as confidence,
    round((p.orders_with_both / sa.orders_with) / (sc.orders_with / n.orders), 2)      as lift
from pairs p
cross join n
join single sa on sa.category = p.antecedent
join single sc on sc.category = p.consequent
where p.orders_with_both >= 50
order by lift desc;
