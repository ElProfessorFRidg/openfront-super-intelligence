"""Auto-verification du coordinateur DANS son conteneur (lancee par une tache planifiee Coolify, ponctuellement). Taches SYNTHETIQUES uniquement
(sleep + petits fichiers) : aucun calcul lourd sur le VPS. Chaque phase imprime une ligne JSON finale `SELFCHECK {...}`.

  isolated            coordinateur TEMPORAIRE (port 18787, /tmp) + 3 workers : parallelisme, kill -9 + reprise depuis checkpoint, redemarrage du
                      coordinateur, deduplication, refus d'un « champion » declare par un worker. Aucune donnee de production touchee.
  prod1 <manifest_b64> production (127.0.0.1:8787, OFSI_ADMIN_TOKEN) : sante, 401, version signee (bundle reconstruit ici depuis le commit public
                      et compare au SHA-256 du manifeste signe), 2 workers de test enroles, experience `selfcheck_*`, kill -9 d'un worker pendant
                      une tache longue -> reprise par l'autre depuis le checkpoint ; une tache longue est laissee EN COURS pour la phase 2.
  prod2               apres redemarrage du coordinateur par Coolify : etat persistant (experience, versions, jetons), la tache interrompue est
                      recuperee (bail expire -> reprise depuis checkpoint) et terminee ; workers de test revoques."""
import base64, json, os, pathlib, shutil, signal, subprocess, sys, tempfile, threading, time, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from distributed.common.protocol import Client, HTTPError
from distributed.common import bundle as B, ed25519

REPO = "https://github.com/ElProfessorFRidg/openfront-super-intelligence.git"
WORK = pathlib.Path(os.environ.get("OFSI_SELFCHECK_DIR", "/tmp/ofsi-selfcheck"))
out = {"checks": {}, "ok": True}


def check(name, cond, detail=""):
    out["checks"][name] = {"ok": bool(cond), "detail": str(detail)[:300]}
    if not cond: out["ok"] = False
    print(("OK   " if cond else "ECHEC"), name, str(detail)[:200], flush=True)


def wait(fn, timeout, every=1.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            r = fn()
            if r: return r
        except (OSError, HTTPError): pass
        time.sleep(every)
    return None


def syn(tid, steps=10, step_s=0.2, **kw):
    t = {"id": tid, "name": tid, "kind": "synthetic", "params": {"steps": steps, "step_s": step_s, "ckpt_every": kw.pop("ckpt_every", 3), "tag": tid, **kw.pop("params", {})},
         "est_cost": steps * step_s, "unit": "seconds", "req": {"cores": 1, "ram_gb": 0.2}}
    t.update(kw); return t


def spawn_worker(url, tok, name, pub, wd, hb=1):
    wd.mkdir(parents=True, exist_ok=True)
    (wd / "worker.json").write_text(json.dumps({"coordinator": url, "enroll_token": tok, "name": name, "work_dir": str(wd / "data"), "public_key": pub,
                                                "heartbeat_s": hb, "poll_s": 1, "ckpt_upload_every_s": 0, "limits": {"min_free_ram_gb": 0.05, "max_cores": 1}}))
    f = open(wd / "worker.log", "a")
    return subprocess.Popen([sys.executable, "-u", "-m", "distributed.worker.worker", "--config", str(wd / "worker.json")], cwd=str(pathlib.Path(__file__).resolve().parents[2]),
                            stdout=f, stderr=subprocess.STDOUT, start_new_session=True)


def kill(p):
    try: os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError: pass
    p.wait(timeout=20)


def holder_name(c, tid, workers):
    t = c.get(f"/api/v1/tasks/{tid}")
    for name, (p, wd) in workers.items():
        st = wd / "data" / "state.json"
        if st.exists() and json.loads(st.read_text()).get("worker_id") == t["lease_worker"]: return name
    return None


def local_bundle(tmp):
    """Bundle d'un arbre de code local (le code de CE conteneur) dans un depot git jetable : pour la phase isolee seulement."""
    repo = tmp / "repo"; shutil.copytree(pathlib.Path(__file__).resolve().parents[1], repo / "distributed", ignore=shutil.ignore_patterns("__pycache__"))
    env = {**os.environ, "GIT_AUTHOR_NAME": "s", "GIT_AUTHOR_EMAIL": "s@s", "GIT_COMMITTER_NAME": "s", "GIT_COMMITTER_EMAIL": "s@s"}
    for a in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "selfcheck"]): subprocess.run(["git", "-C", str(repo), *a], check=True, env=env, capture_output=True)
    return repo


# --------------------------------------------------------------------------------------------------------------- phase isolee
def isolated():
    from distributed.coordinator.server import App, make_server
    from distributed.coordinator import planner as P
    P.LEASE_S, P.OFFLINE_S = 8, 10
    os.environ["OFSI_MIN_FREE_DISK_GB"] = "1"
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_iso_")); admin = "iso-" + os.urandom(16).hex(); sk, pk = ed25519.generate()
    def start():
        app = App(tmp / "coord", admin, pubkey=pk, quota_gb=1); srv = make_server(app, "127.0.0.1", 18787)
        threading.Thread(target=srv.serve_forever, daemon=True).start(); threading.Thread(target=app.sweeper, args=(1,), daemon=True).start(); return app, srv
    app, srv = start(); url = "http://127.0.0.1:18787"; c = Client(url, admin); workers = {}
    try:
        repo = local_bundle(tmp); bp, man = B.build(repo, "HEAD", tmp / "b"); man = B.sign_manifest(man, sk)
        c.post("/api/v1/versions", {"manifest": man}); c._req("PUT", f"/api/v1/versions/{man['version']}/bundle?status=approved", raw=bp.read_bytes())
        for n in ("A", "B", "C"): workers[n] = (spawn_worker(url, c.post("/api/v1/enroll-tokens", {"uses": 1})["enroll_token"], f"iso-{n}", pk, tmp / f"w{n}"), tmp / f"w{n}")
        check("iso.workers_online", wait(lambda: len([w for w in c.get("/api/v1/workers") if w["online"]]) == 3, 60), "3 workers")
        ids = [f"p{i}" for i in range(6)]; c.post("/api/v1/experiments", {"experiment": {"id": "iso"}, "tasks": [syn(i, steps=8) for i in ids]})
        check("iso.parallel", wait(lambda: all(c.get(f"/api/v1/tasks/{i}")["status"] == "succeeded" for i in ids), 120),
              {e["worker_id"] for e in c.get("/api/v1/events?type=task_started&limit=100")})
        dup = c.post("/api/v1/experiments", {"experiment": {"id": "iso"}, "tasks": [syn(i, steps=8) for i in ids]}); check("iso.dedupe", len(dup["duplicates"]) == 6, dup)
        c.post("/api/v1/experiments", {"experiment": {"id": "iso"}, "tasks": [syn("long", steps=40, step_s=0.25, ckpt_every=4, priority=100)]})
        t = wait(lambda: (lambda t: t if t["checkpoint_sha"] and t["status"] == "running" else None)(c.get("/api/v1/tasks/long")), 60)
        victim = holder_name(c, "long", workers); kill(workers[victim][0])
        done = wait(lambda: c.get("/api/v1/tasks/long")["status"] == "succeeded", 150)
        ev = [e for e in c.get("/api/v1/events?type=lease_expired&limit=50") if e["task_id"] == "long"]
        check("iso.kill9_resume_from_checkpoint", done and ev and ev[0]["data"]["resume_from"] != "debut", ev[:1])
        c.post("/api/v1/experiments", {"experiment": {"id": "iso"}, "tasks": [syn(f"rs{i}", steps=20, step_s=0.2) for i in range(2)]})
        wait(lambda: sum(c.get(f"/api/v1/tasks/rs{i}")["status"] == "running" for i in range(2)) >= 1, 30)
        app.stop.set(); srv.shutdown(); srv.server_close(); app.store.db.close(); time.sleep(4); app, srv = start()
        check("iso.coordinator_restart", wait(lambda: all(c.get(f"/api/v1/tasks/rs{i}")["status"] == "succeeded" for i in range(2)), 150), "taches terminees apres redemarrage")
        c.post("/api/v1/experiments", {"experiment": {"id": "iso"}, "tasks": [syn("claim", steps=2, params={"champion_if_score": 0.0})]})
        wait(lambda: c.get("/api/v1/tasks/claim")["status"] == "succeeded", 60)
        check("iso.worker_cannot_promote", not c.get("/api/v1/champions") and [e for e in c.get("/api/v1/events?type=champion_claim_ignored")], "revendication ignoree")
    finally:
        for p, _ in workers.values():
            if p.poll() is None: kill(p)
        app.stop.set(); srv.shutdown(); srv.server_close(); shutil.rmtree(tmp, ignore_errors=True)


# --------------------------------------------------------------------------------------------------------------- production
def prod_client():
    tok = os.environ.get("OFSI_ADMIN_TOKEN", "")
    if not tok: sys.exit("OFSI_ADMIN_TOKEN absent")
    return Client("http://127.0.0.1:8787", tok)


def prod1(commit, created, signature):
    """Le manifeste est RECONSTRUIT ici depuis le commit public (bundle deterministe), avec la date et la signature fournies : la signature
    Ed25519 (cle privee gardee hors du conteneur) n'est valide que si le bundle reconstruit est identique, octet pour octet, a celui signe."""
    c = prod_client(); pub = os.environ.get("OFSI_SIGNING_PUBKEY", "")
    check("prod.health", Client("http://127.0.0.1:8787").get("/healthz").get("ok"))
    try: Client("http://127.0.0.1:8787", "mauvais-jeton").get("/api/v1/status"); check("prod.auth_401", False)
    except HTTPError as e: check("prod.auth_401", e.code == 401, e.code)
    shutil.rmtree(WORK, ignore_errors=True); WORK.mkdir(parents=True); src = WORK / "src"
    subprocess.run(["git", "clone", "-q", "--filter=blob:limit=2m", "--no-checkout", REPO, str(src)], check=True, timeout=300)
    subprocess.run(["git", "-C", str(src), "fetch", "-q", "--filter=blob:limit=2m", "origin", commit], check=True, timeout=300)
    bp, man = B.build(src, commit, WORK / "b"); man = {**man, "created": created, "signature": signature}
    check("prod.manifest_signature_on_rebuilt_bundle", B.verify_manifest(man, pub), f"{man['version']} {man['bundle_sha256'][:12]}")
    if man["version"] not in {v["id"] for v in c.get("/api/v1/versions")}:
        c.post("/api/v1/versions", {"manifest": man}); r = c._req("PUT", f"/api/v1/versions/{man['version']}/bundle?status=approved", raw=bp.read_bytes())
        check("prod.version_registered", r.get("ok"), r)
    workers = {}
    for n in ("1", "2"):
        workers[n] = (spawn_worker("http://127.0.0.1:8787", c.post("/api/v1/enroll-tokens", {"label": f"selfcheck-{n}", "uses": 1, "ttl_h": 1})["enroll_token"],
                                   f"selfcheck-{n}", pub, WORK / f"w{n}", hb=5), WORK / f"w{n}")
    check("prod.workers_enrolled", wait(lambda: len([w for w in c.get("/api/v1/workers") if w["online"] and w["name"].startswith("selfcheck-")]) == 2, 90))
    eid = "selfcheck_" + time.strftime("%Y%m%d_%H%M%S"); (WORK / "eid").write_text(eid)
    c.post("/api/v1/experiments", {"experiment": {"id": eid, "title": "Auto-verification de production (taches synthetiques)", "priority": 90},
                                    "tasks": [syn(f"{eid}_a", steps=6), syn(f"{eid}_b", steps=6)]})
    check("prod.parallel", wait(lambda: all(c.get(f"/api/v1/tasks/{eid}_{x}")["status"] == "succeeded" for x in "ab"), 120),
          {e["worker_id"] for e in c.get(f"/api/v1/events?type=task_started&limit=500") if (e["task_id"] or "").startswith(eid)})
    c.post("/api/v1/experiments", {"experiment": {"id": eid}, "tasks": [syn(f"{eid}_kill", steps=60, step_s=0.5, ckpt_every=4, priority=50)]})
    t = wait(lambda: (lambda t: t if t["checkpoint_sha"] and t["status"] == "running" else None)(c.get(f"/api/v1/tasks/{eid}_kill")), 120)
    victim = holder_name(c, f"{eid}_kill", workers) if t else None
    check("prod.kill_target_found", victim, f"{victim} etape {(t or {}).get('progress', {}).get('step')}")
    if victim: kill(workers[victim][0]); print("worker tue (kill -9) :", victim, flush=True)
    ok = wait(lambda: c.get(f"/api/v1/tasks/{eid}_kill")["status"] == "succeeded", 360, every=3)
    ev = [e for e in c.get(f"/api/v1/events?type=lease_expired&task={eid}_kill") if e["task_id"] == f"{eid}_kill"]
    t2 = c.get(f"/api/v1/tasks/{eid}_kill")
    check("prod.kill9_resume_from_checkpoint", ok and ev and ev[0]["data"]["resume_from"] != "debut" and t2["result"]["final_score"] >= 0.999, ev[:1])
    c.post("/api/v1/experiments", {"experiment": {"id": eid}, "tasks": [syn(f"{eid}_restart", steps=400, step_s=0.5, ckpt_every=4, priority=40)]})
    r = wait(lambda: (lambda t: t if t["status"] == "running" and t["checkpoint_sha"] else None)(c.get(f"/api/v1/tasks/{eid}_restart")), 120)
    check("prod.long_task_running_for_phase2", r, (r or {}).get("progress"))
    for p, _ in workers.values():                                      # les workers de test s'arretent ; la tache longue reste « en cours »
        if p.poll() is None: kill(p)


def prod2():
    c = prod_client()          # /tmp ne survit pas au remplacement du conteneur : l'experience est retrouvee dans l'etat PERSISTANT du coordinateur
    eid = sorted(e["id"] for e in c.get("/api/v1/status")["experiments"] if e["id"].startswith("selfcheck_"))[-1]
    st = c.get("/api/v1/status"); check("prod2.state_persisted", any(e["id"] == eid for e in st["experiments"]), eid)
    t = c.get(f"/api/v1/tasks/{eid}_restart"); check("prod2.interrupted_task_known", t["status"] in ("running", "leased", "ready"), t["status"])
    pub = os.environ.get("OFSI_SIGNING_PUBKEY", ""); workers = {"3": (spawn_worker("http://127.0.0.1:8787",
        c.post("/api/v1/enroll-tokens", {"label": "selfcheck-3", "uses": 1, "ttl_h": 1})["enroll_token"], "selfcheck-3", pub, WORK / "w3", hb=5), WORK / "w3")}
    try:
        ok = wait(lambda: c.get(f"/api/v1/tasks/{eid}_restart")["status"] == "succeeded", 600, every=5)
        ev = [e for e in c.get(f"/api/v1/events?task={eid}_restart&limit=200") if e["type"] in ("lease_expired", "task_requeued")]
        check("prod2.recovered_from_checkpoint_and_finished", ok and ev and (ev[0]["data"].get("resume_from") or "debut") != "debut", ev[:1])
    finally:
        for p, _ in workers.values():
            if p.poll() is None: kill(p)
        for w in c.get("/api/v1/workers"):
            if w["name"].startswith("selfcheck-"): c.post(f"/api/v1/workers/{w['id']}/control", {"action": "revoke"})
        check("prod2.test_workers_revoked", not [w for w in c.get("/api/v1/workers") if w["name"].startswith("selfcheck-")])


if __name__ == "__main__":
    phase = sys.argv[1]
    try: {"isolated": isolated, "prod1": lambda: prod1(*sys.argv[2:5]), "prod2": prod2}[phase]()
    except Exception as e: check(f"{phase}.exception", False, f"{type(e).__name__}: {e}")
    print("SELFCHECK " + json.dumps({"phase": phase, **out}), flush=True); sys.exit(0 if out["ok"] else 1)
