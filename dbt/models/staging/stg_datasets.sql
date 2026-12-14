select d.uid as dataset_uid, d.code as dataset_code, d.name, d.period_type, d.timely_days
from raw.datasets d
join {{ ref('stg_last_run') }} r on r.run_id = d.run_id
