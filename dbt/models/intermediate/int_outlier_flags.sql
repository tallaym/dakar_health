-- score Z modifié par série (même formation, même élément) : 0,6745 (x - médiane) / MAD
with med as (
    select org_unit_code, data_element_code,
           percentile_cont(0.5) within group (order by value) as median, count(*) as n
    from {{ ref('int_series_values') }}
    group by 1, 2
),
mad as (
    select v.org_unit_code, v.data_element_code,
           percentile_cont(0.5) within group (order by abs(v.value - m.median)) as mad
    from {{ ref('int_series_values') }} v
    join med m using (org_unit_code, data_element_code)
    group by 1, 2
)
select
    v.*, m.median, d.mad, m.n as n_series,
    case when d.mad > 0 then 0.6745 * (v.value - m.median) / d.mad end as modified_z,
    -- évaluée seulement si la série est assez longue et non constante
    (m.n >= {{ var('min_history') }} and d.mad > 0) as is_evaluated,
    (m.n >= {{ var('min_history') }} and d.mad > 0
        and abs(0.6745 * (v.value - m.median) / d.mad) > {{ var('outlier_threshold') }}) as is_outlier
from {{ ref('int_series_values') }} v
join med m using (org_unit_code, data_element_code)
join mad d using (org_unit_code, data_element_code)
