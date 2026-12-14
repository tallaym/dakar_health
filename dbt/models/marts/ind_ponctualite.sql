select district_code, dataset_code, period,
       count(*) as n_attendus, count(*) filter (where is_on_time) as n_a_temps,
       round(count(*) filter (where is_on_time)::numeric / count(*), 4) as ponctualite
from {{ ref('int_reports') }}
group by 1, 2, 3
