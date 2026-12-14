"""Étape 9 : comparaison avec les contrôles natifs de DHIS2 (objectif 4 du mémoire).

Interroge DHIS2 sur la même fenêtre et les mêmes formations que le pipeline :
- analyse des règles de validation (dataAnalysis/validationRules) ;
- détection des valeurs atypiques (outlierDetection, algorithme MOD_Z_SCORE, même seuil que le
  pipeline, statistiques calculées sur toute la fenêtre).
Puis confronte, sur les mêmes clés (formation, élément, mois) :
  DHIS2 natif  <->  pipeline  <->  vérité terrain (si --truth est fourni).

Les requêtes sont faites district par district, car DHIS2 plafonne chaque réponse à 500 résultats.

Usage : python3 scripts/compare_native.py [--truth data/scenario_10]
Sorties : results/comparaison_native_<scénario>.json, .md et le détail natif en CSV.
"""
import argparse
import csv
import json
from pathlib import Path

import yaml

from settings import warehouse  # charge aussi .env
from dhis2_client import Dhis2
from extract_load import window


def q(cur, sql):
    cur.execute(sql)
    cols = [c.name for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def prf(pred, truth):
    tp, fp, fn = len(pred & truth), len(pred - truth), len(truth - pred)
    p = round(tp / (tp + fp), 4) if tp + fp else None
    r = round(tp / (tp + fn), 4) if tp + fn else None
    return {"detectees": len(pred), "vrais_positifs": tp, "faux_positifs": fp, "faux_negatifs": fn,
            "precision": p, "rappel": r}


def overlap(a, b, n_total=None):
    """Recouvrement entre DHIS2 (a) et le pipeline (b). Avec n_total (nombre de cas évalués),
    calcule aussi le kappa de Cohen : accord au-delà du hasard."""
    u = a | b
    res = {"communes": len(a & b), "seulement_dhis2": len(a - b), "seulement_pipeline": len(b - a),
           "jaccard": round(len(a & b) / len(u), 4) if u else None}
    if n_total:
        both, only_a, only_b = len(a & b), len(a - b), len(b - a)
        neither = n_total - both - only_a - only_b
        po = (both + neither) / n_total
        pa, pb = len(a) / n_total, len(b) / n_total
        pe = pa * pb + (1 - pa) * (1 - pb)
        res["kappa_cohen"] = round((po - pe) / (1 - pe), 4) if pe < 1 else None
        res["cas_evalues"] = n_total
    return res


def native_validation(api, districts, start, end, rule_ids):
    out = []
    for d in districts:
        body = {"ou": d["org_unit_uid"], "startDate": start, "endDate": end, "persist": False, "notification": False}
        res = api.request("POST", "dataAnalysis/validationRules", body=body, ok_codes=(200, 405))
        if isinstance(res, dict) and res.get("httpStatusCode") == 405:  # versions qui attendent un GET
            res = api.get("dataAnalysis/validationRules", ou=d["org_unit_uid"], startDate=start, endDate=end)
        rows = res if isinstance(res, list) else res.get("validationRuleViolations", res.get("rows", []))
        if len(rows) >= 500:
            print(f"  attention : {d['org_unit_code']} atteint le plafond de 500 violations")
        out += [r for r in rows if r.get("validationRuleId") in rule_ids]
    return out


def native_outliers(api, districts, ds_uids, start, end, threshold, max_results):
    path = "outlierDetection"
    out = []
    for d in districts:
        for ds in ds_uids:
            params = dict(ds=ds, ou=d["org_unit_uid"], startDate=start, endDate=end, dataStartDate=start,
                          dataEndDate=end, algorithm="MOD_Z_SCORE", threshold=threshold, maxResults=max_results)
            res = api.request("GET", path, params, ok_codes=(200, 404))
            if res.get("httpStatusCode") == 404 and path == "outlierDetection":
                path = "analytics/outlierDetection"  # versions récentes : nécessite les tables d'analyse
                res = api.get(path, **params)
            rows = res.get("outlierValues", [])
            if len(rows) >= max_results:
                print(f"  attention : {d['org_unit_code']} / {ds} atteint le plafond de {max_results} valeurs")
            out += rows
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/pipeline.yml")
    ap.add_argument("--truth", help="dossier du scénario simulé (vérité terrain), facultatif")
    ap.add_argument("--name", help="nom des fichiers de sortie (défaut : nom du dossier --truth)")
    args = ap.parse_args()
    name = args.name or (Path(args.truth).name if args.truth else "reel")
    cfg = yaml.safe_load(open(args.config, encoding="utf-8"))
    start, end = window(cfg["source"])
    thr = cfg["quality"]["outlier_threshold"]
    cur = warehouse().cursor()
    api = Dhis2()

    ous = q(cur, "select org_unit_uid, org_unit_code, level from staging.stg_org_units")
    ou_code = {o["org_unit_uid"]: o["org_unit_code"] for o in ous}
    districts = [o for o in ous if o["level"] == cfg["hierarchy"]["district_level"]]
    de_code = {e["data_element_uid"]: e["data_element_code"]
               for e in q(cur, "select data_element_uid, data_element_code from staging.stg_dataset_elements")}
    ds_uids = [d["dataset_uid"] for d in q(cur, "select dataset_uid from staging.stg_datasets")]
    rules = api.get_all("validationRules", filter=f"code:in:[{','.join(cfg['native']['validation_rules'])}]",
                        fields="id,code")
    rule_elem = {r["id"]: cfg["native"]["validation_rules"][r["code"]] for r in rules}
    if len(rule_elem) < len(cfg["native"]["validation_rules"]):
        print("attention : toutes les règles natives attendues n'ont pas été trouvées dans DHIS2")

    print(f"règles de validation DHIS2 sur {len(districts)} districts…")
    vr = native_validation(api, districts, start, end, set(rule_elem))
    print(f"valeurs atypiques DHIS2 (MOD_Z_SCORE, seuil {thr})…")
    ol = native_outliers(api, districts, ds_uids, start, end, thr, cfg["native"]["max_results"])

    Path("results").mkdir(exist_ok=True)
    with open(f"results/native_violations_{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["org_unit_code", "data_element_code", "period", "left", "right"])
        for r in vr:
            w.writerow([ou_code.get(r["organisationUnitId"]), rule_elem[r["validationRuleId"]], r["periodId"],
                        r.get("leftSideValue"), r.get("rightSideValue")])
    with open(f"results/native_outliers_{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["org_unit_code", "data_element_code", "period", "value", "score"])
        for r in ol:
            w.writerow([ou_code.get(r["ou"]), de_code.get(r["de"]), r["pe"], r.get("value"),
                        r.get("modifiedZScore", r.get("zScore"))])

    n_vr = {(ou_code.get(r["organisationUnitId"]), rule_elem[r["validationRuleId"]], r["periodId"]) for r in vr}
    n_ol = {(ou_code.get(r["ou"]), de_code.get(r["de"]), r["pe"]) for r in ol}
    rule_a = {r["rule_id"]: r["element_a"] for r in q(cur, "select * from referentiel.regles_coherence")}
    p_vr = {(v["org_unit_code"], rule_a[v["rule_id"]], v["period"])
            for v in q(cur, "select * from intermediate.int_violations where is_violation")}
    p_ol = {(o["org_unit_code"], o["data_element_code"], o["period"])
            for o in q(cur, "select * from intermediate.int_outlier_flags where is_outlier")}
    # sans le critère d'historique minimal, pour une comparaison à règles égales avec DHIS2
    p_ol_all = {(o["org_unit_code"], o["data_element_code"], o["period"])
                for o in q(cur, f"select * from intermediate.int_outlier_flags where mad > 0 and abs(modified_z) > {thr}")}

    n_rules = q(cur, "select count(*) n from intermediate.int_violations")[0]["n"]
    n_vals = q(cur, "select count(*) n from intermediate.int_series_values")[0]["n"]
    res = {"scenario": name, "fenetre": [start, end], "seuil_z_modifie": thr,
           "violations": {"dhis2": len(n_vr), "pipeline": len(p_vr), "accord": overlap(n_vr, p_vr, n_rules)},
           "valeurs_atypiques": {"dhis2": len(n_ol), "pipeline": len(p_ol),
                                 "accord": overlap(n_ol, p_ol, n_vals),
                                 "accord_sans_historique_minimal": overlap(n_ol, p_ol_all, n_vals)}}
    if args.truth:
        truth = list(csv.DictReader(open(Path(args.truth) / "truth_anomalies.csv", encoding="utf-8")))
        tv = {(t["org_unit_code"], t["data_element_code"], t["period"]) for t in truth if t["kind"] == "violation_logique"}
        to = {(t["org_unit_code"], t["data_element_code"], t["period"]) for t in truth if t["kind"] == "valeur_aberrante"}
        res["vs_verite"] = {"violations": {"dhis2": prf(n_vr, tv), "pipeline": prf(p_vr, tv)},
                            "valeurs_atypiques": {"dhis2": prf(n_ol, to), "pipeline": prf(p_ol, to)}}
    json.dump(res, open(f"results/comparaison_native_{name}.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)

    md = [f"# Comparaison avec les contrôles natifs de DHIS2 : {name}", "",
          f"Fenêtre {start} → {end}, score Z modifié au seuil {thr}.", "",
          "| Contrôle | DHIS2 | Pipeline | Communes | Seulement DHIS2 | Seulement pipeline | Jaccard | Kappa |",
          "|---|---|---|---|---|---|---|---|"]
    for label, k in (("Violations logiques", "violations"), ("Valeurs atypiques", "valeurs_atypiques")):
        a = res[k]["accord"]
        md.append(f"| {label} | {res[k]['dhis2']} | {res[k]['pipeline']} | {a['communes']} | "
                  f"{a['seulement_dhis2']} | {a['seulement_pipeline']} | {a['jaccard']} | {a['kappa_cohen']} |")
    a = res["valeurs_atypiques"]["accord_sans_historique_minimal"]
    md += ["", f"Valeurs atypiques sans le critère d'historique minimal du pipeline : {a['communes']} communes, "
               f"Jaccard {a['jaccard']}."]
    if args.truth:
        md += ["", "## Face à la vérité terrain", "", "| Contrôle | Source | Détectées | Précision | Rappel |",
               "|---|---|---|---|---|"]
        for label, k in (("Violations logiques", "violations"), ("Valeurs atypiques", "valeurs_atypiques")):
            for src in ("dhis2", "pipeline"):
                m = res["vs_verite"][k][src]
                md.append(f"| {label} | {src} | {m['detectees']} | {m['precision']} | {m['rappel']} |")
    Path(f"results/comparaison_native_{name}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
