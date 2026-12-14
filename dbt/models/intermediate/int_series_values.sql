-- une valeur par formation, élément et mois (somme des éventuelles désagrégations)
select data_element_code, dataset_code, org_unit_code, district_code, period, sum(value) as value
from {{ ref('stg_data_values') }}
group by 1, 2, 3, 4, 5
