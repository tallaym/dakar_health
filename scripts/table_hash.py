"""Empreinte MD5 du contenu de la table d'indicateurs (hors run_id), pour vérifier l'idempotence :
deux exécutions de dbt sur les mêmes données brutes doivent donner la même empreinte."""
import hashlib

from settings import warehouse

cur = warehouse().cursor()
cur.execute("""select district_code, dataset_code, period, completude_rapports, ponctualite, completude_valeurs,
                      taux_aberrantes, taux_violations, taux_variations
               from indicateurs.qualite_district_mois order by 1, 2, 3""")
print(hashlib.md5(repr(cur.fetchall()).encode()).hexdigest())
