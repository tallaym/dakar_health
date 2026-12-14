select district_code, dataset_code, period,
       count(*) as n_attendus, count(*) filter (where is_received) as n_recus,
       round(count(*) filter (where is_received)::numeric / count(*), 4) as completude_rapports
from {{ ref('int_reports') }}
group by 1, 2, 3
