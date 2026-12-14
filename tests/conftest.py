import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))


def _pg_params(db):
    return dict(host=os.getenv("PGHOST", "localhost"), port=os.getenv("PGPORT", "5433"),
                user=os.getenv("PGUSER", "entrepot"), password=os.getenv("PGPASSWORD", "entrepot"), dbname=db)


@pytest.fixture(scope="session")
def test_db():
    """Base PostgreSQL dédiée aux tests (entrepot_test), jamais celle du pipeline.
    Les tests qui en ont besoin sont ignorés si l'entrepôt n'est pas joignable."""
    import settings  # noqa: F401  (charge .env)
    import psycopg2
    name = "entrepot_test"
    try:
        admin = psycopg2.connect(**_pg_params(os.getenv("PGDATABASE", "entrepot")))
    except psycopg2.OperationalError as e:
        pytest.skip(f"entrepôt PostgreSQL injoignable : {e}")
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute("select 1 from pg_database where datname = %s", (name,))
        if not cur.fetchone():
            cur.execute(f"create database {name}")
    admin.close()
    conn = psycopg2.connect(**_pg_params(name))
    conn.autocommit = True
    env = {**os.environ, **{k.upper(): str(v) for k, v in
                            {"pghost": _pg_params(name)["host"], "pgport": _pg_params(name)["port"],
                             "pguser": _pg_params(name)["user"], "pgpassword": _pg_params(name)["password"],
                             "pgdatabase": name}.items()}}
    yield conn, env
    conn.close()


@pytest.fixture
def clean_db(test_db):
    """Base de test vidée avant chaque test qui l'utilise."""
    conn, env = test_db
    with conn.cursor() as cur:
        for s in ("raw", "staging", "intermediate", "indicateurs", "historique", "referentiel", "dbt"):
            cur.execute(f"drop schema if exists {s} cascade")
    return conn, env


def run_dbt(env, start, end, tmp_path):
    """dbt build sur la base de test, avec ses propres dossiers target/logs."""
    import json
    import subprocess
    vars_ = {"start_period": start, "end_period": end}
    cmd = ["dbt", "build", "--vars", json.dumps(vars_), "--target-path", str(tmp_path / "target"),
           "--log-path", str(tmp_path / "logs")]
    return subprocess.run(cmd, cwd=ROOT / "dbt", env={**env, "DBT_PROFILES_DIR": str(ROOT / "dbt")},
                          capture_output=True, text=True)
