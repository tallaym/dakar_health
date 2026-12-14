-- une seule ligne par exécution, district, jeu de données et mois dans l'historique
select run_id, district_code, dataset_code, period, count(*)
from {{ ref('historique_qualite_district_mois') }}
group by 1, 2, 3, 4
having count(*) > 1
