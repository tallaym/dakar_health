"""Contrôles structurels à la réception d'une extraction DHIS2 (avant tout chargement).

Une extraction qui échoue à l'un de ces contrôles est rejetée : rien n'est chargé et le rejet est
journalisé dans raw.load_runs. On ne calcule jamais d'indicateurs sur une extraction corrompue.
Les anomalies de qualité (valeurs manquantes, aberrantes…) ne sont PAS des erreurs ici : elles sont
mesurées plus loin par les indicateurs.
"""
import re
from collections import Counter
from datetime import datetime

PERIOD_RE = re.compile(r"^(\d{4})(0[1-9]|1[0-2])$")
NUMBER_RE = re.compile(r"^-?\d+(\.\d+)?$")

DV_FIELDS = ("dataElement", "period", "orgUnit", "categoryOptionCombo", "attributeOptionCombo", "value", "lastUpdated")
REG_FIELDS = ("dataSet", "period", "organisationUnit", "date", "completed")


def _period_window(start, end):
    return start.replace("-", ""), end.replace("-", "")


def _is_date(s):
    try:
        datetime.fromisoformat(str(s)[:19])
        return True
    except ValueError:
        return False


def check(ext, cfg):
    """Renvoie la liste des erreurs (vide si l'extraction est acceptée)."""
    errors = []
    src = cfg["source"]
    p_min, p_max = _period_window(src["start_period"], src["end_period"])

    # --- métadonnées ---------------------------------------------------------
    ous = {o["id"]: o for o in ext["organisationUnits"]}
    if not ext.get("root"):
        errors.append(f"racine {src['root_code']} introuvable dans DHIS2")
    found = {d.get("code") for d in ext["dataSets"]}
    missing = set(src["datasets"]) - found
    if missing:
        errors.append(f"jeux de données absents de DHIS2 : {sorted(missing)}")
    for o in ext["organisationUnits"]:
        if not o.get("code"):
            errors.append(f"unité d'organisation sans code : {o['id']}")
    for ds in ext["dataSets"]:
        if ds.get("periodType") != "Monthly":
            errors.append(f"{ds.get('code')} : périodicité {ds.get('periodType')} non gérée (Monthly attendu)")
        if ds.get("timelyDays") is None:
            errors.append(f"{ds.get('code')} : délai de ponctualité (timelyDays) absent")
    elements = {e["dataElement"]["id"] for ds in ext["dataSets"] for e in ds.get("dataSetElements", [])}
    ds_ids = {d["id"] for d in ext["dataSets"]}

    # --- valeurs ---------------------------------------------------------------
    def rows_check(rows, fields, label, key_fields, ou_field):
        n_err = Counter()
        keys = Counter()
        for r in rows:
            miss = [f for f in fields if r.get(f) in (None, "")]
            if miss:
                n_err[f"{label} : champ(s) manquant(s) {miss}"] += 1
                continue
            m = PERIOD_RE.match(str(r["period"]))
            if not m:
                n_err[f"{label} : période invalide (mensuelle AAAAMM attendue), ex. {r['period']}"] += 1
            elif not (p_min <= r["period"] <= p_max):
                n_err[f"{label} : période hors fenêtre {p_min}-{p_max}, ex. {r['period']}"] += 1
            if r[ou_field] not in ous:
                n_err[f"{label} : unité d'organisation inconnue, ex. {r[ou_field]}"] += 1
            keys[tuple(r.get(k) for k in key_fields)] += 1
        dup = sum(1 for c in keys.values() if c > 1)
        if dup:
            n_err[f"{label} : {dup} clé(s) en double {key_fields}"] += 1
        return n_err

    errs = rows_check(ext["dataValues"], DV_FIELDS, "valeurs",
                      ("dataElement", "period", "orgUnit", "categoryOptionCombo", "attributeOptionCombo"), "orgUnit")
    for r in ext["dataValues"]:
        if r.get("dataElement") not in elements:
            errs[f"valeurs : élément de données hors des jeux suivis, ex. {r.get('dataElement')}"] += 1
        if not r.get("deleted") and r.get("value") not in (None, "") and not NUMBER_RE.match(str(r["value"])):
            errs[f"valeurs : valeur non numérique, ex. {r['value']!r}"] += 1
        if r.get("lastUpdated") and not _is_date(r["lastUpdated"]):
            errs[f"valeurs : lastUpdated illisible, ex. {r['lastUpdated']}"] += 1

    errs += rows_check(ext["completeDataSetRegistrations"], REG_FIELDS, "complétude",
                       ("dataSet", "period", "organisationUnit", "attributeOptionCombo"), "organisationUnit")
    for r in ext["completeDataSetRegistrations"]:
        if r.get("dataSet") not in ds_ids:
            errs[f"complétude : jeu de données inconnu, ex. {r.get('dataSet')}"] += 1
        if r.get("date") and not _is_date(r["date"]):
            errs[f"complétude : date illisible, ex. {r['date']}"] += 1

    errors += [f"{msg} ({n} ligne(s))" for msg, n in errs.items()]
    return errors
