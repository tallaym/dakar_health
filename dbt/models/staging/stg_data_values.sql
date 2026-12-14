-- état courant des valeurs : dernière version de chaque clé sur l'ensemble des chargements
-- (extraction complète puis incrémentales), sans les valeurs supprimées dans DHIS2.
with versions as (
    select v.*,
           row_number() over (
               partition by data_element, period, org_unit, category_option_combo, attribute_option_combo
               order by last_updated desc nulls last, loaded_at desc) as rang
    from raw.data_values v
    join raw.load_runs l on l.run_id = v.run_id and l.status = 'ok'
)
select
    e.data_element_code, e.dataset_code, v.period, f.org_unit_code, f.district_code,
    v.category_option_combo, v.attribute_option_combo,
    v.value::numeric as value, v.last_updated, v.run_id
from versions v
join {{ ref('stg_dataset_elements') }} e on e.data_element_uid = v.data_element
join {{ ref('stg_facilities') }} f on f.org_unit_uid = v.org_unit
where v.rang = 1 and not v.deleted and v.value is not null and v.value <> ''
