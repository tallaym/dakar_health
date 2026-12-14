select
    o.uid                as org_unit_uid,
    o.code               as org_unit_code,
    o.name,
    o.level,
    p.code               as parent_code,
    o.opening_date,
    o.closed_date
from raw.org_units o
join {{ ref('stg_last_run') }} r on r.run_id = o.run_id
left join raw.org_units p on p.run_id = o.run_id and p.uid = o.parent_uid
