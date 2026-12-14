"""Étapes 1 à 3 du job : extraction par l'API DHIS2, contrôles à la réception, chargement brut.

- Métadonnées (hiérarchie, jeux de données, éléments, assignations) : extraites en entier à chaque
  exécution (petit volume).
- Valeurs (dataValueSets) : extraction complète la première fois, puis incrémentale (lastUpdated
  depuis la dernière exécution réussie, avec les valeurs supprimées : includeDeleted).
- Enregistrements de complétude : extraits en entier à chaque exécution, car DHIS2 n'expose pas
  les enregistrements supprimés (une « dé-complétion » serait invisible en incrémental).

Chaque exécution reçoit un identifiant (run_id) et une date, conservés avec les données brutes dans
le schéma raw (ajout seulement, rien n'est écrasé). L'extraction brute est aussi gardée en JSON dans
data/extractions/<run_id>/ pour la traçabilité.

Usage : python3 scripts/extract_load.py [--full]
"""
import argparse
import gzip
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import calendar
import psycopg2
import psycopg2.extras
import yaml

from settings import warehouse  # charge aussi .env
from dhis2_client import Dhis2
from reception_checks import check

DDL = """
create schema if not exists raw;
create table if not exists raw.load_runs (
    run_id text primary key, started_at timestamptz not null, finished_at timestamptz,
    mode text, since timestamptz, status text, n_values int, n_registrations int,
    dhis2_url text, dhis2_version text, message text);
create table if not exists raw.org_units (
    run_id text, uid text, code text, name text, level int, parent_uid text, path text,
    opening_date date, closed_date date);
create table if not exists raw.datasets (
    run_id text, uid text, code text, name text, period_type text, timely_days int);
create table if not exists raw.dataset_elements (
    run_id text, dataset_uid text, data_element_uid text, data_element_code text, data_element_name text);
create table if not exists raw.dataset_org_units (run_id text, dataset_uid text, org_unit_uid text);
create table if not exists raw.data_values (
    run_id text, data_element text, period text, org_unit text, category_option_combo text,
    attribute_option_combo text, value text, stored_by text, created timestamptz,
    last_updated timestamptz, deleted boolean, loaded_at timestamptz default now());
create table if not exists raw.complete_registrations (
    run_id text, dataset text, period text, org_unit text, attribute_option_combo text,
    completed_date timestamptz, completed boolean, stored_by text, last_updated timestamptz,
    loaded_at timestamptz default now());
"""


def window(src):
    y1, m1 = map(int, src["end_period"].split("-"))
    return f"{src['start_period']}-01", f"{src['end_period']}-{calendar.monthrange(y1, m1)[1]:02d}"


def extract(api, cfg, since):
    src = cfg["source"]
    start, end = window(src)
    roots = api.get_all("organisationUnits", filter=f"code:eq:{src['root_code']}", fields="id,code,name")
    ext = {"root": roots[0] if roots else None}
    if not roots:
        return {**ext, "organisationUnits": [], "dataSets": [], "dataValues": [],
                "completeDataSetRegistrations": []}
    root = roots[0]["id"]
    ext["organisationUnits"] = api.get_all(
        "organisationUnits", filter=f"path:like:{root}",
        fields="id,code,name,level,parent[id],path,openingDate,closedDate")
    codes = ",".join(src["datasets"])
    ext["dataSets"] = api.get_all(
        "dataSets", filter=f"code:in:[{codes}]",
        fields="id,code,name,periodType,timelyDays,dataSetElements[dataElement[id,code,name]],organisationUnits[id]")
    ds_ids = [d["id"] for d in ext["dataSets"]]
    q = dict(dataSet=ds_ids, orgUnit=root, children="true", startDate=start, endDate=end)
    if not ds_ids:
        ext["dataValues"], ext["completeDataSetRegistrations"] = [], []
        return ext
    dv_q = dict(q, includeDeleted="true")
    if since:
        dv_q["lastUpdated"] = since.strftime("%Y-%m-%dT%H:%M:%S")
    ext["dataValues"] = api.get("dataValueSets", **dv_q).get("dataValues", [])
    ext["completeDataSetRegistrations"] = api.get("completeDataSetRegistrations", **q).get(
        "completeDataSetRegistrations", [])
    return ext


def ts(s):
    return s if s else None


def load(cur, run_id, ext):
    ev = psycopg2.extras.execute_values
    ev(cur, "insert into raw.org_units values %s",
       [(run_id, o["id"], o.get("code"), o.get("name"), o.get("level"), (o.get("parent") or {}).get("id"),
         o.get("path"), ts(o.get("openingDate")), ts(o.get("closedDate"))) for o in ext["organisationUnits"]])
    ev(cur, "insert into raw.datasets values %s",
       [(run_id, d["id"], d.get("code"), d.get("name"), d.get("periodType"), d.get("timelyDays"))
        for d in ext["dataSets"]])
    ev(cur, "insert into raw.dataset_elements values %s",
       [(run_id, d["id"], e["dataElement"]["id"], e["dataElement"].get("code"), e["dataElement"].get("name"))
        for d in ext["dataSets"] for e in d.get("dataSetElements", [])])
    ev(cur, "insert into raw.dataset_org_units values %s",
       [(run_id, d["id"], o["id"]) for d in ext["dataSets"] for o in d.get("organisationUnits", [])])
    if ext["dataValues"]:
        ev(cur, """insert into raw.data_values (run_id, data_element, period, org_unit, category_option_combo,
                   attribute_option_combo, value, stored_by, created, last_updated, deleted) values %s""",
           [(run_id, v["dataElement"], v["period"], v["orgUnit"], v["categoryOptionCombo"],
             v["attributeOptionCombo"], v.get("value"), v.get("storedBy"), ts(v.get("created")),
             ts(v.get("lastUpdated")), bool(v.get("deleted", False))) for v in ext["dataValues"]],
           page_size=5000)
    if ext["completeDataSetRegistrations"]:
        ev(cur, """insert into raw.complete_registrations (run_id, dataset, period, org_unit,
                   attribute_option_combo, completed_date, completed, stored_by, last_updated) values %s""",
           [(run_id, r["dataSet"], r["period"], r["organisationUnit"], r.get("attributeOptionCombo"),
             ts(r.get("date")), bool(r.get("completed", True)), r.get("storedBy"), ts(r.get("lastUpdated")))
            for r in ext["completeDataSetRegistrations"]], page_size=5000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/pipeline.yml")
    ap.add_argument("--full", action="store_true", help="forcer une extraction complète des valeurs")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.config, encoding="utf-8"))

    started = datetime.now(timezone.utc)
    run_id = started.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    conn = warehouse()
    with conn, conn.cursor() as cur:
        cur.execute(DDL)
        cur.execute("select max(started_at) from raw.load_runs where status = 'ok'")
        last_ok = cur.fetchone()[0]
    since = None
    if last_ok and not args.full:
        since = last_ok - timedelta(minutes=cfg["source"]["incremental_overlap_minutes"])
    mode = "incremental" if since else "full"

    api = Dhis2()
    version = api.get("system/info").get("version")
    print(f"exécution {run_id} : extraction {mode}" + (f" depuis {since:%Y-%m-%d %H:%M} UTC" if since else ""))
    ext = extract(api, cfg, since)
    out = Path("data/extractions") / run_id
    out.mkdir(parents=True, exist_ok=True)
    with gzip.open(out / "extraction.json.gz", "wt", encoding="utf-8") as f:
        json.dump(ext, f, ensure_ascii=False)
    n_dv, n_reg = len(ext["dataValues"]), len(ext["completeDataSetRegistrations"])
    print(f"extrait : {len(ext['organisationUnits'])} unités, {len(ext['dataSets'])} jeux, "
          f"{n_dv} valeurs, {n_reg} enregistrements de complétude")

    errors = check(ext, cfg)
    run_row = (run_id, started, mode, since, n_dv, n_reg, api.url, version)
    with conn, conn.cursor() as cur:
        if errors:
            msg = "\n".join(errors)
            cur.execute("""insert into raw.load_runs (run_id, started_at, finished_at, mode, since, status,
                           n_values, n_registrations, dhis2_url, dhis2_version, message)
                           values (%s,%s,now(),%s,%s,'rejected',%s,%s,%s,%s,%s)""", (*run_row, msg))
        else:
            load(cur, run_id, ext)
            cur.execute("""insert into raw.load_runs (run_id, started_at, finished_at, mode, since, status,
                           n_values, n_registrations, dhis2_url, dhis2_version, message)
                           values (%s,%s,now(),%s,%s,'ok',%s,%s,%s,%s,null)""", run_row)
    conn.close()
    if errors:  # on sort seulement ici, une fois le rejet enregistré et validé
        print("EXTRACTION REJETÉE, rien n'a été chargé :\n - " + "\n - ".join(errors))
        sys.exit(2)
    print(f"contrôles à la réception : OK ; chargé dans raw (run_id {run_id})")


if __name__ == "__main__":
    main()
