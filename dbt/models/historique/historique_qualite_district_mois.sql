{{ config(materialized='incremental', schema='historique', on_schema_change='append_new_columns') }}
-- Historisation par instantanés : chaque exécution du pipeline AJOUTE ses indicateurs, sans écraser
-- les précédents. On peut ainsi reconstituer la valeur d'un indicateur telle qu'elle était connue à
-- une date donnée (un rapport tardif modifie a posteriori la complétude d'un mois déjà calculé).
-- Relancer dbt sans nouvelle extraction n'ajoute rien (même run_id) : le modèle est idempotent.
select
    q.*,
    l.started_at as extrait_le,
    now()        as calcule_le
from {{ ref('qualite_district_mois') }} q
join raw.load_runs l on l.run_id = q.run_id
{% if is_incremental() %}
where q.run_id not in (select distinct run_id from {{ this }})
{% endif %}
