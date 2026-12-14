select g.district_code, g.dataset_code, g.period,
       coalesce(v.n_evaluees, 0) as n_variations_evaluees, coalesce(v.n_variations, 0) as n_variations,
       round(v.n_variations::numeric / nullif(v.n_evaluees, 0), 4) as taux_variations
from {{ ref('grille_district_mois') }} g
left join (
    select district_code, dataset_code, period,
           count(*) as n_evaluees, count(*) filter (where is_sudden_change) as n_variations
    from {{ ref('int_sudden_changes') }} group by 1, 2, 3
) v using (district_code, dataset_code, period)
