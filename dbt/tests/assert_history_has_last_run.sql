-- l'historique contient bien la dernière exécution réussie
select run_id from {{ ref('stg_last_run') }}
where run_id not in (select run_id from {{ ref('historique_qualite_district_mois') }})
