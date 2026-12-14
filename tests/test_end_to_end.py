"""Test de bout en bout sans instance DHIS2 : simulation -> faux DHIS2 -> extraction et contrôles
-> entrepôt -> dbt (indicateurs et tests) -> évaluation et comparaison. Vérifie l'exactitude exacte
des indicateurs déterministes, l'idempotence et l'accord avec les contrôles « natifs » simulés."""
import json
import os
import shutil
import subprocess
import sys
import threading

import pytest

from conftest import ROOT, run_dbt
from mock_dhis2 import serve

PY = sys.executable


@pytest.fixture
def workdir(tmp_path):
    shutil.copytree(ROOT / "config", tmp_path / "config")
    for cmd in (["01_create_metadata.py", "--dry-run"], ["02_simulate_and_push.py", "--rate", "0.10", "--no-push"]):
        subprocess.run([PY, str(ROOT / "scripts" / cmd[0]), *cmd[1:]], cwd=tmp_path, check=True,
                       capture_output=True)
    return tmp_path


def test_full_pipeline_against_mock_dhis2(clean_db, workdir):
    conn, env = clean_db
    srv = serve(workdir / "data/metadata.json", workdir / "data/scenario_10", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    env = {**env, "DHIS2_URL": f"http://127.0.0.1:{srv.server_address[1]}", "DHIS2_USER": "test",
           "DHIS2_PASSWORD": "test", "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
    try:
        r = subprocess.run([PY, str(ROOT / "scripts/extract_load.py")], cwd=workdir, env=env,
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "contrôles à la réception : OK" in r.stdout
        res = run_dbt(env, "2024-01-01", "2025-12-01", workdir)
        assert res.returncode == 0, res.stdout[-3000:]

        def table_hash():
            return subprocess.run([PY, str(ROOT / "scripts/table_hash.py")], env=env, capture_output=True,
                                  text=True, check=True).stdout.strip()
        h1 = table_hash()
        assert run_dbt(env, "2024-01-01", "2025-12-01", workdir).returncode == 0
        assert table_hash() == h1, "dbt n'est pas idempotent"

        for script in ("evaluate.py", "compare_native.py"):
            r = subprocess.run([PY, str(ROOT / "scripts" / script), "--truth", "data/scenario_10"],
                               cwd=workdir, env=env, capture_output=True, text=True)
            assert r.returncode == 0, r.stdout + r.stderr
        ev = json.load(open(workdir / "results/evaluation_scenario_10.json", encoding="utf-8"))
        det = ev["indicateurs_deterministes"]
        assert det["cellules_en_ecart"] == 0
        assert det["totaux_calcules"] == det["totaux_verite"]
        assert ev["violations_logiques"]["precision"] == 1.0 and ev["violations_logiques"]["rappel"] == 1.0
        cmp_ = json.load(open(workdir / "results/comparaison_native_scenario_10.json", encoding="utf-8"))
        assert cmp_["violations"]["accord"]["jaccard"] == 1.0
    finally:
        srv.shutdown()
