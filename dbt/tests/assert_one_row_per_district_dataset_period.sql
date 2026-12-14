-- une seule ligne par district, jeu de données et mois
select district_code, dataset_code, period, count(*)
from {{ ref('qualite_district_mois') }}
group by 1, 2, 3
having count(*) > 1
