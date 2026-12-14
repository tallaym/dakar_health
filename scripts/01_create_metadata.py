"""Étape 1 : crée dans DHIS2 la région médicale de Dakar et ses métadonnées.

- la région (nouvelle racine), les 12 districts sanitaires et leurs formations publiques
  (centres et postes de santé, effectifs de la carte sanitaire 2026) ;
- 6 éléments de données et 3 jeux de données mensuels, assignés à toutes les formations ;
- 2 règles de validation natives ;
- l'accès de l'utilisateur connecté à la région (saisie et consultation).

Les UID sont dérivés des codes : on peut relancer le script sans créer de doublons.

Usage :  python3 scripts/01_create_metadata.py [--dry-run]
"""
import argparse
import json
from pathlib import Path

from dhis2_client import Dhis2, load_config, stable_uid, summarize_import
from facilities import facilities


def ref(kind, code):
    return {"id": stable_uid(kind, code)}


def build_metadata(cfg):
    opening, reg = cfg["opening_date"], cfg["region"]
    ous = [{"id": stable_uid("ou", reg["code"]), "code": reg["code"], "name": reg["name"],
            "shortName": reg["short_name"], "openingDate": opening}]
    for d in cfg["districts"]:
        ous.append({"id": stable_uid("ou", d["code"]), "code": d["code"],
                    "name": f"District sanitaire {d['name']}", "shortName": f"DS {d['name']}",
                    "openingDate": opening, "parent": ref("ou", reg["code"])})
    facs = facilities(cfg)
    for code, name, short, _, dcode in facs:
        ous.append({"id": stable_uid("ou", code), "code": code, "name": name, "shortName": short,
                    "openingDate": opening, "parent": ref("ou", dcode)})

    des = [{"id": stable_uid("de", c), "code": c, "name": n, "shortName": n[:50],
            "valueType": "INTEGER_ZERO_OR_POSITIVE", "domainType": "AGGREGATE",
            "aggregationType": "SUM", "zeroIsSignificant": True}  # sinon DHIS2 ignore les zéros
           for c, n in cfg["data_elements"].items()]

    dss = []
    for c, ds in cfg["datasets"].items():
        dss.append({"id": stable_uid("ds", c), "code": c, "name": ds["name"], "shortName": ds["name"][:50],
                    "periodType": "Monthly", "timelyDays": cfg["timely_days"], "expiryDays": 0,
                    "openFuturePeriods": 0,
                    "dataSetElements": [{"dataElement": ref("de", e), "dataSet": ref("ds", c)}
                                        for e in ds["elements"]],
                    "organisationUnits": [ref("ou", f[0]) for f in facs],
                    "sharing": {"public": "rwrw----"}})

    def side(e):
        return {"expression": f"#{{{stable_uid('de', e)}}}", "description": e,
                "missingValueStrategy": "SKIP_IF_ANY_VALUE_MISSING"}

    vrs = [{"id": stable_uid("vr", v["code"]), "code": v["code"], "name": v["name"],
            "importance": "MEDIUM", "operator": "less_than_or_equal_to", "periodType": "Monthly",
            "leftSide": side(v["left"]), "rightSide": side(v["right"]), "organisationUnitLevels": [3]}
           for v in cfg["validation_rules"]]

    return {"organisationUnits": ous, "dataElements": des, "dataSets": dss, "validationRules": vrs}


def grant_user_scope(api, root_uid):
    me = api.get("me", fields="id,username,organisationUnits[id],dataViewOrganisationUnits[id]")
    for coll in ("organisationUnits", "dataViewOrganisationUnits"):
        if root_uid in {o["id"] for o in me.get(coll, [])}:
            print(f"utilisateur {me['username']} : Dakar déjà dans {coll}")
        else:
            r = api.request("POST", f"users/{me['id']}/{coll}/{root_uid}", ok_codes=(200, 201, 204, 403))
            if r.get("httpStatusCode") == 403:
                # DHIS2 refuse d'attribuer une racine hors du périmètre actuel de l'utilisateur
                print(f"Dakar n'a pas pu être ajouté à {coll} par l'API : voir le README (commande SQL).")
            else:
                print(f"utilisateur {me['username']} : Dakar ajouté à {coll}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/dakar.yml")
    ap.add_argument("--dry-run", action="store_true", help="écrit le JSON sans rien envoyer")
    args = ap.parse_args()

    cfg = load_config(args.config)
    meta = build_metadata(cfg)
    for k, v in meta.items():
        print(f"{k} : {len(v)}")
    out = Path("data/metadata.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"JSON écrit dans {out}")
    if args.dry_run:
        return

    api = Dhis2()
    print(f"DHIS2 {api.get('system/info').get('version')} sur {api.url}")
    rep = api.post("metadata", meta, importStrategy="CREATE_AND_UPDATE", atomicMode="ALL")
    if not summarize_import(rep, "import des métadonnées"):
        raise SystemExit("Import refusé : rien n'a été créé. Copiez-moi les erreurs ci-dessus.")
    root = stable_uid("ou", cfg["region"]["code"])
    grant_user_scope(api, root)
    n = len(api.get_all("organisationUnits", filter=f"path:like:{root}", fields="id"))
    print(f"vérification : {n} unités d'organisation dans la région de Dakar")
    print("Déconnectez-vous puis reconnectez-vous dans DHIS2 pour voir Dakar dans l'arbre.")


if __name__ == "__main__":
    main()
