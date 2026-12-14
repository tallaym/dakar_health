select g.district_code, g.dataset_code, g.period,
       coalesce(v.n_evalues, 0) as n_evalues, coalesce(v.n_violations, 0) as n_violations,
       round(v.n_violations::numeric / nullif(v.n_evalues, 0), 4) as taux_violations
from {{ ref('grille_district_mois') }} g
left join (
    select district_code, dataset_code, period,
           count(*) as n_evalues, count(*) filter (where is_violation) as n_violations
    from {{ ref('int_violations') }} group by 1, 2, 3
) v using (district_code, dataset_code, period)
