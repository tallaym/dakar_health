select g.district_code, g.dataset_code, g.period,
       coalesce(v.v_attendues, 0) as v_attendues, coalesce(v.v_renseignees, 0) as v_renseignees,
       round(v.v_renseignees::numeric / nullif(v.v_attendues, 0), 4) as completude_valeurs
from {{ ref('grille_district_mois') }} g
left join (
    select district_code, dataset_code, period,
           count(*) as v_attendues, count(*) filter (where is_filled) as v_renseignees
    from {{ ref('int_expected_values') }} group by 1, 2, 3
) v using (district_code, dataset_code, period)
