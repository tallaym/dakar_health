"""Variables dbt tirées de config/pipeline.yml (une seule source pour les paramètres)."""
import json
from pathlib import Path

import yaml

c = yaml.safe_load(open(Path(__file__).resolve().parent.parent / "config/pipeline.yml", encoding="utf-8"))
s, h, q = c["source"], c["hierarchy"], c["quality"]
print(json.dumps({"start_period": s["start_period"] + "-01", "end_period": s["end_period"] + "-01",
                  "district_level": h["district_level"], "facility_level": h["facility_level"],
                  "outlier_threshold": q["outlier_threshold"], "min_history": q["min_history"],
                  "sudden_change_ratio": q["sudden_change_ratio"],
                  "sudden_change_min_base": q["sudden_change_min_base"]}))
