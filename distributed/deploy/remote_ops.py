"""Operations d'administration executees DANS le conteneur du coordinateur (tache planifiee Coolify) : pour une session Claude qui pilote le VPS
par l'API Coolify sans acces reseau direct au coordinateur. Commandes courtes (Coolify refuse les commandes longues et certains caracteres).

  release <commit> <created> <signature>   reconstruit le bundle du commit PUBLIC (deterministe), verifie la signature Ed25519 (cle privee gardee
                                          hors du conteneur) puis publie la version en canari (auto-test) ou approuvee si 'approve' est ajoute.
  submit <commit> <chemin_spec.json>       soumet une experience dont la specification est un fichier VERSIONNE du depot public (relisible, sans secret).
  version <id> <approve|revoke|canary>     change le statut d'une version (revoke = rollback : les taches repartent sur la version precedente)
  task <id> <cancel|suspend|resume|priority> [valeur]   pilote une tache
  retarget <ancienne_version> <nouvelle_version|latest> [prefixe_id]   re-pointe les taches NON terminees (pas en cours) vers une version corrigee
  show <id>                                detail d'une tache : version, essais, params, fin de l'erreur
  report                                   taches non terminees avec raison + evenements « intervention requise » (compact)
  brief                                    resume d'etat (comme ofsi_dist.py brief) dans la sortie de la tache.
  snapshots                                lit (lecture seule) chaque instantane de /data/snapshots : taille, age, PRAGMA integrity_check, nombres de lignes (PRECONDITION de deploiement : « sauvegarde relue »).
  backup                                   instantane coherent manuel `manual_<date>.sqlite3` (VACUUM INTO), relu aussitot avec les memes controles ; ne remplace ni ne supprime rien."""
import json, os, pathlib, shutil, subprocess, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from distributed.common.protocol import Client
from distributed.common import bundle as B

REPO = "https://github.com/ElProfessorFRidg/openfront-super-intelligence.git"


def client(): return Client("http://127.0.0.1:8787", os.environ["OFSI_ADMIN_TOKEN"], timeout=300)


def fetch(commit):
    d = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_ops_")) / "src"
    subprocess.run(["git", "clone", "-q", "--filter=blob:limit=2m", "--no-checkout", REPO, str(d)], check=True, timeout=600)
    subprocess.run(["git", "-C", str(d), "fetch", "-q", "--filter=blob:limit=2m", "origin", commit], check=True, timeout=600)
    return d


def release(commit, created, signature, mode="canary"):
    src = fetch(commit)
    try:
        bp, man = B.build(src, commit, src.parent / "b"); man = {**man, "created": created, "signature": signature}
        if not B.verify_manifest(man, os.environ.get("OFSI_SIGNING_PUBKEY", "")): print("RESULT signature INVALIDE pour le bundle reconstruit : refus"); return 1
        c = client(); print("RESULT manifeste", c.post("/api/v1/versions", {"manifest": man}))
        r = c._req("PUT", f"/api/v1/versions/{man['version']}/bundle?status={'approved' if mode == 'approve' else 'canary'}&auto_approve=1", raw=bp.read_bytes())
        print("RESULT version", man["version"], r, "compat", json.dumps(man["compat"])); return 0
    finally: shutil.rmtree(src.parent, ignore_errors=True)


def submit(commit, path):
    src = fetch(commit)
    try:
        spec = json.loads(subprocess.run(["git", "-C", str(src), "show", f"{commit}:{path}"], check=True, capture_output=True).stdout)
        r = client().post("/api/v1/experiments", spec); print("RESULT soumis", json.dumps(r)); return 0
    finally: shutil.rmtree(src.parent, ignore_errors=True)


def version(vid, action):
    print("RESULT", vid, action, client().post(f"/api/v1/versions/{vid}/control", {"action": action, "why": "remote_ops"})); return 0


def task(tid, action, value=None):
    print("RESULT", tid, action, client().post(f"/api/v1/tasks/{tid}/control", {"action": action, "value": value, "why": "remote_ops"})); return 0


def retarget(old, new, prefix=""):
    c = client(); n = 0
    for t in c.get("/api/v1/tasks?limit=500"):
        if t["version"] == old and t["status"] not in ("succeeded", "cancelled", "running", "leased", "suspending") and t["id"].startswith(prefix):
            c.post(f"/api/v1/tasks/{t['id']}/control", {"action": "version", "value": new, "why": "remote_ops retarget"}); n += 1; print("RESULT", t["id"], t["status"], "->", new)
    print("RESULT re-pointees :", n); return 0


def show(tid):
    t = client().get(f"/api/v1/tasks/{tid}")
    print("RESULT", tid, t["kind"], t["status"], "essais", t["attempts"], "/", t["max_attempts"], "| version demandee", t["version"], "| version utilisee", (t["resolved"] or {}).get("version"), "| env", json.dumps(t["env"]))
    print("RESULT params", json.dumps(t["params"], ensure_ascii=False)[:500])
    for e in t.get("events", []):
        if e["type"] == "task_failed": print("RESULT erreur", (e["data"].get("error") or "")[-900:].replace("\n", " // ")); break
    return 0


def report():
    c = client(); T = c.get("/api/v1/tasks?limit=300")
    for t in T:
        if t["status"] in ("failed", "blocked", "held", "waiting", "cancelled", "ready", "running", "leased"):
            print("RESULT", t["status"], t["id"], t["kind"], "|", (t["reason"] or "")[:170].replace("\n", " "), "|", (t.get("result") or {}).get("summary", "")[:60])
    for e in c.get("/api/v1/events?attention=1&limit=40"):
        print("RESULT ATT", e["seq"], e["type"], e["task_id"] or "-", json.dumps(e["data"], ensure_ascii=False)[:230])
    return 0


def brief():
    s = client().get("/api/v1/status")
    print("RESULT machines", [(w["name"], w["online"], (w["task"] or {}).get("id"), w["idle_reason"]) for w in s["workers"]])
    print("RESULT taches", s["tasks"], "interventions", s["attention"], "stockage", s["storage"], "champion", s["champion"])
    print("RESULT versions", [(v["id"], v["status"]) for v in s["versions"]]); return 0


def _check_snapshot(path):
    import sqlite3, time
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        ok = c.execute("PRAGMA integrity_check").fetchone()[0]
        n = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("tasks", "workers", "results", "events", "experiments", "publish")}
    finally: c.close()
    print("RESULT", pathlib.Path(path).name, "taille", pathlib.Path(path).stat().st_size, "age_min", round((time.time() - pathlib.Path(path).stat().st_mtime) / 60), "integrite", ok, n)
    return ok == "ok"


def snapshots():
    d = pathlib.Path(os.environ.get("OFSI_COORD_DATA", "/data")) / "snapshots"; fs = sorted(d.glob("*.sqlite3"))
    if not fs: print("RESULT aucun instantane"); return 1
    return 0 if all([_check_snapshot(f) for f in fs]) else 1


def backup():
    import sqlite3, time
    data = pathlib.Path(os.environ.get("OFSI_COORD_DATA", "/data")); dst = data / "snapshots" / time.strftime("manual_%Y%m%d_%H%M%S.sqlite3"); dst.parent.mkdir(exist_ok=True)
    src = sqlite3.connect(data / "coordinator.sqlite3")
    try: src.execute("VACUUM INTO ?", (str(dst),))
    finally: src.close()
    return 0 if _check_snapshot(dst) else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    sys.exit({"release": lambda: release(*a[1:5]), "submit": lambda: submit(a[1], a[2]), "version": lambda: version(a[1], a[2]), "task": lambda: task(*a[1:4]), "show": lambda: show(a[1]), "retarget": lambda: retarget(*a[1:4]), "snapshots": snapshots, "backup": backup, "report": report, "brief": brief}[a[0]]())
