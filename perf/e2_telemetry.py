"""Telemetrie operationnelle AVEUGLE d'E2 (STR-097) : compte des parties terminees par bras, erreurs, debit, etat du pipeline.
Ne lit AUCUNE issue : chaque ligne .partial.jsonl n'est examinee que pour la presence de la cle "error" et pour sa graine (dedoublonnage).
Ecrit reports/e2_telemetrie/historique.jsonl (une ligne par controle) et reports/e2_telemetrie/ETAT.md. Ne touche ni ofsi/, ni le moteur, ni les bruts.
Usage : python perf/e2_telemetry.py [--note "texte"]"""
import json, pathlib, subprocess, sys, time, datetime, argparse
ROOT = pathlib.Path(__file__).resolve().parents[1]; E2 = ROOT / "reports/e2"; OUT = ROOT / "reports/e2_telemetrie"
# total REELLEMENT prevu par bras (plan + amendement A2) ; rest = 87 graines (complement de triggered+check20, verifie le 2026-12-09)
PREVU = {"ctrl": 360, "ctrl_asia": 60, "hold": 273, "hold_asia": 60, "sam": 273, "hold_rest": 87, "sam_rest": 87}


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
    ap = argparse.ArgumentParser(); ap.add_argument("--note", default=""); a = ap.parse_args()
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    running = subprocess.run(["pgrep", "-f", "run_pipeline_e2.sh"], capture_output=True).returncode == 0
    up = pathlib.Path("/proc/uptime").read_text().split()[0]
    row = {"utc": now.isoformat(), "pipeline_actif": running, "uptime_conteneur_s": int(float(up)), "verdict_existe": (E2 / "verdict.json").exists(),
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
    L = [f"# Télémétrie E2 (aveugle) — {now.isoformat()}", "",
         "Télémétrie opérationnelle seulement (STR-097) : aucune victoire, survie, récompense ni analyse intermédiaire. Généré par `perf/e2_telemetry.py`.", "",
         f"- Pipeline actif : **{'oui' if running else 'NON'}** ; uptime du conteneur : {int(float(up)) // 60} min ; verdict : {'produit' if row['verdict_existe'] else 'pas encore'}",
         f"- Débit depuis le contrôle précédent : {row['debit_parties_h_depuis_controle_precedent'] if row['debit_parties_h_depuis_controle_precedent'] is not None else 'n/d (premier relevé)'} parties/h",
         f"- Note : {a.note or '—'}", "", "| Bras | Valides / prévu | Erreurs isolées (cumul) | Erreurs dans le partiel | Terminé (.json final) |", "|---|---|---|---|---|"]
    for k, b in row["bras"].items():
        L.append(f"| {k} | {b['valides']} / {b['prevu']} | {b['erreurs_isolees_cumulees']} | {b['erreurs_dans_partial']} | {'oui' if b['final_json'] else 'non'} |")
    L += ["", "Historique complet : `reports/e2_telemetrie/historique.jsonl`. Les erreurs isolées sont rejouées par la reprise (`eval_resume`) ; une graine n'est comptée qu'une fois."]
    (OUT / "ETAT.md").write_text("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
