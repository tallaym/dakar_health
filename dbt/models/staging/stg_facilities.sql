-- formations rattachées à leur district
select
    f.org_unit_uid, f.org_unit_code, f.name, f.opening_date, f.closed_date,
    d.org_unit_code as district_code, d.name as district_name
from {{ ref('stg_org_units') }} f
join {{ ref('stg_org_units') }} d on d.org_unit_code = f.parent_code
where f.level = {{ var('facility_level') }} and d.level = {{ var('district_level') }}
