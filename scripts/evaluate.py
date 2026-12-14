"""Étape 8 : évaluation des indicateurs face à la vérité terrain de la simulation.

Le pipeline ne lit jamais la vérité terrain ; ce script la confronte, après coup, à ce que
l'entrepôt a calculé (dernière exécution) :
1. indicateurs déterministes (complétude des rapports, ponctualité, complétude des valeurs) :
   écart entre les comptes calculés et ceux attendus d'après la vérité, par district/jeu/mois ;
2. valeurs aberrantes : précision, rappel et F1 du score Z modifié, balayage du seuil, et comparaison
   avec le score Z classique (moyenne, écart-type) au seuil 3 ;
3. violations logiques : précision et rappel ;
   variations brusques : précision et rappel face aux ruptures de niveau injectées ;
4. classement des districts : corrélation de Spearman entre le facteur de qualité injecté et les
   indicateurs (un district « mauvais » doit ressortir comme tel).

Usage : python3 scripts/evaluate.py --truth data/scenario_10
Sorties : results/evaluation_<scénario>.json et .md
"""
import argparse
import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from settings import warehouse  # charge aussi .env


def q(cur, sql):
    cur.execute(sql)
    cols = [c.name for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def prf(pred, truth):
    tp, fp, fn = len(pred & truth), len(pred - truth), len(truth - pred)
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = 2 * p * r / (p + r) if p and r else None
    rnd = lambda x: round(x, 4) if x is not None else None
    return {"vrais_positifs": tp, "faux_positifs": fp, "faux_negatifs": fn,
            "precision": rnd(p), "rappel": rnd(r), "f1": rnd(f)}


def spearman(xs, ys):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    mx, my = statistics.mean(rx), statistics.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return round(num / den, 4) if den else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--truth", required=True, help="dossier du scénario (truth_anomalies.csv, meta.json)")
    ap.add_argument("--config", default="config/pipeline.yml")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.config, encoding="utf-8"))
    name = Path(args.truth).name
    truth = list(csv.DictReader(open(Path(args.truth) / "truth_anomalies.csv", encoding="utf-8")))
    meta = json.load(open(Path(args.truth) / "meta.json", encoding="utf-8"))
    cur = warehouse().cursor()
    run = q(cur, "select run_id from staging.stg_last_run")[0]["run_id"]

    # --- 1. indicateurs déterministes -------------------------------------------------
    exp = defaultdict(Counter)
    for t in truth:
        exp[(t["district_code"], t["dataset_code"], t["period"])][t["kind"]] += 1
    rows = q(cur, "select * from indicateurs.qualite_district_mois")
    ecarts = {"rapports_manquants": 0, "rapports_tardifs": 0, "valeurs_manquantes": 0}
    n_cells_err = 0
    for r in rows:
        e = exp[(r["district_code"], r["dataset_code"], r["period"])]
        d1 = abs((r["n_attendus"] - r["n_recus"]) - (e["rapport_manquant"] + e["retention_prolongee"]))
        d2 = abs((r["n_recus"] - r["n_a_temps"]) - e["rapport_tardif"])
        d3 = abs((r["v_attendues"] - r["v_renseignees"]) - e["valeur_manquante"])
        ecarts["rapports_manquants"] = max(ecarts["rapports_manquants"], d1)
        ecarts["rapports_tardifs"] = max(ecarts["rapports_tardifs"], d2)
        ecarts["valeurs_manquantes"] = max(ecarts["valeurs_manquantes"], d3)
        n_cells_err += (d1 + d2 + d3) > 0
    det = {"cellules_district_jeu_mois": len(rows), "cellules_en_ecart": n_cells_err,
           "ecart_max_en_nombre": ecarts,
           "totaux_calcules": {
               "rapports_manquants": sum(r["n_attendus"] - r["n_recus"] for r in rows),
               "rapports_tardifs": sum(r["n_recus"] - r["n_a_temps"] for r in rows),
               "valeurs_manquantes": sum(r["v_attendues"] - r["v_renseignees"] for r in rows)},
           "totaux_verite": {
               "rapports_manquants": sum(1 for t in truth if t["kind"] in ("rapport_manquant", "retention_prolongee")),
               "rapports_tardifs": sum(1 for t in truth if t["kind"] == "rapport_tardif"),
               "valeurs_manquantes": sum(1 for t in truth if t["kind"] == "valeur_manquante")}}

    # --- 2. valeurs aberrantes ----------------------------------------------------------
    key = lambda o, e, p: (o, e, p)
    t_out = {key(t["org_unit_code"], t["data_element_code"], t["period"]) for t in truth if t["kind"] == "valeur_aberrante"}
    flags = q(cur, "select org_unit_code, data_element_code, period, value, modified_z, is_evaluated "
                   "from intermediate.int_outlier_flags")
    evaluated = [f for f in flags if f["is_evaluated"]]
    thr = cfg["quality"]["outlier_threshold"]
    pred = {key(f["org_unit_code"], f["data_element_code"], f["period"]) for f in evaluated
            if abs(float(f["modified_z"])) > thr}
    out = {"seuil": thr, "valeurs_evaluees": len(evaluated), **prf(pred, t_out)}
    sweep = []
    for s in [2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0]:
        p = {key(f["org_unit_code"], f["data_element_code"], f["period"]) for f in evaluated
             if abs(float(f["modified_z"])) > s}
        sweep.append({"seuil": s, **prf(p, t_out)})
    # score Z classique au seuil 3, sur les mêmes séries
    series = defaultdict(list)
    for f in flags:
        series[(f["org_unit_code"], f["data_element_code"])].append(f)
    pred_z = set()
    for vals in series.values():
        xs = [float(v["value"]) for v in vals]
        if len(xs) >= cfg["quality"]["min_history"] and statistics.pstdev(xs) > 0:
            m, sd = statistics.mean(xs), statistics.pstdev(xs)
            pred_z |= {key(v["org_unit_code"], v["data_element_code"], v["period"]) for v in vals
                       if abs(float(v["value"]) - m) / sd > 3}
    classique = {"seuil": 3, **prf(pred_z, t_out)}
    fp_by_elem = Counter(k[1] for k in pred - t_out)

    # --- 3. violations logiques ---------------------------------------------------------
    t_v = {key(t["org_unit_code"], t["data_element_code"], t["period"]) for t in truth if t["kind"] == "violation_logique"}
    rules = {r["rule_id"]: r["element_a"] for r in q(cur, "select * from referentiel.regles_coherence")}
    pv = {key(v["org_unit_code"], rules[v["rule_id"]], v["period"])
          for v in q(cur, "select * from intermediate.int_violations where is_violation")}
    viol = prf(pv, t_v)
    viol["dont_collaterales_aberrantes"] = sum(1 for t in truth if t["kind"] == "violation_logique"
                                               and t["cause"] == "collaterale_aberrante")

    # --- 3 bis. variations brusques (6e indicateur) -------------------------------------
    sc = q(cur, "select org_unit_code, data_element_code, period, is_sudden_change from intermediate.int_sudden_changes")
    evaluated_sc = {key(r["org_unit_code"], r["data_element_code"], r["period"]) for r in sc}
    t_rup = {key(t["org_unit_code"], t["data_element_code"], t["period"]) for t in truth if t["kind"] == "rupture_niveau"}
    # évaluable : la rupture a assez de valeurs autour d'elle (3 avant, 3 à partir de t0)
    t_rup_eval = t_rup & evaluated_sc
    p_sc = {key(r["org_unit_code"], r["data_element_code"], r["period"]) for r in sc if r["is_sudden_change"]}
    # alertes situées sur une valeur aberrante ou juste après (la médiane devrait les neutraliser)
    def nxt(p):
        y, m = int(p[:4]), int(p[4:])
        return f"{y + (m == 12)}{m % 12 + 1:02d}"
    autour_aberrantes = t_out | {(k[0], k[1], nxt(k[2])) for k in t_out}
    # tolérance d'un mois : une rupture signalée à t0-1, t0 ou t0+1 est considérée comme détectée
    def month_index(p):
        return int(p[:4]) * 12 + int(p[4:])
    rup_by_series = defaultdict(list)
    for k in t_rup_eval:
        rup_by_series[(k[0], k[1])].append(month_index(k[2]))
    tp_flags = {k for k in p_sc if any(abs(month_index(k[2]) - m) <= 1 for m in rup_by_series[(k[0], k[1])])}
    found = {k for k in t_rup_eval
             if any(f[0] == k[0] and f[1] == k[1] and abs(month_index(f[2]) - month_index(k[2])) <= 1 for f in p_sc)}
    tol = {"alertes": len(p_sc), "alertes_justes": len(tp_flags), "ruptures_retrouvees": len(found),
           "precision": round(len(tp_flags) / len(p_sc), 4) if p_sc else None,
           "rappel": round(len(found) / len(t_rup_eval), 4) if t_rup_eval else None}
    tol["f1"] = round(2 * tol["precision"] * tol["rappel"] / (tol["precision"] + tol["rappel"]), 4) \
        if tol["precision"] and tol["rappel"] else None
    var = {"seuil": cfg["quality"]["sudden_change_ratio"], "variations_evaluees": len(sc),
           "ruptures_injectees": len(t_rup), "ruptures_evaluables": len(t_rup_eval),
           "vs_ruptures_tolerance_1_mois": tol,
           "vs_ruptures": prf(p_sc, t_rup_eval),
           "alertes_expliquees_par_une_aberrante": len(p_sc & autour_aberrantes)}

    # --- 4. classement des districts ----------------------------------------------------
    dist = q(cur, """select district_code, district_name, avg(completude_rapports) cr, avg(ponctualite) po,
                        avg(completude_valeurs) cv, avg(taux_aberrantes) ta, avg(taux_violations) tv
                     from indicateurs.qualite_district_mois group by 1, 2 order by 1""")
    fac = meta["district_factor"]
    dist = [d for d in dist if d["district_code"] in fac]
    f = [fac[d["district_code"]] for d in dist]
    classement = {
        "spearman_facteur_vs_1_moins_completude_rapports": spearman(f, [1 - float(d["cr"]) for d in dist]),
        "spearman_facteur_vs_1_moins_ponctualite": spearman(f, [1 - float(d["po"]) for d in dist]),
        "spearman_facteur_vs_1_moins_completude_valeurs": spearman(f, [1 - float(d["cv"] or 0) for d in dist]),
        "districts": [{"district": d["district_name"], "facteur_injecte": fac[d["district_code"]],
                       "completude_rapports": round(float(d["cr"]), 4), "ponctualite": round(float(d["po"]), 4),
                       "completude_valeurs": round(float(d["cv"] or 0), 4)} for d in dist]}

    res = {"scenario": name, "run_id": run, "taux_anomalies": meta["rate"],
           "anomalies_injectees": meta["truth_counts"], "indicateurs_deterministes": det,
           "valeurs_aberrantes_z_modifie": out, "balayage_seuil_z_modifie": sweep,
           "z_classique": classique, "fausses_alertes_par_element": dict(fp_by_elem),
           "violations_logiques": viol, "variations_brusques": var, "classement_districts": classement}
    Path("results").mkdir(exist_ok=True)
    json.dump(res, open(f"results/evaluation_{name}.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)

    md = [f"# Évaluation face à la vérité terrain : {name} (taux {meta['rate']})", "",
          f"Exécution évaluée : `{run}`", "",
          "## Indicateurs déterministes", "",
          "| Mesure | Calculé | Vérité | Écart max par cellule |", "|---|---|---|---|"]
    for k in ("rapports_manquants", "rapports_tardifs", "valeurs_manquantes"):
        md.append(f"| {k.replace('_', ' ')} | {det['totaux_calcules'][k]} | {det['totaux_verite'][k]} | {ecarts[k]} |")
    md += ["", f"Cellules district × jeu × mois en écart : {n_cells_err} sur {len(rows)}.", "",
           "## Valeurs aberrantes", "", "| Méthode | Seuil | Précision | Rappel | F1 |", "|---|---|---|---|---|",
           f"| Z modifié | {thr} | {out['precision']} | {out['rappel']} | {out['f1']} |",
           f"| Z classique | 3 | {classique['precision']} | {classique['rappel']} | {classique['f1']} |", "",
           "Balayage du seuil (Z modifié) :", "", "| Seuil | Précision | Rappel | F1 |", "|---|---|---|---|"]
    md += [f"| {s['seuil']} | {s['precision']} | {s['rappel']} | {s['f1']} |" for s in sweep]
    md += ["", f"Fausses alertes par élément : {dict(fp_by_elem)}", "",
           "## Violations logiques", "",
           f"Précision {viol['precision']}, rappel {viol['rappel']} ({viol['vrais_positifs']} détectées ; "
           f"dont {viol['dont_collaterales_aberrantes']} causées par une valeur aberrante).", "",
           "## Variations brusques (6e indicateur)", "",
           f"Rapport de niveau {var['seuil']} ; {var['ruptures_evaluables']} ruptures évaluables sur {var['ruptures_injectees']} injectées.", "",
           "| Référence | Précision | Rappel | F1 |", "|---|---|---|---|",
           f"| Ruptures, mois exact | {var['vs_ruptures']['precision']} | {var['vs_ruptures']['rappel']} | {var['vs_ruptures']['f1']} |",
           f"| Ruptures, à un mois près | {tol['precision']} | {tol['rappel']} | {tol['f1']} |",
           "",
           f"Alertes situées sur ou juste après une valeur aberrante : {var['alertes_expliquees_par_une_aberrante']}.", "",
           "## Classement des districts", "",
           f"Spearman facteur injecté / (1 - complétude des rapports) : {classement['spearman_facteur_vs_1_moins_completude_rapports']}  ",
           f"Spearman facteur injecté / (1 - ponctualité) : {classement['spearman_facteur_vs_1_moins_ponctualite']}  ",
           f"Spearman facteur injecté / (1 - complétude des valeurs) : {classement['spearman_facteur_vs_1_moins_completude_valeurs']}"]
    Path(f"results/evaluation_{name}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
