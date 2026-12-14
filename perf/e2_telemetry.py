"""Telemetrie operationnelle AVEUGLE (E2, G2 : --exp) (STR-097) : compte des parties terminees par bras, erreurs, debit, etat du pipeline.
Ne lit AUCUNE issue : chaque ligne .partial.jsonl n'est examinee que pour la presence de la cle "error" et pour sa graine (dedoublonnage).
Ecrit reports/e2_telemetrie/historique.jsonl (une ligne par controle) et reports/e2_telemetrie/ETAT.md. Ne touche ni ofsi/, ni le moteur, ni les bruts.
Usage : python perf/e2_telemetry.py [--note "texte"]"""
import json, pathlib, subprocess, sys, time, datetime, argparse
ROOT = pathlib.Path(__file__).resolve().parents[1]
# total REELLEMENT prevu par bras. E2 : plan + amendement A2 (rest = 87 graines, complement de triggered+check20). G2 : addendum 2 du pilote perception.
EXPS = {"e2": ("reports/e2", "reports/e2_telemetrie", "run_pipeline_e2.sh", {"ctrl": 360, "ctrl_asia": 60, "hold": 273, "hold_asia": 60, "sam": 273, "hold_rest": 87, "sam_rest": 87}),
        "g2": ("reports/perception_g2", "reports/perception_g2_telemetrie", "run_pipeline_g2.sh", {"ident_a1": 10, "ident_a2": 10, "g2_C": 270, "g2_A": 270}),
        "e4": ("reports/e4", "reports/e4_telemetrie", "run_pipeline_e4.sh", {"ident_1": 10, "ident_2": 10, "ctrl": 1080, "sam": 1080}),
    "e5": ("reports/e5", "reports/e5_telemetrie", "run_pipeline_e5.sh", {"ident_1": 10, "ident_2": 10, "ctrl": 1080, "pression": 1080}),
    "e6": ("reports/e6", "reports/e6_telemetrie", "run_pipeline_e6.sh", {"ident_complet_1": 10, "ident_complet_2": 10, "ident_sans_rupture_1": 10, "ident_sans_rupture_2": 10, "complet": 1080, "sans_rupture": 1080})}
E2 = OUT = PREVU = PIPE = None


def count(arm):
    p = E2 / f"{arm}.json.partial.jsonl"; seeds, err = set(), 0
    if p.exists():
        for l in p.read_text().splitlines():
            if not l.strip(): continue
            r = json.loads(l)
            if "error" in r: err += 1
            else: seeds.add(r["spec"]["_seed"])
    e = E2 / f"{arm}.json.errors.jsonl"; err_isolees = sum(1 for l in e.read_text().splitlines() if l.strip()) if e.exists() else 0
    return {"valides": len(seeds), "prevu": PREVU[arm], "erreurs_dans_partial": err, "erreurs_isolees_cumulees": err_isolees,
            "final_json": (E2 / f"{arm}.json").exists(), "partial_existe": p.exists()}


def main():
    global E2, OUT, PREVU, PIPE
    ap = argparse.ArgumentParser(); ap.add_argument("--note", default=""); ap.add_argument("--exp", default="e2", choices=sorted(EXPS)); a = ap.parse_args()
    d, o, PIPE, PREVU = EXPS[a.exp]; E2, OUT = ROOT / d, ROOT / o
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    running = subprocess.run(["pgrep", "-f", PIPE], capture_output=True).returncode == 0
    up = pathlib.Path("/proc/uptime").read_text().split()[0]
    row = {"utc": now.isoformat(), "pipeline_actif": running, "uptime_conteneur_s": int(float(up)), "verdict_existe": (E2 / "verdict.json").exists() or (E2 / "decision_g2.json").exists(),
           "bras": {k: count(k) for k in PREVU}, "note": a.note}
    OUT.mkdir(exist_ok=True); H = OUT / "historique.jsonl"
    hist = [json.loads(l) for l in H.read_text().splitlines() if l.strip()] if H.exists() else []
    tot = lambda r: sum(b["valides"] for b in r["bras"].values())
    prev = hist[-1] if hist else None
    if prev:
        dt = (now - datetime.datetime.fromisoformat(prev["utc"])).total_seconds() / 3600
        row["debit_parties_h_depuis_controle_precedent"] = round((tot(row) - tot(prev)) / dt, 1) if dt > 0 else None
    else: row["debit_parties_h_depuis_controle_precedent"] = None
    with H.open("a") as fh: fh.write(json.dumps(row) + "\n")
    L = [f"# Télémétrie {a.exp.upper()} (aveugle) — {now.isoformat()}", "",
         "Télémétrie opérationnelle seulement (STR-097) : aucune victoire, survie, récompense ni analyse intermédiaire. Généré par `perf/e2_telemetry.py`.", "",
         f"- Pipeline actif : **{'oui' if running else 'NON'}** ; uptime du conteneur : {int(float(up)) // 60} min ; verdict : {'produit' if row['verdict_existe'] else 'pas encore'}",
         f"- Débit depuis le contrôle précédent : {row['debit_parties_h_depuis_controle_precedent'] if row['debit_parties_h_depuis_controle_precedent'] is not None else 'n/d (premier relevé)'} parties/h",
         f"- Note : {a.note or '—'}", "", "| Bras | Valides / prévu | Erreurs isolées (cumul) | Erreurs dans le partiel | Terminé (.json final) |", "|---|---|---|---|---|"]
    for k, b in row["bras"].items():
        L.append(f"| {k} | {b['valides']} / {b['prevu']} | {b['erreurs_isolees_cumulees']} | {b['erreurs_dans_partial']} | {'oui' if b['final_json'] else 'non'} |")
    L += ["", f"Historique complet : `{o}/historique.jsonl`. Les erreurs isolées sont rejouées par la reprise (`eval_resume`) ; une graine n'est comptée qu'une fois."]
    (OUT / "ETAT.md").write_text("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
