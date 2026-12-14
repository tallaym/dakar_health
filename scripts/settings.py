"""Paramètres d'exécution : lit .env (s'il existe, sans écraser l'environnement) et ouvre
la connexion à l'entrepôt PostgreSQL."""
import os
import sys
import time
from pathlib import Path

import psycopg2


def load_env(path=Path(__file__).resolve().parent.parent / ".env"):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


load_env()


def warehouse(attempts=30):
    """Connexion à l'entrepôt, en attendant qu'il soit prêt (démarrage du conteneur : ~10 s)."""
    for i in range(attempts):
        try:
            return psycopg2.connect(host=os.getenv("PGHOST", "localhost"), port=os.getenv("PGPORT", "5433"),
                                    user=os.getenv("PGUSER"), password=os.getenv("PGPASSWORD"),
                                    dbname=os.getenv("PGDATABASE"))
        except psycopg2.OperationalError as e:
            if i == attempts - 1 or "authentication" in str(e) or "does not exist" in str(e):
                sys.exit(f"Entrepôt injoignable ({e}). Vérifier .env puis : docker compose up -d --wait")
            print("entrepôt pas encore prêt, nouvel essai dans 2 s…")
            time.sleep(2)
