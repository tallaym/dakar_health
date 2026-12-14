select * from {{ ref('qualite_district_mois') }}
where completude_rapports not between 0 and 1
   or ponctualite not between 0 and 1
   or completude_valeurs not between 0 and 1
   or taux_aberrantes not between 0 and 1
   or taux_violations not between 0 and 1
   or taux_variations not between 0 and 1
