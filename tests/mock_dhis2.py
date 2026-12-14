"""Faux serveur DHIS2 (lecture seule) pour les tests et la CI : sert, au format de l'API 2.41,
les métadonnées et données simulées d'un scénario, sans instance DHIS2 réelle.
Usage : python3 tests/mock_dhis2.py <metadata.json> <dossier_scenario> <port>"""
import csv
import json
import statistics
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from dhis2_client import stable_uid  # noqa: E402

DEFAULT_COC = "HllvX50cXC0"


def build(meta_path, scen):
    meta = json.load(open(meta_path, encoding="utf-8"))
    ous = {o["id"]: dict(o) for o in meta["organisationUnits"]}

    def path(o):
        p = []
        while o:
            p.insert(0, o["id"])
            o = ous.get((o.get("parent") or {}).get("id"))
        return "/" + "/".join(p)
    for o in ous.values():
        o["path"] = path(o)
        o["level"] = o["path"].count("/")
    values = [{"dataElement": stable_uid("de", r["data_element_code"]), "period": r["period"],
               "orgUnit": stable_uid("ou", r["org_unit_code"]), "categoryOptionCombo": DEFAULT_COC,
               "attributeOptionCombo": DEFAULT_COC, "value": r["value"], "storedBy": "test",
               "created": "2026-01-01T00:00:00.000", "lastUpdated": "2026-01-01T00:00:00.000", "deleted": False}
              for r in csv.DictReader(open(Path(scen) / "data_values.csv", encoding="utf-8"))]
    regs = [{"dataSet": stable_uid("ds", r["dataset_code"]), "period": r["period"],
             "organisationUnit": stable_uid("ou", r["org_unit_code"]), "attributeOptionCombo": DEFAULT_COC,
             "date": r["completed_date"], "completed": True, "storedBy": "test"}
            for r in csv.DictReader(open(Path(scen) / "complete_registrations.csv", encoding="utf-8"))]
    return meta, ous, values, regs


def make_handler(meta, ous, values, regs):
    des = {d["id"]: d for d in meta["dataElements"]}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, out, code=200):
            b = json.dumps(out).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            q = urllib.parse.parse_qs(u.query)
            r = u.path.replace("/api/", "")
            if r == "system/info":
                return self.send({"version": "2.41-mock"})
            if r == "organisationUnits":
                f = q["filter"][0]
                if f.startswith("code:eq:"):
                    return self.send({r: [o for o in ous.values() if o["code"] == f[8:]]})
                root = f.split(":")[-1]
                return self.send({r: [o for o in ous.values() if root in o["path"]]})
            if r == "dataSets":
                codes = q["filter"][0].split("[")[1].rstrip("]").split(",")
                return self.send({r: [{**d, "dataSetElements": [
                    {"dataElement": {"id": x["dataElement"]["id"], "code": des[x["dataElement"]["id"]]["code"],
                                     "name": des[x["dataElement"]["id"]]["name"]}} for x in d["dataSetElements"]]}
                    for d in meta["dataSets"] if d["code"] in codes]})
            if r == "validationRules":
                return self.send({r: [{"id": v["id"], "code": v["code"]} for v in meta["validationRules"]]})
            if r == "dataValueSets":
                vals = values
                if "lastUpdated" in q:
                    vals = [v for v in vals if v["lastUpdated"] >= q["lastUpdated"][0]]
                return self.send({"dataValues": vals})
            if r == "completeDataSetRegistrations":
                return self.send({r: regs})
            if r == "outlierDetection":
                ou, ds, thr = q["ou"][0], q["ds"][0], float(q["threshold"][0])
                dse = {x["dataElement"]["id"] for d in meta["dataSets"] if d["id"] == ds for x in d["dataSetElements"]}
                ser = {}
                for v in values:
                    if v["dataElement"] in dse and ou in ous[v["orgUnit"]]["path"]:
                        ser.setdefault((v["orgUnit"], v["dataElement"]), []).append(v)
                rows = []
                for vs in ser.values():
                    xs = [float(v["value"]) for v in vs]
                    med = statistics.median(xs)
                    mad = statistics.median([abs(x - med) for x in xs])
                    for v in vs:
                        if mad and abs(0.6745 * (float(v["value"]) - med) / mad) > thr:
                            rows.append({"de": v["dataElement"], "pe": v["period"], "ou": v["orgUnit"],
                                         "value": float(v["value"])})
                return self.send({"outlierValues": rows})
            self.send({"httpStatusCode": 404}, 404)

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            rules = {v["id"]: (v["leftSide"]["expression"][2:-1], v["rightSide"]["expression"][2:-1])
                     for v in meta["validationRules"]}
            vals = {(v["dataElement"], v["period"], v["orgUnit"]): float(v["value"]) for v in values}
            out = [{"validationRuleId": rid, "organisationUnitId": ou, "periodId": pe,
                    "leftSideValue": x, "rightSideValue": vals[(b, pe, ou)]}
                   for rid, (a, b) in rules.items() for (de, pe, ou), x in vals.items()
                   if de == a and body["ou"] in ous[ou]["path"] and (b, pe, ou) in vals and x > vals[(b, pe, ou)]]
            self.send(out)
    return H


def serve(meta_path, scen, port):
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(*build(meta_path, scen)))
    return srv


if __name__ == "__main__":
    serve(sys.argv[1], sys.argv[2], int(sys.argv[3])).serve_forever()
