-- grille de référence : une ligne par district, jeu de données et mois
select distinct district_code, dataset_code, period from {{ ref('int_expected_reports') }}
