select ds.code as dataset_code, e.data_element_uid, e.data_element_code, e.data_element_name
from raw.dataset_elements e
join {{ ref('stg_last_run') }} r on r.run_id = e.run_id
join raw.datasets ds on ds.run_id = e.run_id and ds.uid = e.dataset_uid
