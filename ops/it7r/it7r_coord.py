#!/usr/bin/env python3
"""Collecte it7 avec le professeur retenu par P1 (reserve 0,30). Recette = celle de distributed/campaigns/dagger_it7.json, sauf preset, version, identifiants.
  valid          : 2 graines DEJA collectees avec l'ancien professeur, rejouees avec le nouveau : memes etats (beta 0 : l'eleve conduit), etiquettes vraies -> verite pour relabel_reserve.py
  topup N        : jusqu'a N nouvelles taches (graines 1501+), 8 pretes au plus. Meme garde de stockage que la campagne automatique : rien n'est soumis si quota >= 80 % ou disque du serveur < 19 Go.
  status
Jeton : OPEN_SI_ADMIN_TOKEN, jamais affiche."""
import sys, os, json, pathlib, subprocess, urllib.request, collections, shutil
ROOT = pathlib.Path(__file__).resolve().parents[2]; URL = "https://ofsi.57.128.183.60.sslip.io"; REL = pathlib.Path("/home/user/ofsi-worker/release/distributed/cli/ofsi_dist.py")
CAMP = pathlib.Path("/home/user/ofsi-worker/coord-it7/distributed/campaigns/dagger_it7.json"); VERSION = "d5ff06474160"; SEED0, CAP = 1501, 1800


def get(p): return json.load(urllib.request.urlopen(urllib.request.Request(URL + p, headers={"Authorization": "Bearer " + os.environ["OPEN_SI_ADMIN_TOKEN"]}), timeout=120))


def task(seed, name, prio):
    t = json.loads(json.dumps(json.loads(CAMP.read_text())["recipe"]).replace("sam_pression_complet", "sam_pression_reserve30").replace("data/dagger_e2na_it7_s{seed}", f"data/{name}_s{seed}").replace("dagger_it7_s{seed}", f"{name}_s{seed}").replace("{seed}", str(seed)))
    t.update(version=VERSION, priority=prio); return t


def submit(ts, exp, title, prio):
    f = pathlib.Path("/home/user/ofsi-worker/s1/it7r.submit.json"); f.write_text(json.dumps({"experiment": {"id": exp, "title": title, "priority": prio}, "tasks": ts}))
    r = subprocess.run([sys.executable, str(REL), "submit", str(f)], env=dict(os.environ, OFSI_COORD_URL=URL, OFSI_COORD_TOKEN=os.environ["OPEN_SI_ADMIN_TOKEN"]), capture_output=True, text=True); print((r.stdout + r.stderr)[-600:]); return r.returncode


def main():
    c = sys.argv[1]
    if c == "valid": return submit([task(s, "it7r_valid", 60) for s in (1201, 1350)], "it7r_validation", "it7r : etiquettes vraies du professeur a reserve 0,30 sur deux graines deja collectees", 60)
    T = [t for t in get("/api/v1/tasks?limit=100000") if t["id"].startswith(("dagger_it7r_s", "it7r_valid_s"))]; N = [t for t in T if t["id"].startswith("dagger_it7r_s")]
    if c == "status": print(dict(collections.Counter((t["experiment_id"], t["status"]) for t in T))); return 0
    if c == "topup":
        st = get("/api/v1/status"); print("stockage :", {k: v for k, v in st.items() if "stor" in k or "disk" in k or "quota" in k}); used, quota, free = float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])      # Go mesures juste avant (routine)
        if used / quota >= 0.80 or free < 19: print("REFUS : garde de stockage"); return 5
        n = min(int(sys.argv[2]), 8 - sum(t["status"] in ("ready", "waiting") for t in N)); s0 = max([SEED0 - 1] + [int(t["id"].rsplit("_s", 1)[1]) for t in N]) + 1; seeds = [s for s in range(s0, s0 + n) if s <= CAP]
        return submit([task(s, "dagger_it7r", 30) for s in seeds], "dagger_it7r", "DAgger it7 : etiquettes du professeur a reserve 0,30 (retenu par P1), eleve it6 seul aux commandes", 30) if seeds else 0


if __name__ == "__main__": sys.exit(main())
