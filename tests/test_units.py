"""Tests unitaires : identifiants, contrôles à la réception, simulation."""
import copy
import importlib
import re

import pytest
import yaml

from conftest import ROOT
from dhis2_client import stable_uid
from reception_checks import check

CFG = yaml.safe_load(open(ROOT / "config/pipeline.yml", encoding="utf-8"))


def test_stable_uid_is_valid_and_deterministic():
    uid = stable_uid("ou", "DK_PIKINE")
    assert re.fullmatch(r"[A-Za-z][A-Za-z0-9]{10}", uid)
    assert uid == stable_uid("ou", "DK_PIKINE")
    assert uid != stable_uid("ou", "DK_MBAO") and uid != stable_uid("de", "DK_PIKINE")


def extraction():
    """Petite extraction valide, au format de l'API DHIS2."""
    ou = [{"id": "ROOT0000001", "code": "DK", "level": 1},
          {"id": "DIST0000001", "code": "D1", "level": 2, "parent": {"id": "ROOT0000001"}},
          {"id": "FAC00000001", "code": "F1", "level": 3, "parent": {"id": "DIST0000001"}}]
    ds = [{"id": f"DS{i:09d}", "code": c, "periodType": "Monthly", "timelyDays": 15,
           "dataSetElements": [{"dataElement": {"id": "DE000000001", "code": "E1"}}],
           "organisationUnits": [{"id": "FAC00000001"}]} for i, c in enumerate(CFG["source"]["datasets"])]
    dv = [{"dataElement": "DE000000001", "period": "202401", "orgUnit": "FAC00000001",
           "categoryOptionCombo": "C", "attributeOptionCombo": "C", "value": "12",
           "lastUpdated": "2026-01-01T00:00:00.000"}]
    reg = [{"dataSet": ds[0]["id"], "period": "202401", "organisationUnit": "FAC00000001",
            "attributeOptionCombo": "C", "date": "2024-02-03", "completed": True}]
    return {"root": ou[0], "organisationUnits": ou, "dataSets": ds, "dataValues": dv,
            "completeDataSetRegistrations": reg}


def test_valid_extraction_is_accepted():
    assert check(extraction(), CFG) == []


@pytest.mark.parametrize("mutate, expected", [
    (lambda e: e["dataValues"].append(copy.deepcopy(e["dataValues"][0])), "en double"),
    (lambda e: e["dataValues"][0].update(period="2024W01"), "période invalide"),
    (lambda e: e["dataValues"][0].update(period="201901"), "hors fenêtre"),
    (lambda e: e["dataValues"][0].update(orgUnit="INCONNU0001"), "unité d'organisation inconnue"),
    (lambda e: e["dataValues"][0].update(value="douze"), "non numérique"),
    (lambda e: e["dataValues"][0].update(dataElement="AUTRE000001"), "hors des jeux suivis"),
    (lambda e: e["dataValues"][0].pop("period"), "champ(s) manquant(s)"),
    (lambda e: e["completeDataSetRegistrations"][0].update(date="pas une date"), "date illisible"),
    (lambda e: e.update(root=None), "introuvable"),
    (lambda e: e["dataSets"].pop(), "absents de DHIS2"),
])
def test_corrupted_extraction_is_rejected(mutate, expected):
    ext = extraction()
    mutate(ext)
    errors = check(ext, CFG)
    assert any(expected in e for e in errors), errors


def test_quality_anomalies_are_not_rejected():
    """Une valeur manquante ou aberrante n'est pas une erreur de structure : elle est mesurée plus loin."""
    ext = extraction()
    ext["dataValues"][0]["value"] = "99999"
    assert check(ext, CFG) == []


def simulate(rate):
    sim = importlib.import_module("02_simulate_and_push")
    cfg = yaml.safe_load(open(ROOT / "config/dakar.yml", encoding="utf-8"))
    return sim.simulate(cfg, rate), cfg


def test_simulation_is_reproducible():
    (a, _), (b, _) = simulate(0.10), simulate(0.10)
    assert a[0] == b[0] and a[1] == b[1] and a[2] == b[2]


def test_simulation_counts_are_consistent():
    (dv, regs, truth, meta), cfg = simulate(0.10)
    n_fac = sum(d["cs"] + d["ps"] for d in cfg["districts"])
    n_reports = n_fac * len(cfg["datasets"]) * cfg["simulation"]["n_months"]
    absents = sum(1 for t in truth if t[0] in ("rapport_manquant", "retention_prolongee"))
    assert len(regs) == n_reports - absents
    assert meta["truth_counts"]["valeur_aberrante"] > 0


def test_ruptures_do_not_change_other_anomalies():
    """Les ruptures (6e indicateur) utilisent un générateur séparé : sans elles, les autres
    anomalies sont strictement identiques."""
    (_, _, truth, _), cfg = simulate(0.10)
    cfg["simulation"]["share"]["rupture"] = 0
    sim = importlib.import_module("02_simulate_and_push")
    _, _, truth0, _ = sim.simulate(cfg, 0.10)
    others = sorted(t for t in truth if t[0] not in ("rupture_niveau", "violation_logique"))
    assert others == sorted(t for t in truth0 if t[0] != "violation_logique")
