"""Liste des formations (codes et noms) déduite de config/dakar.yml."""


def facilities(cfg):
    """Renvoie [(code, nom, nom_court, type CS/PS, code district)]."""
    out = []
    for d in cfg["districts"]:
        for kind, label in (("CS", "Centre de santé"), ("PS", "Poste de santé")):
            for i in range(1, d[kind.lower()] + 1):
                out.append((f"{d['code']}_{kind}{i:02d}", f"{d['name']} - {label} {i:02d}",
                            f"{d['name']} {kind}{i:02d}"[:50], kind, d["code"]))
    return out
