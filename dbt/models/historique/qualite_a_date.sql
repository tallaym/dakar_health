{{ config(materialized='view', schema='historique') }}
-- Pour chaque date d'extraction, l'état des indicateurs connu à cette date.
-- Exemple : valeur connue au 2026-12-20 =
--   select * from historique.qualite_a_date where extrait_le = (select max(extrait_le)
--     from historique.qualite_a_date where extrait_le <= '2026-12-20')
select district_code, district_name, dataset_code, period, run_id, extrait_le,
       completude_rapports, ponctualite, completude_valeurs, taux_aberrantes, taux_violations, taux_variations
from {{ ref('historique_qualite_district_mois') }}
