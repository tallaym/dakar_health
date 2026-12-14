select
    e.*, r.completed_date,
    (r.completed_date is not null)                                    as is_received,
    (r.completed_date is not null and r.completed_date <= e.due_date) as is_on_time
from {{ ref('int_expected_reports') }} e
left join {{ ref('stg_registrations') }} r
  on r.dataset_code = e.dataset_code and r.org_unit_code = e.org_unit_code and r.period = e.period
