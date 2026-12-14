-- un rapport attendu = une formation ouverte, assignée à un jeu de données, pour chaque mois
select
    a.dataset_code, f.org_unit_code, f.district_code, p.period, p.period_end,
    p.period_end + ds.timely_days as due_date
from {{ ref('stg_dataset_org_units') }} a
join {{ ref('stg_datasets') }} ds   on ds.dataset_code = a.dataset_code
join {{ ref('stg_facilities') }} f  on f.org_unit_code = a.org_unit_code
cross join {{ ref('stg_periods') }} p
where (f.opening_date is null or f.opening_date <= p.period_end)
  and (f.closed_date  is null or f.closed_date  >= p.period_start)
