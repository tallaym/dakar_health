-- clé DHIS2 d'une valeur : élément, période, unité, combinaisons de catégories
select data_element_code, period, org_unit_code, category_option_combo, attribute_option_combo, count(*)
from {{ ref('stg_data_values') }}
group by 1, 2, 3, 4, 5
having count(*) > 1
