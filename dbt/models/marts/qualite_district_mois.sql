-- table finale : tous les indicateurs par district, jeu de données et mois
select
    g.district_code, f.district_name, g.dataset_code, g.period,
    cr.n_attendus, cr.n_recus, cr.completude_rapports,
    p.n_a_temps, p.ponctualite,
    cv.v_attendues, cv.v_renseignees, cv.completude_valeurs,
    va.n_evaluees, va.n_aberrantes, va.taux_aberrantes,
    vl.n_evalues as n_regles_evaluees, vl.n_violations, vl.taux_violations,
    vb.n_variations_evaluees, vb.n_variations, vb.taux_variations,
    (select run_id from {{ ref('stg_last_run') }}) as run_id
from {{ ref('grille_district_mois') }} g
join (select distinct district_code, district_name from {{ ref('stg_facilities') }}) f using (district_code)
join {{ ref('ind_completude_rapports') }} cr using (district_code, dataset_code, period)
join {{ ref('ind_ponctualite') }} p          using (district_code, dataset_code, period)
join {{ ref('ind_completude_valeurs') }} cv  using (district_code, dataset_code, period)
join {{ ref('ind_valeurs_aberrantes') }} va  using (district_code, dataset_code, period)
join {{ ref('ind_violations_logiques') }} vl using (district_code, dataset_code, period)
join {{ ref('ind_variations_brusques') }} vb using (district_code, dataset_code, period)
