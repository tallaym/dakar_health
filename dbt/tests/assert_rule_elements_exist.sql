{{ config(severity="warn") }}
-- chaque règle de cohérence porte sur des éléments réellement extraits de DHIS2
-- (avertissement seulement : un jeu de données partiel peut ne pas contenir tous les éléments)
select r.* from {{ ref('regles_coherence') }} r
left join {{ ref('stg_dataset_elements') }} a on a.data_element_code = r.element_a
left join {{ ref('stg_dataset_elements') }} b on b.data_element_code = r.element_b
where a.data_element_code is null or b.data_element_code is null
