"""Synthèse des scénarios évalués : results/synthese.md (tableaux prêts pour le chapitre III)."""
import json
from pathlib import Path

R = Path("results")
rows = []
for f in sorted(R.glob("evaluation_scenario_*.json")):
    e = json.loads(f.read_text(encoding="utf-8"))
    c_path = R / f"comparaison_native_{e['scenario']}.json"
    c = json.loads(c_path.read_text(encoding="utf-8")) if c_path.exists() else None
    rows.append((e, c))
rows.sort(key=lambda r: r[0]["taux_anomalies"])

md = ["# Synthèse des scénarios", "", "## Exactitude des indicateurs déterministes", "",
      "| Scénario | Cellules en écart | Rapports manquants (calc./vérité) | Tardifs | Valeurs manquantes |",
      "|---|---|---|---|---|"]
for e, _ in rows:
    d = e["indicateurs_deterministes"]
    tc, tv = d["totaux_calcules"], d["totaux_verite"]
    md.append(f"| {e['scenario']} | {d['cellules_en_ecart']} / {d['cellules_district_jeu_mois']} | "
              f"{tc['rapports_manquants']} / {tv['rapports_manquants']} | {tc['rapports_tardifs']} / {tv['rapports_tardifs']} | "
              f"{tc['valeurs_manquantes']} / {tv['valeurs_manquantes']} |")
md += ["", "## Détection (précision / rappel / F1)", "",
       "| Scénario | Aberrantes Z modifié | Aberrantes Z classique | Violations logiques | Variations brusques (± 1 mois) |",
       "|---|---|---|---|---|"]
fmt = lambda m: f"{m['precision']} / {m['rappel']} / {m.get('f1')}"
for e, _ in rows:
    md.append(f"| {e['scenario']} | {fmt(e['valeurs_aberrantes_z_modifie'])} | {fmt(e['z_classique'])} | "
              f"{fmt(e['violations_logiques'])} | {fmt(e['variations_brusques']['vs_ruptures_tolerance_1_mois']) if 'variations_brusques' in e else '-'} |")
md += ["", "## Concordance avec DHIS2", "", "| Scénario | Violations : Jaccard / kappa | Valeurs atypiques : Jaccard / kappa |",
       "|---|---|---|"]
for e, c in rows:
    if c:
        v, o = c["violations"]["accord"], c["valeurs_atypiques"]["accord"]
        md.append(f"| {e['scenario']} | {v['jaccard']} / {v.get('kappa_cohen')} | {o['jaccard']} / {o.get('kappa_cohen')} |")
md += ["", "## Classement des districts (Spearman avec le facteur de qualité injecté)", "",
       "| Scénario | Complétude rapports | Ponctualité | Complétude valeurs |", "|---|---|---|---|"]
for e, _ in rows:
    k = e["classement_districts"]
    md.append(f"| {e['scenario']} | {k['spearman_facteur_vs_1_moins_completude_rapports']} | "
              f"{k['spearman_facteur_vs_1_moins_ponctualite']} | {k['spearman_facteur_vs_1_moins_completude_valeurs']} |")
idem = R / "idempotence.txt"
if idem.exists():
    md += ["", "## Idempotence (empreinte MD5 identique après une 2e exécution de dbt)", "", "```",
           idem.read_text(encoding="utf-8").strip(), "```"]
(R / "synthese.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("\n".join(md))
