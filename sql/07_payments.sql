select
    payment_method,
    count(*)                                         as orders,
    round(count(*) / sum(count(*)) over (), 4)       as share,
    round(avg(gmv), 0)                               as aov,
    round(avg((status = 'cancelled')::int), 4)       as cancel_rate,
    round(avg((installments > 1)::int), 4)           as emi_share
from order_facts
group by 1
order by orders desc;
