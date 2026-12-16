"""Tache SYNTHETIQUE (tests de l'infrastructure, aucune valeur scientifique) : imite le contrat de ofsi/rl2/ppo2.py.
- ecrit <run>/metrics.jsonl (une ligne par « mise a jour »), un checkpoint atomique <run>/ckpt_latest.pt + .sha256 toutes les `ckpt_every` mises a jour ;
- STOP -> checkpoint puis sortie 0 (comme ppo2) ; PAUSE -> attente ; --resume reprend au pas du checkpoint ; --init lit un checkpoint d'entree (verifie SHA-256).
Options de panne pour les tests : --fail-at N (plantage code 3), --oom-at N (code 137), --curve rising|flat|drop."""
import argparse, hashlib, json, os, pathlib, sys, time


def _replace(src, dst):
    for i in range(40):                      # meme protection que ofsi/rl2/ckpt.py (Windows : fichier lu au meme instant par le worker)
        try: return os.replace(src, dst)
        except PermissionError:
            if i == 39: raise
            time.sleep(0.25)


def save(path, obj):
    tmp = path.with_suffix(".tmp"); tmp.write_text(json.dumps(obj)); _replace(tmp, path)
    (path.parent / (path.name + ".sha256")).write_text(hashlib.sha256(path.read_bytes()).hexdigest())


def load(path):
    want = (path.parent / (path.name + ".sha256")).read_text().strip()
    if hashlib.sha256(path.read_bytes()).hexdigest() != want: sys.exit(f"checkpoint corrompu : {path}")
    return json.loads(path.read_text())


ap = argparse.ArgumentParser(); ap.add_argument("--run", required=True); ap.add_argument("--steps", type=int, default=20); ap.add_argument("--step-s", type=float, default=0.2)
ap.add_argument("--ckpt-every", type=int, default=5); ap.add_argument("--resume", action="store_true"); ap.add_argument("--init", default="")
ap.add_argument("--fail-at", type=int, default=-1); ap.add_argument("--oom-at", type=int, default=-1); ap.add_argument("--curve", default="rising"); ap.add_argument("--fail-if-init", default="")
a = ap.parse_args(); rd = pathlib.Path(a.run); rd.mkdir(parents=True, exist_ok=True); ck = rd / "ckpt_latest.pt"
step, base = 0, 0.0
if a.resume and ck.exists(): st = load(ck); step, base = st["step"], st["base"]; print(f"reprise au pas {step}", flush=True)
elif a.init:
    st = load(pathlib.Path(a.init)); base = st.get("final_score", st.get("base", 0.0)); print(f"initialise depuis {a.init} (score {base})", flush=True)
    if a.fail_if_init and str(base) == a.fail_if_init: sys.exit(4)
t0 = time.time()
while step < a.steps:
    if (rd / "STOP").exists(): save(ck, {"step": step, "base": base, "final_score": base + step / a.steps}); print("STOP demande", flush=True); sys.exit(0)
    while (rd / "PAUSE").exists(): time.sleep(0.2)
    time.sleep(a.step_s); step += 1
    if step == a.fail_at: print("Traceback: plantage simule", file=sys.stderr, flush=True); sys.exit(3)
    if step == a.oom_at: print("MemoryError: saturation simulee", file=sys.stderr, flush=True); sys.exit(137)
    score = base + (step / a.steps if a.curve == "rising" else 0.3 if a.curve == "flat" else max(0.0, 0.8 - step / a.steps))
    with open(rd / "metrics.jsonl", "a") as f: f.write(json.dumps({"update": step, "score": round(score, 4), "decisions_per_s": 10.0, "wall_s": round(time.time() - t0, 2), "obs_profile": os.environ.get("OFSI_OBS", "")}) + "\n")
    if step % a.ckpt_every == 0 or step == a.steps: save(ck, {"step": step, "base": base, "final_score": score})
print(json.dumps({"final_score": score, "steps": step}), flush=True)
