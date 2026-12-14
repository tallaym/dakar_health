"""Recette des calculs sur un petit jeu de référence dont les indicateurs ont été calculés à la main
(protocole du mémoire, 2.6, point 3).

District D, 2 formations (F1, F2), jeu DK_DS_VAC (Penta 1, Penta 3 ; délai 15 jours), 2 mois.
  202401  F1 : complété le 10/02 (à temps, échéance 15/02) ; Penta1 = 40, Penta3 = 36
          F2 : complété le 01/03 (en retard)               ; Penta1 = 30, Penta3 = 35  (violation)
  202402  F1 : pas de rapport (Penta1 = 50 saisi sans complétude : ignoré)
          F2 : complété le 05/03 (à temps, échéance 15/03) ; Penta1 = 20, Penta3 manquant
Attendu (calcul manuel) :
  202401 : rapports 2/2 = 1,0 ; à temps 1/2 = 0,5 ; valeurs 4/4 = 1,0 ; violations 1/2 = 0,5
  202402 : rapports 1/2 = 0,5 ; à temps 1/2 = 0,5 ; valeurs 1/2 = 0,5 ; violations : aucune évaluable
  Valeurs aberrantes et variations brusques : séries trop courtes, non évaluées.
"""
from decimal import Decimal

import extract_load
from conftest import run_dbt

C = "HllvX50cXC0"


def ext():
    ou = [{"id": "ROOT0000001", "code": "DK", "name": "Région", "level": 1, "path": "/ROOT0000001"},
          {"id": "DIST0000001", "code": "D", "name": "District D", "level": 2, "parent": {"id": "ROOT0000001"}},
          {"id": "FAC00000001", "code": "F1", "name": "F1", "level": 3, "parent": {"id": "DIST0000001"}},
          {"id": "FAC00000002", "code": "F2", "name": "F2", "level": 3, "parent": {"id": "DIST0000001"}}]
    ds = [{"id": "DSVAC000001", "code": "DK_DS_VAC", "name": "Vaccination", "periodType": "Monthly", "timelyDays": 15,
           "dataSetElements": [{"dataElement": {"id": "DEPENTA0001", "code": "DK_PENTA1", "name": "Penta 1"}},
                               {"dataElement": {"id": "DEPENTA0003", "code": "DK_PENTA3", "name": "Penta 3"}}],
           "organisationUnits": [{"id": "FAC00000001"}, {"id": "FAC00000002"}]}]

    def v(de, pe, ou_, val):
        return {"dataElement": de, "period": pe, "orgUnit": ou_, "categoryOptionCombo": C,
                "attributeOptionCombo": C, "value": str(val), "lastUpdated": "2026-01-01T00:00:00"}
    dv = [v("DEPENTA0001", "202401", "FAC00000001", 40), v("DEPENTA0003", "202401", "FAC00000001", 36),
          v("DEPENTA0001", "202401", "FAC00000002", 30), v("DEPENTA0003", "202401", "FAC00000002", 35),
          v("DEPENTA0001", "202402", "FAC00000001", 50), v("DEPENTA0001", "202402", "FAC00000002", 20)]

    def r(pe, ou_, date):
        return {"dataSet": "DSVAC000001", "period": pe, "organisationUnit": ou_, "attributeOptionCombo": C,
                "date": date, "completed": True}
    regs = [r("202401", "FAC00000001", "2024-02-10"), r("202401", "FAC00000002", "2024-03-01"),
            r("202402", "FAC00000002", "2024-03-05")]
    return {"root": ou[0], "organisationUnits": ou, "dataSets": ds, "dataValues": dv,
            "completeDataSetRegistrations": regs}


def test_hand_computed_reference(clean_db, tmp_path):
    conn, env = clean_db
    with conn.cursor() as cur:
        cur.execute(extract_load.DDL)
        extract_load.load(cur, "ref", ext())
        cur.execute("insert into raw.load_runs (run_id, started_at, mode, status) values ('ref', now(), 'full', 'ok')")
    res = run_dbt(env, "2024-01-01", "2024-02-01", tmp_path)
    assert res.returncode == 0, res.stdout[-3000:]
    with conn.cursor() as cur:
        cur.execute("""select period, completude_rapports, ponctualite, completude_valeurs, taux_violations,
                              n_evaluees, taux_aberrantes, n_variations_evaluees
                       from indicateurs.qualite_district_mois where dataset_code = 'DK_DS_VAC' order by period""")
        rows = cur.fetchall()
    D = Decimal
    assert rows == [
        ("202401", D("1.0000"), D("0.5000"), D("1.0000"), D("0.5000"), 0, None, 0),
        ("202402", D("0.5000"), D("0.5000"), D("0.5000"), None, 0, None, 0),
    ]
