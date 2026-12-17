#!/usr/bin/env python3
"""Fusion des paquets D1 joués via le coordinateur dans le .partial.jsonl du pipeline local (hors dépôt principal ; aucune issue affichée).

Pour chaque tâche réussie de l'expérience d1_eval (d1_<bras>_kAAAA_BBBB) : télécharge la sortie, vérifie chaque partie
(graine dans le plan, cellule cohérente, aucune erreur), renumérote spec._id et integrite.spec_id = k (ordre d'eval_big.specs du plan),
ajoute integrite.machine et integrite.version_coord, puis ajoute au .partial.jsonl du bras. Une graine déjà présente doit être IDENTIQUE
(clés de d1_verdict.IDENT_KEYS) : sinon REFUS global, rien n'est écrit. Écriture atomique.

  d1merge.py manifest-check            -> recalcule le manifeste it4 comme eval_big et le compare au fichier existant (auto-test)
  d1merge.py manifest-make --arm it3   -> écrit le manifeste du bras (si absent) avec la MÊME fonction qu'eval_big
  d1merge.py merge --arm it4 [--target <partial.jsonl>] [--dry-run]
  d1merge.py count                     -> graines uniques par bras (compteurs seulement)
"""
import argparse, json, os, pathlib, subprocess, sys, tempfile, types

MAIN = pathlib.Path("/home/user/openfront-super-intelligence")
sys.path.insert(0, str(MAIN))
COORD = "https://ofsi.57.128.183.60.sslip.io"; TOK = os.environ.get("OPEN_SI_ADMIN_TOKEN", "")
PLAN = {"seed0": 99000000, "games": 540, "map": "NorthAmerica", "difficulty": "Medium"}
VERSION = "a663e9112f8f"
NAMES = {"w_b820a1a1": "cloud-principal", "w_40f01106": "MSI"}


def part_path(arm): return MAIN / f"benchmarks/d1_{arm}_n1080.json.partial.jsonl"


def plan_seed(k): return (20 if k <= PLAN["games"] else 100), f"bg{PLAN['seed0'] + k:08d}"


def api(path):
    r = subprocess.run(["curl", "-s", "-f", "-m", "60", "-H", f"Authorization: Bearer {TOK}", f"{COORD}{path}"], capture_output=True, text=True)
    if r.returncode != 0: raise RuntimeError(f"coordinateur : {path} ({r.returncode})")
    return json.loads(r.stdout)


def pipeline_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("OFSI_")}
    env.update(OFSI_OBS="v3", OFSI_FRACS="fine", OFSI_SPAWNFEAT="share", PYTHONPATH=str(MAIN),
               PATH=f"{MAIN}/tools/node24/node_modules/.bin:" + os.environ.get("PATH", ""))
    return env


def manifest(arm):
    """Manifeste calculé par la fonction d'eval_big (eval_resume.make_manifest), dans le dépôt principal, avec l'environnement du pipeline."""
    code = f"""
import json, types, sys
sys.path.insert(0, '.')
from ofsi.rl2.eval_big import specs
from ofsi.rl2.eval_resume import make_manifest
a = types.SimpleNamespace(agent='spawngreedy:runs/_snap/spawn_{arm}_last.pt', maps='NorthAmerica', bots='20,100', difficulties='Medium', games=540, horizon=2500, seed0=99000000)
S = specs(['NorthAmerica'], [20, 100], ['Medium'], 540, 99000000)
print(json.dumps(make_manifest(a, S)))
"""
    r = subprocess.run([str(MAIN / ".venv/bin/python"), "-c", code], cwd=MAIN, env=pipeline_env(), capture_output=True, text=True, timeout=300)
    if r.returncode != 0: raise RuntimeError("manifeste : " + r.stderr[-500:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def load_rows(p):
    rows = {}
    if p.exists():
        for l in p.read_text().splitlines():
            if not l.strip(): continue
            try: r = json.loads(l)
            except Exception: continue                        # ligne tronquée (arrêt brutal) : ignorée, comme load_partial
            if "spec" in r and "error" not in r: rows[r["spec"]["_id"]] = r
    return rows


def batch_tasks(arm):
    out = []
    for t in api("/api/v1/tasks?experiment=d1_eval"):
        tid = t["id"] if isinstance(t, dict) else t
        if not str(tid).startswith(f"d1_{arm}_k"): continue
        fin = t.get("finished") if isinstance(t, dict) else None
        out.append((fin if fin is not None else float("inf"), tid))
    return [tid for _, tid in sorted(out)]               # STR-113 : ordre = heure de fin au coordinateur, puis identifiant


def dup_seeds(arm):
    """STR-115 : graines couvertes par une tâche `_dup` soumise (quel que soit son statut, sauf annulée). Pour ces graines, SEULE la copie `_dup`
    est canonique ; la copie d'origine n'est jamais fusionnée (mise de côté pour comptage), même si elle finit avant."""
    ks = set()
    for t in api("/api/v1/tasks?experiment=d1_eval"):
        tid = str(t["id"] if isinstance(t, dict) else t)
        if not tid.startswith(f"d1_{arm}_k") or "_dup" not in tid: continue                 # STR-116 : un _dup ANNULÉ compte aussi (l annulation ne rend jamais la copie d origine canonique)
        a, b = int(tid.split("_k")[1][:4]), int(tid.split("_k")[1][5:9]); ks |= set(range(a, b + 1))
    return ks


def fetch_output(tid):
    t = api(f"/api/v1/tasks/{tid}")
    if t.get("status") != "succeeded": return None, t.get("status"), None
    res = t.get("result") or {}; arts = res.get("artifacts") or t.get("artifacts") or []
    first = int(tid.split("_k")[1].split("_")[0]); arm = tid.split("_")[1]
    sha = next((a.get("sha") for a in arts if str(a.get("name", "")).split("/")[-1].split("\\")[-1].startswith(f"d1_{arm}_k{first:04d}") and str(a.get("name", "")).endswith(".json") and ".partial" not in str(a.get("name", ""))), None)
    if not sha: raise RuntimeError(f"{tid} : sortie introuvable")
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f: dst = f.name
    subprocess.run(["curl", "-s", "-f", "-m", "300", "-H", f"Authorization: Bearer {TOK}", "-o", dst, f"{COORD}/api/v1/artifacts/{sha}"], check=True)
    d = json.loads(pathlib.Path(dst).read_text()); os.unlink(dst)
    return d, "succeeded", t.get("lease_worker") or (t.get("result") or {}).get("worker")


def merge(arm, target, dry=False):
    from ofsi.rl2.d1_verdict import IDENT_KEYS
    rows = load_rows(target); before = len(rows); new = {}; machines = {}
    stf = pathlib.Path(f"/home/user/ofsi-worker/d1/merged_{arm}.json"); done_t = set(json.loads(stf.read_text())) if stf.exists() and not dry else set(); used = []; dups = []; rejouer = []
    dupk = dup_seeds(arm); ecartees = []
    for tid in batch_tasks(arm):
        if tid in done_t: continue
        d, st, worker = fetch_output(tid)
        if d is None: continue
        used.append(tid)
        if d.get("agent") != f"spawngreedy:runs/_snap/spawn_{arm}_last.pt" or d.get("horizon") != 2500: raise SystemExit(f"REFUS : {tid} agent/horizon hors plan")
        for p in d.get("parties", []):
            sd = p["spec"]["_seed"]; k = int(sd[2:]) - PLAN["seed0"]; bots, want = plan_seed(k)
            if "error" in p:                                  # STR-113 / amendement 4 § 2 : partie en erreur = graine en échec (relance), les autres sont fusionnées
                rejouer.append({"seed": sd, "tache": tid}); continue
            if want != sd or p["spec"]["bots"] != bots or p["spec"]["map"] != PLAN["map"] or p["spec"]["difficulty"] != PLAN["difficulty"]: raise SystemExit(f"REFUS : {tid} graine {sd} incohérente avec le plan")
            if k in dupk and "_dup" not in tid:              # STR-115 : copie d'origine d'une graine doublée -> jamais canonique, gardée à part pour comptage
                ecartees.append({"k": k, "tache": tid, "partie": p}); continue
            p["spec"]["_id"] = k; p.setdefault("integrite", {})["spec_id"] = k
            p["integrite"]["machine"] = NAMES.get(worker, worker or "?"); p["integrite"]["version_coord"] = VERSION; p["integrite"]["tache_coord"] = tid
            old = rows.get(k) or new.get(k)
            if old is not None:
                same = not any(old.get(x) != p.get(x) for x in IDENT_KEYS); otid = (old.get("integrite") or {}).get("tache_coord", "local")
                if otid == tid:
                    if not same: raise SystemExit(f"REFUS : graine {sd} présente deux fois DANS la tâche {tid} avec des issues différentes")
                    continue
                # amendement 4 (STR-112) : copie canonique = la première fusionnée ; une autre copie n'est JAMAIS fusionnée, seulement comptée (identique / différente)
                dups.append({"k": k, "canonique": otid, "autre": tid, "identique": same})
                continue
            new[k] = p; machines[p["integrite"]["machine"]] = machines.get(p["integrite"]["machine"], 0) + 1
    if not dry and new:
        tmp = pathlib.Path(str(target) + ".merge.tmp")
        tmp.write_text("".join(json.dumps(r) + "\n" for r in list(rows.values()) + list(new.values())))
        os.replace(tmp, target)
    if not dry and ecartees:
        ep = pathlib.Path(f"/home/user/ofsi-worker/d1/copies_origine_dup_{arm}.jsonl")
        with ep.open("a") as f:
            for e in ecartees: f.write(json.dumps(e) + "\n")
    if not dry and rejouer:
        rp = pathlib.Path(f"/home/user/ofsi-worker/d1/a_rejouer_{arm}.json"); prev = json.loads(rp.read_text()) if rp.exists() else []
        rp.write_text(json.dumps(prev + rejouer, indent=0))
    if not dry and dups:
        dp = pathlib.Path(f"/home/user/ofsi-worker/d1/doublons_{arm}.json"); prev = json.loads(dp.read_text()) if dp.exists() else []
        dp.write_text(json.dumps(prev + dups, indent=0))
    if not dry and used: stf.write_text(json.dumps(sorted(done_t | set(used))))
    after = len(load_rows(target)) if not dry else before + len(new)
    print(json.dumps({"bras": arm, "avant": before, "ajoutees": len(new), "apres": after, "par_machine": machines, "doublons": len(dups), "doublons_differents": sum(not d["identique"] for d in dups), "a_rejouer": len(rejouer), "ecartees_dup": len(ecartees), "dry_run": dry}))
    return after


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("--arm"); ap.add_argument("--target"); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.cmd == "manifest-check":
        m = manifest("it4"); old = json.loads(pathlib.Path(str(part_path("it4")).replace(".partial.jsonl", ".partial.meta.json")).read_text())
        diff = sorted(k for k in set(m) | set(old) if m.get(k) != old.get(k)); print("manifeste it4 : " + ("IDENTIQUE" if not diff else f"DIFFERENT sur {diff}")); return 0 if not diff else 3
    if a.cmd == "manifest-make":
        mp = pathlib.Path(str(part_path(a.arm)).replace(".partial.jsonl", ".partial.meta.json"))
        if mp.exists(): print(f"{mp.name} existe déjà : inchangé"); return 0
        mp.write_text(json.dumps(manifest(a.arm), indent=1)); print(f"{mp.name} écrit"); return 0
    if a.cmd == "merge": merge(a.arm, pathlib.Path(a.target) if a.target else part_path(a.arm), a.dry_run); return 0
    if a.cmd == "count":
        for arm in ("it4", "it3"): print(arm, len(load_rows(part_path(arm))))
        return 0


if __name__ == "__main__": sys.exit(main())
