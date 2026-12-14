-- valeurs attendues dans les rapports reçus : un élément du jeu par rapport reçu
select
    r.dataset_code, r.org_unit_code, r.district_code, r.period, e.data_element_code,
    (v.value is not null) as is_filled
from {{ ref('int_reports') }} r
join {{ ref('stg_dataset_elements') }} e on e.dataset_code = r.dataset_code
left join {{ ref('int_series_values') }} v on v.data_element_code = e.data_element_code and v.org_unit_code = r.org_unit_code and v.period = r.period
where r.is_received
