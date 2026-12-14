-- reçus <= attendus, à temps <= reçus, renseignées <= attendues, aberrantes <= évaluées…
select * from {{ ref('qualite_district_mois') }}
where n_recus > n_attendus or n_a_temps > n_recus
   or v_renseignees > v_attendues or n_aberrantes > n_evaluees or n_violations > n_regles_evaluees
   or n_variations > n_variations_evaluees
