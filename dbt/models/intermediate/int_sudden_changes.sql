-- 6e indicateur : variation brusque (changement de niveau) dans une série (formation, élément).
-- On compare la médiane des 3 valeurs à partir du mois t à celle des 3 valeurs précédentes.
-- Les médianes de 3 valeurs neutralisent une valeur aberrante isolée (déjà couverte par le score Z
-- modifié) et le bruit d'un mois à l'autre ; seul un changement durable de niveau est signalé.
-- Le point retenu est celui où le rapport est le plus marqué parmi t-1, t, t+1 (pas de triple alerte).
with s as (
    select v.*,
           lag(value, 1) over w as p1, lag(value, 2) over w as p2, lag(value, 3) over w as p3,
           value as n0, lead(value, 1) over w as n1, lead(value, 2) over w as n2
    from {{ ref('int_series_values') }} v
    window w as (partition by org_unit_code, data_element_code order by period)
),
r as (
    select *,
           (p1 + p2 + p3 - greatest(p1, p2, p3) - least(p1, p2, p3)) as median_before,
           (n0 + n1 + n2 - greatest(n0, n1, n2) - least(n0, n1, n2)) as median_after
    from s
    where p3 is not null and n2 is not null
),
k as (
    select *,
           abs(ln(greatest(median_after, {{ var('sudden_change_min_base') }})
                  / greatest(median_before, {{ var('sudden_change_min_base') }}))) as log_ratio
    from r
)
select
    org_unit_code, district_code, dataset_code, data_element_code, period, value,
    median_before, median_after, log_ratio,
    log_ratio > ln({{ var('sudden_change_ratio') }})
      and log_ratio >= coalesce(lag(log_ratio)  over w, 0)
      and log_ratio >  coalesce(lead(log_ratio) over w, 0) as is_sudden_change
from k
window w as (partition by org_unit_code, data_element_code order by period)
