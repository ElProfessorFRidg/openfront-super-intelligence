"""CLI de supervision et de pilotage du calcul distribue (Claude Cloud, vous). Bibliotheque standard uniquement.
Configuration : OFSI_COORD_URL (ex. https://ofsi.mondomaine.fr) et OFSI_COORD_TOKEN (jeton admin ; sur Claude Cloud il peut etre injecte par le proxy
comme « network secret » : mettre alors OFSI_COORD_TOKEN=injected). Facultatif : OFSI_COORD_CA (CA d'un certificat auto-signe).

  brief                         -> l'essentiel pour decider : interventions requises, machines inactives et pourquoi, blocages, derniers resultats
  status | workers | tasks [--status s] [--experiment e] | task <id> | metrics <id> | events [--attention] [--after N] [--type T]
  submit <spec.json> [--device-mode M]  -> soumettre une experience (taches + dependances + regles) ; --device-mode : mode des taches qui n'en ont pas
  device-modes                  -> les 5 modes de calcul (cpu, gpu, cpu_puis_gpu, gpu_puis_cpu, les_deux) avec un exemple de tache pour chacun
  task-ctl <id> <cancel|suspend|requeue|resume|priority|value|init_from|unexclude> [valeur]
  worker-ctl <id> <pause|resume|revoke|limits|canary|stop> [valeur-json]     experiment-ctl <id> <pause|resume|priority|cancel> [valeur]
  enroll-token [--label L] [--uses N] [--ttl-h H] [--canary]   (defaut : n'expire jamais, enrolements illimites ; se revoque)
  enroll-tokens                 liste les jetons d'enrolement (avec leur valeur)
  enroll-ctl <id> <revoke|allow|delete> [--machines]   (--machines : agit aussi sur les machines enrolees avec ce jeton)
  keygen <fichier_cle_privee>   release [--commit C] --key <fichier> [--approve] [--no-auto-approve] [--repo .]
  version-ctl <id> <approve|revoke|canary|equiv> [valeur-json]
  upload <fichier> [--kind checkpoint|dataset|file] [--pin]   download <sha> <dest>   aggregate <experience>   ack <seq...|--all>   publish-flush   gc"""
import argparse, json, os, pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from distributed.common.protocol import Client, HTTPError, sha256_file
from distributed.common import bundle as B, ed25519, device_mode as DM

DEVICE_MODE_EXAMPLES = {      # une tache d'exemple par mode (voir aussi examples/device_modes.json)
    "cpu": {"kind": "paired_eval", "device_mode": "cpu", "params": {"agent_a": {"sha": "<SHA_A>"}, "agent_b": {"sha": "<SHA_B>"}, "per": 2, "envs": 4, "sample": True}, "req": {"cores": 4, "ram_gb": 3}},
    "gpu": {"kind": "ppo_train", "device_mode": "gpu", "params": {"envs": 8, "max_decisions": 60000}, "req": {"cores": 4, "ram_gb": 6, "vram_gb": 4}},
    "cpu_puis_gpu": {"kind": "eval", "device_mode": "cpu_puis_gpu", "params": {"agent": {"sha": "<SHA>"}, "per": 2, "envs": 4, "sample": True}, "req": {"cores": 4, "ram_gb": 3}},
    "gpu_puis_cpu": {"kind": "ppo_train", "device_mode": "gpu_puis_cpu", "params": {"envs": 6, "max_decisions": 40000}, "req": {"cores": 6, "ram_gb": 5}},
    "les_deux": {"kind": "ppo_train", "device_mode": "les_deux", "params": {"envs": 4, "max_decisions": 40000}, "req": {"cores": 4, "ram_gb": 5}},
}


def device_modes():
    print("Modes de calcul par tache (champ device_mode ; absent = comportement historique derive de req.gpu / params.device)")
    for m in DM.MODES:
        print(f"\n  {m:13s} {DM.LABELS[m]}" + ("   <- recommande pour eval / paired_eval (fp32)" if m == "cpu" else ""))
        print("    " + json.dumps(DEVICE_MODE_EXAMPLES[m], ensure_ascii=False))


def client():
    url = os.environ.get("OFSI_COORD_URL"); tok = os.environ.get("OFSI_COORD_TOKEN", "")
    if not url: sys.exit("OFSI_COORD_URL non defini")
    return Client(url, tok, os.environ.get("OFSI_COORD_CA"), timeout=120)


def out(x): print(json.dumps(x, indent=1, ensure_ascii=False))
def ago(t): return "jamais" if not t else (f"{int(time.time() - t)} s" if time.time() - t < 120 else f"{(time.time() - t) / 60:.0f} min")


def brief(c):
    st = c.get("/api/v1/status"); att = c.get("/api/v1/events?attention=1&limit=100")
    print(f"== Machines ({sum(w['online'] for w in st['workers'])} en ligne / {len(st['workers'])})")
    for w in st["workers"]:
        g = w["hw"].get("gpus") or []; t = w["task"]
        print(f"  {'●' if w['online'] else '○'} {w['id']} {w['name'][:20]:20s} {w['hw'].get('cores', '?'):>3} coeurs {w['hw'].get('ram_gb', '?'):>5} Go "
              f"{(g[0]['name'][:22] + ' ' + str(g[0]['vram_gb']) + ' Go') if g else 'sans GPU':30s} vu il y a {ago(w['last_seen']):>7} "
              + (f"| {t['kind']} {t['id']} {t['status']} {json.dumps({k: t['progress'].get(k) for k in list(t['progress'])[:4]})}" if t else f"| INACTIVE : {w['idle_reason'] or ('pause' if w['paused'] else '-')}"))
    print(f"== Taches : {st['tasks']}")
    for b in st["blocked"]: print(f"  BLOQUEE {b['id']} {b['name']} : {b['reason']}")
    for b in st["waiting"][:10]: print(f"  attend  {b['id']} {b['name']} : {b['reason']}")
    print(f"== Interventions requises ({len(att)})")
    for e in att[-30:]: print(f"  #{e['seq']} {time.strftime('%m-%d %H:%M', time.localtime(e['t']))} {e['type']:24s} tache={e['task_id'] or '-'} {json.dumps(e['data'], ensure_ascii=False)[:220]}")
    print("== Derniers resultats")
    for t in c.get("/api/v1/tasks?status=succeeded,failed&limit=8"):
        print(f"  {t['status']:9s} {t['id']} {t['kind']:11s} {(t['result'] or {}).get('summary', t['reason'])[:150]}")
    s = st["storage"]; print(f"== Stockage coordinateur : {s['used_bytes'] / 2**30:.2f} / {s['quota_bytes'] / 2**30:.1f} Go | publication GitHub : {st['publish']} | versions : "
                            + ", ".join(f"{v['id'][:8]}({v['status']})" for v in st["versions"][:5]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("cmd"); ap.add_argument("args", nargs="*")
    ap.add_argument("--status"); ap.add_argument("--experiment"); ap.add_argument("--attention", action="store_true"); ap.add_argument("--after", default="0"); ap.add_argument("--type")
    ap.add_argument("--label", default=""); ap.add_argument("--uses", type=int, default=0); ap.add_argument("--ttl-h", type=float, default=0); ap.add_argument("--machines", action="store_true"); ap.add_argument("--canary", action="store_true")
    ap.add_argument("--commit", default="HEAD"); ap.add_argument("--key"); ap.add_argument("--approve", action="store_true"); ap.add_argument("--no-auto-approve", action="store_true")
    ap.add_argument("--repo", default="."); ap.add_argument("--kind", default="file"); ap.add_argument("--pin", action="store_true"); ap.add_argument("--all", action="store_true")
    ap.add_argument("--notes", default=""); ap.add_argument("--n", default="400"); ap.add_argument("--device-mode", default=None, choices=DM.MODES)
    a = ap.parse_args(); cmd, args = a.cmd, a.args
    if cmd == "keygen":
        sk, pk = ed25519.generate(); p = pathlib.Path(args[0]); p.write_text(sk); os.chmod(p, 0o600)
        print(f"cle privee ecrite dans {p} (A GARDER SECRETE, hors du depot)\ncle publique (a mettre dans worker.json -> public_key et OFSI_SIGNING_PUBKEY) :\n{pk}"); return
    if cmd == "device-modes": device_modes(); return
    c = client()
    try:
        if cmd == "brief": brief(c)
        elif cmd == "status": out(c.get("/api/v1/status"))
        elif cmd == "workers": out(c.get("/api/v1/workers"))
        elif cmd == "tasks":
            q = "&".join(f"{k}={v}" for k, v in (("status", a.status), ("experiment", a.experiment)) if v)
            for t in c.get("/api/v1/tasks?" + q):
                mode = (t.get("device_mode") or ((t.get("device_mode_effective") or "?") + "*")) + (f"@{t['device_used']}" if t.get("device_used") else "")
                print(f"{t['status']:10s} {t['id']:28s} {t['kind']:11s} prio {t['priority']:5g} {mode[:34]:34s} {t['name'][:40]:40s} {t['reason'][:80] or (t['result'] or {}).get('summary', '')[:80]}")
        elif cmd == "task": out(c.get(f"/api/v1/tasks/{args[0]}"))
        elif cmd == "metrics": out(c.get(f"/api/v1/tasks/{args[0]}/metrics?n={a.n}"))
        elif cmd == "events":
            q = f"after={a.after}" + ("&attention=1" if a.attention else "") + (f"&type={a.type}" if a.type else "")
            for e in c.get("/api/v1/events?" + q): print(f"#{e['seq']} {time.strftime('%m-%d %H:%M:%S', time.localtime(e['t']))} {e['severity']:7s} {e['type']:24s} t={e['task_id'] or '-'} w={e['worker_id'] or '-'} {json.dumps(e['data'], ensure_ascii=False)[:300]}")
        elif cmd == "submit":
            spec = json.loads(pathlib.Path(args[0]).read_text(encoding="utf-8"))
            for t in spec.get("tasks", []):
                if a.device_mode and not t.get("device_mode"): t["device_mode"] = a.device_mode
                DM.check(t.get("device_mode"))                       # refus local immediat (le coordinateur revalide : 400)
            out(c.post("/api/v1/experiments", spec))
        elif cmd == "task-ctl":
            v = args[2] if len(args) > 2 else None
            if v and args[1] == "init_from": v = json.loads(v)
            out(c.post(f"/api/v1/tasks/{args[0]}/control", {"action": args[1], "value": v, "why": a.notes}))
        elif cmd == "worker-ctl": out(c.post(f"/api/v1/workers/{args[0]}/control", {"action": args[1], "value": json.loads(args[2]) if len(args) > 2 else None}))
        elif cmd == "experiment-ctl": out(c.post(f"/api/v1/experiments/{args[0]}/control", {"action": args[1], "value": args[2] if len(args) > 2 else None, "why": a.notes}))
        elif cmd == "version-ctl": out(c.post(f"/api/v1/versions/{args[0]}/control", {"action": args[1], "value": json.loads(args[2]) if len(args) > 2 else None, "why": a.notes}))
        elif cmd == "enroll-tokens":
            for t in c.get("/api/v1/enroll-tokens"): print(f"{t['id']} {t['state']:8s} {t['label'][:24]:24s} machines {t['machines_active']}/{t['machines']} utilisations {t['uses_total']}  {t.get('token', '')}")
        elif cmd == "enroll-ctl": out(c.post(f"/api/v1/enroll-tokens/{args[0]}/control", {"action": args[1], "machines": a.machines}))
        elif cmd == "enroll-token": out(c.post("/api/v1/enroll-tokens", {"label": a.label, "uses": a.uses, "ttl_h": a.ttl_h, "canary": a.canary}))
        elif cmd == "release":
            if not a.key: sys.exit("--key <fichier de cle privee> requis (ofsi_dist.py keygen)")
            tmpdir = pathlib.Path(os.environ.get("TMPDIR", "/tmp")) / "ofsi_bundles"; bp, man = B.build(a.repo, a.commit, tmpdir, notes=a.notes)
            man = B.sign_manifest(man, pathlib.Path(a.key).read_text().strip())
            r = c.post("/api/v1/versions", {"manifest": man}); print("manifeste :", r)
            q = ("status=approved" if a.approve else "status=canary") + ("&auto_approve=0" if a.no_auto_approve else "&auto_approve=1")
            r = c._req("PUT", f"/api/v1/versions/{man['version']}/bundle?{q}", raw=bp.read_bytes()); print("bundle :", r, f"({man['size'] / 1024:.0f} Kio, {man['version']}, compat {man['compat']})")
        elif cmd == "upload":
            sha = sha256_file(args[0]); r = c.put_file(f"/api/v1/artifacts/{sha}?kind={a.kind}&name={pathlib.Path(args[0]).name}", args[0])
            if a.pin: c.post(f"/api/v1/artifacts/{sha}/pin", {"pinned": True})
            out({"sha": sha, **r})
        elif cmd == "download": c.download(f"/api/v1/artifacts/{args[0]}", args[1]); print("ok" if sha256_file(args[1]) == args[0] else "SHA-256 DIFFERENT")
        elif cmd == "aggregate": out(c.get(f"/api/v1/aggregate/{args[0]}"))
        elif cmd == "ack": out(c.post("/api/v1/events/ack", {"all": True} if a.all else {"seqs": [int(x) for x in args]}))
        elif cmd == "publish-flush": out(c.post("/api/v1/publish/flush"))
        elif cmd == "gc": out(c.post("/api/v1/gc"))
        else: sys.exit(f"commande inconnue : {cmd}\n{__doc__}")
    except HTTPError as e: sys.exit(f"erreur du coordinateur : {e}")
    except OSError as e: sys.exit(f"coordinateur injoignable : {e}")


if __name__ == "__main__":
    main()
