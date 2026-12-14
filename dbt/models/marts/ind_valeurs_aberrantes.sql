select g.district_code, g.dataset_code, g.period,
       coalesce(o.n_evaluees, 0) as n_evaluees, coalesce(o.n_aberrantes, 0) as n_aberrantes,
       round(o.n_aberrantes::numeric / nullif(o.n_evaluees, 0), 4) as taux_aberrantes
from {{ ref('grille_district_mois') }} g
left join (
    select district_code, dataset_code, period,
           count(*) filter (where is_evaluated) as n_evaluees,
           count(*) filter (where is_outlier)   as n_aberrantes
    from {{ ref('int_outlier_flags') }} group by 1, 2, 3
) o using (district_code, dataset_code, period)
