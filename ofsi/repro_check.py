"""Verification de reproductibilite en une commande (MISSION §41) : (1) DETERMINISME du moteur et du protocole : la meme partie (graine, professeur) rejouee dans deux processus moteur distincts donne la meme trajectoire
(tuiles/troupes/or a chaque decision, issue finale) ; (2) les 30 scenarios de competence ; (3) coherence des sommes de controle des checkpoints. Sortie : PASS/FAIL par critere + commande de reproduction. Usage : python ofsi/repro_check.py"""
import sys, json, time, pathlib, subprocess, hashlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
ROOT = pathlib.Path(__file__).resolve().parents[1]


def trajectory(seed, steps=120):
    from ofsi.rl2.env2 import Session
    from ofsi.rl2.teacher_v2 import TeacherV2
    s = Session(20, 1500); o = s.start({"map": "Onion", "bots": 8, "difficulty": "Medium"}, seed); te = TeacherV2(seed=3, ally_mode="threats"); tr = []; end = None
    for i in range(steps):
        if o is None: end = "dead"; break
        st, costs, cands = s.cur; was = bool(st.get("spawnPhase")); r = s.apply(te.act(o, st, costs, cands))
        if was: s.spawn_wait(); r = s.last
        me = r["state"].get("self"); tr.append((r.get("tick"), me["tiles"] if me else 0, int(me["troops"]) if me else 0, int(me["gold"]) if me else 0))
        if r.get("winner") is not None: end = "win"; break
        o = s.observe()
    res = s.e.result(); s.close(); return tr, end, [(p["id"], p["tiles"], p["troops"], p["alive"]) for p in res["players"]]


def main():
    out = []; t0 = time.time()
    def rec(name, ok, detail): out.append({"critere": name, "ok": bool(ok), "detail": detail}); print(("PASS " if ok else "FAIL ") + name + " : " + detail, flush=True)
    a, b = trajectory("rc000001"), trajectory("rc000001"); c = trajectory("rc000002")
    h = lambda x: hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()[:12]
    rec("determinisme : meme graine, deux processus moteur -> trajectoire identique", a == b, f"{len(a[0])} decisions, empreinte {h(a)} = {h(b)}")
    rec("sensibilite : une autre graine donne une trajectoire DIFFERENTE (le test discrimine)", a != c, f"empreintes {h(a)} != {h(c)}")
    r = subprocess.run([sys.executable, "ofsi/run_skills.py", "--out", str(ROOT / "benchmarks" / "skills_repro.json")], cwd=ROOT, capture_output=True, text=True); last = [l for l in r.stdout.splitlines() if l.startswith("PASS ")][-1:] or ["?"]
    rec("30 scenarios de competence a effet verifie", last[0].strip() == "PASS 30 / 30", last[0].strip())
    bad = []
    for sha in sorted((ROOT / "runs").glob("*/ckpt_latest.pt.sha256")):
        ck = sha.with_suffix("")
        if ck.exists() and hashlib.sha256(ck.read_bytes()).hexdigest() != sha.read_text().strip(): bad.append(ck.parent.name)
    rec("sommes de controle SHA-256 des checkpoints", not bad, "tous OK" if not bad else "differents : " + ",".join(bad))
    try: eng = subprocess.run(["git", "-C", str(ROOT / "vendor/openfront-engine"), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    except Exception: eng = ""
    rec("moteur au commit epingle", eng == "db8bf7c4195bd3e2e4fb7936889dc406b42fe44a", eng[:12] or "absent")
    rep = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "secondes": round(time.time() - t0), "criteres": out, "tout_ok": all(o["ok"] for o in out), "commande": "python ofsi/repro_check.py"}
    (ROOT / "benchmarks" / "repro_check.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8"); print(f"\n{'TOUT OK' if rep['tout_ok'] else 'ECHEC'} en {rep['secondes']} s -> benchmarks/repro_check.json"); return 0 if rep["tout_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
