-- rapports clôturés (dernière extraction complète), date de clôture la plus ancienne par rapport
select ds.dataset_code, c.period, f.org_unit_code, min(c.completed_date)::date as completed_date
from raw.complete_registrations c
join {{ ref('stg_last_run') }} r on r.run_id = c.run_id
join {{ ref('stg_datasets') }} ds on ds.dataset_uid = c.dataset
join {{ ref('stg_facilities') }} f on f.org_unit_uid = c.org_unit
where c.completed
group by 1, 2, 3
