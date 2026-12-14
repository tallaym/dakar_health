-- dernière exécution réussie (les métadonnées et la complétude sont des extractions complètes)
select run_id, started_at
from raw.load_runs
where status = 'ok'
order by started_at desc
limit 1
