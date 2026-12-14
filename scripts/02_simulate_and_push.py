"""Étape 2 : simule 24 mois de rapportage pour les formations de Dakar, injecte des anomalies,
garde la vérité terrain, puis envoie les données dans DHIS2.

Fichiers écrits dans data/scenario_<taux>/ :
  data_values.csv, complete_registrations.csv  (ce qui est envoyé à DHIS2)
  truth_anomalies.csv                          (vérité terrain, jamais envoyée)
  meta.json                                    (paramètres, facteurs de qualité, décomptes)

Anomalies (taux du scénario modulé par un facteur de qualité propre à chaque district) :
rapport manquant, rapport tardif, rétention prolongée (2-3 mois sans rapport dans un district),
valeur manquante, valeur aberrante (x4 à x8), violation logique (Penta 3 > Penta 1, CPN 4 > CPN 1),
rupture de niveau (série multipliée par 0,25-0,45 ou 2-3 à partir d'un mois donné).

Usage :
  python3 scripts/02_simulate_and_push.py --rate 0.10 --no-push   # simulation seule
  python3 scripts/02_simulate_and_push.py --rate 0.10 --replace   # simulation + envoi
--replace efface d'abord les données Dakar déjà présentes sur la période (pour changer de scénario).
"""
import argparse
import calendar
import csv
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from dhis2_client import Dhis2, load_config, stable_uid, summarize_import
from facilities import facilities

CHUNK = 2000


def periods_of(sim):
    y0, m0 = map(int, sim["start_period"].split("-"))
    out = []
    for k in range(sim["n_months"]):
        y, m = y0 + (m0 - 1 + k) // 12, (m0 - 1 + k) % 12 + 1
        out.append((f"{y}{m:02d}", y, m))
    return out


def month_end(y, m):
    return date(y, m, calendar.monthrange(y, m)[1])


def simulate(cfg, rate):
    sim, sh = cfg["simulation"], cfg["simulation"]["share"]
    rng = np.random.default_rng(sim["seed"])
    facs = facilities(cfg)
    dcodes = [d["code"] for d in cfg["districts"]]
    factor = dict(zip(dcodes, np.round(rng.uniform(0.5, 1.5, len(dcodes)), 3)))
    periods = periods_of(sim)
    ds_elems = {c: ds["elements"] for c, ds in cfg["datasets"].items()}
    timely = cfg["timely_days"]

    truth = []
    district_of = {f[0]: f[4] for f in facs}
    ds_of = {e: c for c, elems in ds_elems.items() for e in elems}

    def add(kind, f, ds, e, p, cause="injectee"):
        truth.append((kind, f, district_of[f], ds, e or "", p, cause))

    # valeurs de base, parfaites
    values = {}
    for fcode, _, _, kind, _ in facs:
        mult = sim["cs_multiplier"] if kind == "CS" else 1
        base = {e: rng.lognormal(np.log(lv * mult), 0.4) for e, lv in sim["levels"].items()}
        phase = rng.uniform(0, 2 * np.pi)
        for p, _, m in periods:
            season = 1 + 0.10 * np.sin(2 * np.pi * m / 12 + phase)
            for e in sim["levels"]:
                values[(fcode, e, p)] = int(rng.poisson(base[e] * season))
            for e, c in sim["conditional"].items():
                values[(fcode, e, p)] = int(rng.binomial(values[(fcode, c["parent"], p)], c["p"]))


    # ruptures de niveau (6e indicateur, variations brusques) : à partir d'un mois t0, la série
    # d'une formation est multipliée par 0,25-0,45 ou par 2-3 (ex. changement d'outil de collecte).
    # Générateur aléatoire séparé : les autres anomalies restent identiques à la version sans ruptures.
    rng_r = np.random.default_rng(sim["seed"] + 1)
    n_p = len(periods)
    for fcode, *_, d in facs:
        for e in sim["levels"]:
            if rng_r.random() < rate * sh.get("rupture", 0) * factor[d]:
                t0 = int(rng_r.integers(6, n_p - 5))
                k = rng_r.uniform(0.25, 0.45) if rng_r.random() < 0.5 else rng_r.uniform(2, 3)
                for p, _, _ in periods[t0:]:
                    values[(fcode, e, p)] = int(round(values[(fcode, e, p)] * k))
                add("rupture_niveau", fcode, ds_of[e], e, periods[t0][0])
                for child, c in sim["conditional"].items():
                    if c["parent"] == e:
                        for p, _, _ in periods[t0:]:
                            values[(fcode, child, p)] = int(rng_r.binomial(values[(fcode, e, p)], c["p"]))
                        add("rupture_niveau", fcode, ds_of[child], child, periods[t0][0], "induite")

    # rétention prolongée : un district cesse de transmettre 2 ou 3 mois
    retention = {}
    for d in dcodes:
        if rng.random() < min(1.0, sh["retention"] * rate * factor[d]):
            n = int(rng.integers(2, 4))
            s = int(rng.integers(0, len(periods) - n + 1))
            retention[d] = set(range(s, s + n))

    status, regs = {}, []
    for fcode, *_ , d in facs:
        f = factor[d]
        for ds in ds_elems:
            for t, (p, y, m) in enumerate(periods):
                if t in retention.get(d, ()):
                    status[(fcode, ds, p)] = "absent"
                    add("retention_prolongee", fcode, ds, None, p)
                    continue
                u, pm, pl = rng.random(), rate * sh["missing_report"] * f, rate * sh["late_report"] * f
                end = month_end(y, m)
                if u < pm:
                    status[(fcode, ds, p)] = "absent"
                    add("rapport_manquant", fcode, ds, None, p)
                    continue
                if u < pm + pl:
                    add("rapport_tardif", fcode, ds, None, p)
                    done = end + timedelta(days=timely + int(rng.integers(1, 31)))
                else:
                    done = end + timedelta(days=int(rng.integers(1, timely + 1)))
                status[(fcode, ds, p)] = "recu"
                regs.append((ds, p, fcode, done.isoformat()))

    rules = [(r["left"], r["right"]) for r in cfg["validation_rules"]]
    outliers, injected = set(), set()
    for fcode, *_, d in facs:
        f = factor[d]
        for ds, elems in ds_elems.items():
            for p, _, _ in periods:
                if status[(fcode, ds, p)] == "absent":
                    for e in elems:
                        values.pop((fcode, e, p), None)
                    continue
                for e in elems:
                    u = rng.random()
                    a, b = rate * sh["missing_value"] * f, rate * sh["outlier"] * f
                    if u < a:
                        values.pop((fcode, e, p))
                        add("valeur_manquante", fcode, ds, e, p)
                    elif u < a + b:
                        values[(fcode, e, p)] = int(round(values[(fcode, e, p)] * rng.uniform(4, 8))) + 20
                        outliers.add((fcode, e, p))
                        add("valeur_aberrante", fcode, ds, e, p)
                for x, y in rules:
                    kx, ky = (fcode, x, p), (fcode, y, p)
                    if x in elems and kx in values and ky in values and kx not in outliers \
                            and ky not in outliers and rng.random() < rate * sh["violation"] * f:
                        values[kx] = int(values[ky] * rng.uniform(1.3, 1.8)) + 3
                        injected.add(kx)
    # vérité des violations recalculée sur les données finales
    for fcode, *_ in facs:
        for ds, elems in ds_elems.items():
            for p, _, _ in periods:
                for x, y in rules:
                    kx, ky = (fcode, x, p), (fcode, y, p)
                    if x in elems and kx in values and ky in values and values[kx] > values[ky]:
                        add("violation_logique", fcode, ds, x, p,
                            "injectee" if kx in injected else "collaterale_aberrante")

    dv = [(e, p, fc, v) for (fc, e, p), v in values.items()]
    meta = {"rate": rate, "seed": sim["seed"], "n_facilities": len(facs), "n_months": len(periods),
            "district_factor": {k: float(v) for k, v in factor.items()},
            "retention_months": {d: sorted(periods[t][0] for t in ts) for d, ts in retention.items()},
            "n_values": len(dv), "n_registrations": len(regs),
            "truth_counts": dict(Counter(t[0] for t in truth))}
    return dv, regs, truth, meta


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def post_chunks(api, path, key, rows, label, **params):
    ok = True
    for i in range(0, len(rows), CHUNK):
        part = rows[i:i + CHUNK]
        ok &= summarize_import(api.post(path, {key: part}, **params), f"{label} {i + 1}-{i + len(part)}")
    return ok


def push(cfg, dv, regs, replace):
    sim = cfg["simulation"]
    per = periods_of(sim)
    start = f"{per[0][1]}-{per[0][2]:02d}-01"
    end = month_end(per[-1][1], per[-1][2]).isoformat()
    root = stable_uid("ou", cfg["region"]["code"])
    ds_uids = [stable_uid("ds", c) for c in cfg["datasets"]]
    api = Dhis2()
    if replace:
        q = dict(dataSet=ds_uids, orgUnit=root, children="true", startDate=start, endDate=end)
        old = api.get("dataValueSets", **q).get("dataValues", [])
        print(f"valeurs déjà présentes : {len(old)}")
        if old:
            keep = ("dataElement", "period", "orgUnit", "categoryOptionCombo", "attributeOptionCombo", "value")
            post_chunks(api, "dataValueSets", "dataValues", [{k: v[k] for k in keep if k in v} for v in old],
                        "suppression valeurs", importStrategy="DELETE")
        old = api.get("completeDataSetRegistrations", **q).get("completeDataSetRegistrations", [])
        print(f"rapports complétés déjà présents : {len(old)}")
        if old:
            post_chunks(api, "completeDataSetRegistrations", "completeDataSetRegistrations", old,
                        "suppression complétude", importStrategy="DELETE")

    vals = [{"dataElement": stable_uid("de", e), "period": p, "orgUnit": stable_uid("ou", f), "value": str(v)}
            for e, p, f, v in dv]
    print(f"envoi de {len(vals)} valeurs ({start} -> {end})")
    ok = post_chunks(api, "dataValueSets", "dataValues", vals, "valeurs", importStrategy="CREATE_AND_UPDATE")
    cdsr = [{"dataSet": stable_uid("ds", ds), "period": p, "organisationUnit": stable_uid("ou", f),
             "date": d, "completed": True} for ds, p, f, d in regs]
    print(f"envoi de {len(cdsr)} rapports complétés (avec leur date simulée)")
    ok &= post_chunks(api, "completeDataSetRegistrations", "completeDataSetRegistrations", cdsr,
                      "complétude", importStrategy="CREATE_AND_UPDATE")
    print("envoi terminé" if ok else "envoi terminé AVEC des conflits : copiez-moi les lignes ci-dessus")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, required=True, help="taux d'anomalies, ex. 0.10")
    ap.add_argument("--config", default="config/dakar.yml")
    ap.add_argument("--no-push", action="store_true", help="simulation seule, rien n'est envoyé")
    ap.add_argument("--replace", action="store_true", help="efface d'abord les données Dakar existantes")
    args = ap.parse_args()

    cfg = load_config(args.config)
    dv, regs, truth, meta = simulate(cfg, args.rate)
    out = Path(f"data/scenario_{int(round(args.rate * 100))}")
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "data_values.csv", ["data_element_code", "period", "org_unit_code", "value"], dv)
    write_csv(out / "complete_registrations.csv", ["dataset_code", "period", "org_unit_code", "completed_date"], regs)
    write_csv(out / "truth_anomalies.csv",
              ["kind", "org_unit_code", "district_code", "dataset_code", "data_element_code", "period", "cause"], truth)
    json.dump(meta, open(out / "meta.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(json.dumps({k: meta[k] for k in ("n_values", "n_registrations", "truth_counts")}, indent=2, ensure_ascii=False))
    print(f"fichiers écrits dans {out}/")
    if not args.no_push:
        push(cfg, dv, regs, args.replace)


if __name__ == "__main__":
    main()
