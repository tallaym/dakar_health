-- règles de cohérence a <= b, évaluées seulement quand les deux valeurs sont renseignées
select
    a.org_unit_code, a.district_code, a.dataset_code, a.period, r.rule_id,
    a.value as value_a, b.value as value_b, (a.value > b.value) as is_violation
from {{ ref('regles_coherence') }} r
join {{ ref('int_series_values') }} a on a.data_element_code = r.element_a
join {{ ref('int_series_values') }} b
  on b.data_element_code = r.element_b and b.org_unit_code = a.org_unit_code and b.period = a.period
