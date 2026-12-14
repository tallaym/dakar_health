select ds.code as dataset_code, o.code as org_unit_code
from raw.dataset_org_units a
join {{ ref('stg_last_run') }} r on r.run_id = a.run_id
join raw.datasets ds on ds.run_id = a.run_id and ds.uid = a.dataset_uid
join raw.org_units o on o.run_id = a.run_id and o.uid = a.org_unit_uid
