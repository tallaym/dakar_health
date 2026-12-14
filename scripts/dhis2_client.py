"""Client minimal de l'API Web DHIS2 (bibliothèque standard uniquement).

Paramètres lus dans l'environnement : DHIS2_URL (défaut http://localhost:8080), DHIS2_USER,
DHIS2_PASSWORD. Aucun identifiant n'est écrit dans le code.
"""
import base64
import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

import yaml

UID_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def stable_uid(kind, code):
    """UID DHIS2 valide (11 caractères, commence par une lettre) dérivé du code.
    Le même code donne toujours le même UID : les scripts sont rejouables sans doublons."""
    n = int(hashlib.sha1(f"dhis2-dakar:{kind}:{code}".encode()).hexdigest(), 16)
    out = [UID_CHARS[n % 52]]
    n //= 52
    for _ in range(10):
        out.append(UID_CHARS[n % 62])
        n //= 62
    return "".join(out)


def load_config(path="config/dakar.yml"):
    return yaml.safe_load(open(path, encoding="utf-8"))


class Dhis2:
    def __init__(self):
        self.url = os.getenv("DHIS2_URL", "http://localhost:8080").rstrip("/")
        user, pwd = os.getenv("DHIS2_USER"), os.getenv("DHIS2_PASSWORD")
        if not user or not pwd:
            sys.exit("Définir DHIS2_USER et DHIS2_PASSWORD (voir .env.example).")
        self.auth = "Basic " + base64.b64encode(f"{user}:{pwd}".encode()).decode()

    def request(self, method, path, params=None, body=None, ok_codes=(200, 201, 204)):
        url = f"{self.url}/api/{path.lstrip('/')}"
        if params:
            url += "?" + urllib.parse.urlencode(params, doseq=True)
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Authorization", self.auth)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                raw = r.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            raw = e.read()
            if e.code in ok_codes:
                try:
                    payload = json.loads(raw) if raw else {}
                except ValueError:
                    payload = {}
                if isinstance(payload, dict):
                    payload.setdefault("httpStatusCode", e.code)
                return payload
            try:
                payload = json.loads(raw)
            except ValueError:
                payload = raw.decode(errors="replace")[:2000]
            # 409 : DHIS2 renvoie un rapport d'import avec des conflits, on le rend à l'appelant
            if e.code == 409 and isinstance(payload, dict):
                return payload
            sys.exit(f"Erreur HTTP {e.code} sur {method} {url}\n{json.dumps(payload, indent=2, ensure_ascii=False)[:3000]}")
        except urllib.error.URLError as e:
            sys.exit(f"DHIS2 injoignable à {self.url} ({e.reason}). L'instance est-elle démarrée ?")

    def get(self, path, **params):
        return self.request("GET", path, params)

    def post(self, path, body, **params):
        return self.request("POST", path, params, body)

    def get_all(self, resource, **params):
        """Liste complète d'une ressource de métadonnées (sans pagination)."""
        params.setdefault("paging", "false")
        return self.get(resource, **params).get(resource, [])


def summarize_import(report, label):
    """Affiche un résumé lisible d'un rapport d'import DHIS2 et renvoie True si tout est OK."""
    r = report.get("response", report)
    status = r.get("status") or report.get("status")
    stats = r.get("stats") or r.get("importCount") or {}
    print(f"{label} : statut {status}, {json.dumps(stats, ensure_ascii=False)}")
    conflicts = r.get("conflicts") or []
    for c in conflicts[:15]:
        print("   conflit :", c.get("value") or c)
    if len(conflicts) > 15:
        print(f"   … {len(conflicts) - 15} autres conflits")
    errs = []
    for tr in r.get("typeReports", []) or []:
        for o in tr.get("objectReports", []) or []:
            errs += [e.get("message") for e in o.get("errorReports", [])]
    for m in errs[:15]:
        print("   erreur :", m)
    return status in ("OK", "SUCCESS") and not conflicts and not errs
