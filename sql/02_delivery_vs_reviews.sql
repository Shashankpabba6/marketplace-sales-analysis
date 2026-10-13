-- How review scores move with delivery lateness
select
    case
        when not is_late         then '0. on time'
        when days_late < 1       then '1. < 1 day late'
        when days_late < 3       then '2. 1-3 days late'
        when days_late < 7       then '3. 3-7 days late'
        else                          '4. 7+ days late'
    end                                                     as lateness,
    count(*)                                                as reviewed_orders,
    round(avg(review_score), 2)                             as avg_score,
    round(avg((review_score <= 2)::int), 4)                 as share_1_2_star,
    round(avg((review_score = 5)::int), 4)                  as share_5_star
from order_facts
where status = 'delivered' and review_score is not null
group by 1
order by 1;
