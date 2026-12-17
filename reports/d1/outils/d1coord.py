#!/usr/bin/env python3
"""Générateur + pré-vol automatique des tâches D1 pour le coordinateur (hors du dépôt principal).

But : ne plus écrire les tâches à la main. Chaque spec est GÉNÉRÉE à partir de la commande exacte du pipeline D1
(seuls --bots/--games/--seed0/--out changent), puis VALIDÉE :
  1. contrôles statiques : graines = celles du plan D1 (bg99000001..1080, ordre eval_big.specs), entrées = .pt ET .sha256,
     sortie à la racine du dossier de version, version figée, profil v3/fine/share, CPU ;
  2. pré-vol réel : la tâche est rejouée localement dans une COPIE du dossier de version du worker cloud, entrées placées
     exactement comme le worker les place, sur UNE graine technique (bloc 99950001+, hors plan) ; refus si code de sortie != 0,
     fichier de sortie absent ou partie en erreur. Aucune issue n'est affichée.
Seules les specs qui passent sont soumises.

Usage :
  d1coord.py equiv  --machines w_a,w_b            -> spec du test d'équivalence (graines d'identité bg99900001-10)
  d1coord.py batch  --arm it4 --first 760 --n 50 --machine w_x   -> paquet de graines du plan (k = 760..809)
  d1coord.py check  <spec.json>                    -> contrôles statiques + pré-vol
  d1coord.py submit <spec.json>                    -> check puis soumission
"""
import argparse, json, os, pathlib, shutil, subprocess, sys, tempfile, hashlib

COORD = "https://ofsi.57.128.183.60.sslip.io"
VERSION = "a663e9112f8f"
WROOT = pathlib.Path("/home/user/ofsi-worker/repo")
VDIR = WROOT / "worker-data" / "versions" / VERSION
MAIN = pathlib.Path("/home/user/openfront-super-intelligence")
NODE_BIN = MAIN / "tools/node24/node_modules/.bin/node"
PLAN = {"seed0": 99000000, "bots": [20, 100], "games": 540, "horizon": 2500, "map": "NorthAmerica"}
IDENT = {"seed0": 99900000, "bots": 20, "games": 10}
SMOKE_SEED0 = 99950000                      # bloc technique réservé (PREREGISTRATION_D1 §4), jamais dans le plan
ART = {"it4": {"pt": "8e9c4bdd098228ccea7691d99966572a8c8b69ca302f33184dd93a80b12d6bed", "sha": "65bf1e19fa2794ae75549009c84dbb689bdf3fdefdbe37bfbd8edb746297b7d9"},
       "it3": {"pt": "c36498f11fa20e06bbdd732fe3489c8bf2b5a39002b49c105221864ea1bbf9c6", "sha": "0d5009b69ae335efb3e9995ffe9ccda4f1e1f3f6b2fb89145ed692058329a849"}}
ENV = {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}


def inputs():
    out = []
    for arm, a in ART.items():
        out += [{"sha": a["pt"], "path": f"runs/_snap/spawn_{arm}_last.pt"}, {"sha": a["sha"], "path": f"runs/_snap/spawn_{arm}_last.pt.sha256"}]
    return out


def task(tid, arm, bots, games, seed0, out, machine, prio=40, workers=4):
    args = ["--agent", f"spawngreedy:runs/_snap/spawn_{arm}_last.pt", "--maps", PLAN["map"], "--bots", str(bots), "--games", str(games),
            "--horizon", str(PLAN["horizon"]), "--seed0", str(seed0), "--workers", str(workers), "--out", out]
    return {"id": tid, "kind": "script", "version": VERSION, "env": dict(ENV), "inputs": inputs(), "placement": {"workers": machine.split(",") if isinstance(machine, str) else list(machine)},
            "params": {"script": "ofsi/rl2/eval_big.py", "device": "cpu", "args": args, "outputs": [out], "output_kind": "dataset"},
            "req": {"cores": min(int(workers), 4), "ram_gb": 4}, "est_cost": 60 * games, "unit": "seconds", "priority": prio, "value": 1}


def plan_seed(k):
    """k = 1..1080 -> (bots, graine) dans l'ordre d'eval_big.specs (20 bots puis 100 bots)."""
    assert 1 <= k <= 2 * PLAN["games"]
    return (20 if k <= PLAN["games"] else 100), f"bg{PLAN['seed0'] + k:08d}"


def gen_equiv(machines):
    return {"experiment": {"id": "d1_equivalence", "title": "D1 : équivalence par machine (bg99900001-10)", "priority": 40},
            "tasks": [task(f"d1eq4_{m}_{arm}", arm, IDENT["bots"], IDENT["games"], IDENT["seed0"], f"d1eq_{m}_{arm}.json", m) for m in machines for arm in ("it4", "it3")]}


def gen_batch(arm, first, n, machine, suffix="", workers=4):
    last = first + n - 1; b1, _ = plan_seed(first); b2, _ = plan_seed(last)
    if b1 != b2: raise SystemExit(f"paquet à cheval sur deux cellules ({first}..{last}) : le couper à 540")
    seed0 = PLAN["seed0"] + first - 1                     # eval_big : graines bg(seed0 + j), j = 1..n
    return {"experiment": {"id": "d1_eval", "title": "D1 : évaluation par paquets", "priority": 50},
            "tasks": [task(f"d1_{arm}_k{first:04d}_{last:04d}{suffix}", arm, b1, n, seed0, f"d1_{arm}_k{first:04d}_{last:04d}{suffix}.json", machine, prio=50, workers=workers)],
            "_meta": {"arm": arm, "k_first": first, "k_last": last}}


def worker_safe():
    """Fonction de validation du worker LUI-MEME (dossier de version) : arguments et sorties refuses par le worker = refuses ici."""
    sys.path.insert(0, str(VDIR)); from distributed.worker.runners import _safe; return _safe


def static_check(spec):
    errs = []; _safe = worker_safe()
    for t in spec["tasks"]:
        for v in t["params"]["args"] + t["params"]["outputs"]:
            try: _safe(v)
            except Exception: errs.append(f"{t['id']} : parametre refuse par le worker : {v!r}")
    for t in spec["tasks"]:
        a = t["params"]["args"]; g = lambda f: a[a.index(f) + 1]
        if t.get("version") != VERSION: errs.append(f"{t['id']} : version {t.get('version')}")
        if t.get("env") != ENV: errs.append(f"{t['id']} : profil {t.get('env')}")
        if t["params"].get("device") != "cpu": errs.append(f"{t['id']} : pas CPU")
        paths = {i["path"] for i in t["inputs"]}
        for arm in ART:
            for suf in ("", ".sha256"):
                if f"runs/_snap/spawn_{arm}_last.pt{suf}" not in paths: errs.append(f"{t['id']} : entrée manquante spawn_{arm}_last.pt{suf}")
        if "/" in g("--out") or "\\" in g("--out"): errs.append(f"{t['id']} : --out doit être à la racine du dossier de version")
        if g("--horizon") != str(PLAN["horizon"]) or g("--maps") != PLAN["map"]: errs.append(f"{t['id']} : horizon/carte hors plan")
        if not t.get("placement", {}).get("workers"): errs.append(f"{t['id']} : aucune machine désignée")
        s0, n, bots = int(g("--seed0")), int(g("--games")), int(g("--bots"))
        if s0 != IDENT["seed0"]:                           # paquet du plan : graines et cellule cohérentes avec le plan
            for j in range(1, n + 1):
                k = s0 + j - PLAN["seed0"]; b, sd = plan_seed(k)
                if b != bots or sd != f"bg{s0 + j:08d}": errs.append(f"{t['id']} : graine k={k} incohérente avec le plan"); break
    return errs


def fetch(sha, dst):
    tok = os.environ.get("OPEN_SI_ADMIN_TOKEN", "")
    r = subprocess.run(["curl", "-s", "-f", "-m", "120", "-H", f"Authorization: Bearer {tok}", "-o", str(dst), f"{COORD}/api/v1/artifacts/{sha}"])
    if r.returncode != 0 or hashlib.sha256(pathlib.Path(dst).read_bytes()).hexdigest() != sha: raise RuntimeError(f"artefact {sha[:12]} : téléchargement ou empreinte invalide")


def preflight(t):
    """Rejoue la tâche dans une copie du dossier de version, entrées placées comme le worker, sur 1 graine technique."""
    if not VDIR.is_dir(): return f"dossier de version absent ({VDIR}) : le worker cloud doit avoir préparé la version"
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="d1pf_", dir="/home/user/ofsi-worker"))
    try:
        dst = tmp / "v"; shutil.copytree(VDIR, dst, symlinks=True)
        for i in t["inputs"]:
            p = dst / i["path"]; p.parent.mkdir(parents=True, exist_ok=True); fetch(i["sha"], p)
        a = list(t["params"]["args"]); a[a.index("--seed0") + 1] = str(SMOKE_SEED0); a[a.index("--games") + 1] = "1"; a[a.index("--bots") + 1] = "20"
        a[a.index("--workers") + 1] = "1"
        env = {k: v for k, v in os.environ.items() if not k.startswith("OFSI_") and k != "TSX_TSCONFIG_PATH"}
        env.update(ENV, OFSI_NODE=str(NODE_BIN), CUDA_VISIBLE_DEVICES="", PYTHONUNBUFFERED="1")
        r = subprocess.run([str(WROOT / ".venv/bin/python"), "-u", t["params"]["script"]] + a, cwd=dst, env=env, capture_output=True, text=True, timeout=1800)
        out = dst / a[a.index("--out") + 1]
        if r.returncode != 0: return f"code de sortie {r.returncode} : {r.stdout[-400:]}{r.stderr[-400:]}"
        if not out.exists(): return f"sortie absente : {out.name}"
        d = json.loads(out.read_text()); parts = d.get("parties", [])
        if len(parts) != 1 or any("error" in p for p in parts): return "partie de pré-vol en erreur : " + str([p.get("error", "")[:200] for p in parts])
        return None                                        # OK (aucune issue lue ni affichée)
    finally: shutil.rmtree(tmp, ignore_errors=True)


def check(spec, do_preflight=True):
    errs = static_check(spec)
    if errs: return errs
    if do_preflight:
        seen = set()
        for t in spec["tasks"]:
            key = json.dumps(t["params"]["args"][:2])              # un pré-vol par agent suffit (même commande à graines près)
            if key in seen: continue
            seen.add(key); e = preflight(t)
            if e: errs.append(f"{t['id']} : pré-vol ÉCHEC : {e}")
            else: print(f"pré-vol OK : {t['id']}", flush=True)
    return errs


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("spec", nargs="?"); ap.add_argument("--machines"); ap.add_argument("--machine")
    ap.add_argument("--arm"); ap.add_argument("--first", type=int); ap.add_argument("--n", type=int, default=50); ap.add_argument("--out"); ap.add_argument("--no-preflight", action="store_true"); ap.add_argument("--suffix", default=""); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if a.cmd in ("equiv", "batch"):
        s = gen_equiv(a.machines.split(",")) if a.cmd == "equiv" else gen_batch(a.arm, a.first, a.n, a.machine, a.suffix, a.workers)
        p = pathlib.Path(a.out or f"/home/user/ofsi-worker/d1/spec_{a.cmd}.json"); p.write_text(json.dumps(s, indent=1)); print(p); return 0
    spec = json.loads(pathlib.Path(a.spec).read_text())
    errs = check(spec, not a.no_preflight)
    if errs: print("REFUS :\n  " + "\n  ".join(errs)); return 3
    print("spec valide")
    if a.cmd == "submit":
        spec = {k: v for k, v in spec.items() if not k.startswith("_")}
        tmp = pathlib.Path(a.spec).resolve().with_suffix(".submit.json"); tmp.write_text(json.dumps(spec))
        env = dict(os.environ, OFSI_COORD_URL=COORD, OFSI_COORD_TOKEN=os.environ.get("OPEN_SI_ADMIN_TOKEN", ""))
        r = subprocess.run([sys.executable, str(WROOT / "distributed/cli/ofsi_dist.py"), "submit", str(tmp)], env=env, capture_output=True, text=True, cwd=WROOT)
        print(r.stdout[-800:], r.stderr[-400:]); return r.returncode
    return 0


if __name__ == "__main__": sys.exit(main())
