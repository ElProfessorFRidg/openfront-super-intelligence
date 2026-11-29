"""TEST profils d'observation : le superviseur lit `arch.n_players`/`arch.agg` du checkpoint, fixe OFSI_OBS (v2 = 24 joueurs, v3 = 64 + resume agrege) dans le processus de jeu AVANT l'import de ofsi.rl2.space,
relance le processus quand le profil change, et l'enregistrement porte le bon profil. Un checkpoint v3 de TEST (poids ALEATOIRES, jamais entraine : sert uniquement a verifier les dimensions) est cree sous data/_viewer_test/ puis supprime.
Usage : python -m ofsi.viewer.test_profiles"""
import os, sys, json, shutil, subprocess, pathlib, time
from ofsi.viewer import testlib as T, record as REC
ROOT = T.ROOT; res = []
TMP = ROOT / "data" / "_viewer_test"


def check(name, ok, detail=""): res.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (" " + str(detail) if detail and not ok else ""), flush=True)


def main():
    before = {x.name for x in REC.LIVE.iterdir()} if REC.LIVE.exists() else set(); live_existed = REC.LIVE.exists(); TMP.mkdir(parents=True, exist_ok=True)
    try:
        code = "from ofsi.rl2.model import PolicyV2; from ofsi.rl2 import ckpt as C; import torch; torch.manual_seed(0); m=PolicyV2(); C.save(r'%s', {'model': m.state_dict(), 'arch': m.arch, 'update': 0, 'env_steps': 0}, keep=0); print(m.arch)" % (TMP / "v3_random.pt")
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env={**os.environ, "OFSI_OBS": "v3"}, capture_output=True, text=True); print("ckpt de test v3 :", out.stdout.strip(), out.stderr[-200:])
        srv = T.Proc("ofsi.viewer.server", args=("--no-browser",)); cfg = dict(map="Onion", bots=6, difficulty="Easy", speed=0, max_steps=12, continue_after_end=False)
        try:
            p = srv.get("/api/viewer/profile?ckpt=data/_viewer_test/v3_random.pt"); check(f"le serveur lit l'architecture : n_players={p.get('n_players')}, agg={p.get('agg')} -> OFSI_OBS={p.get('env', {}).get('OFSI_OBS')}", p["n_players"] == 64 and p["agg"] is True and p["env"]["OFSI_OBS"] == "v3")
            p2 = srv.get("/api/viewer/profile?ckpt=runs/arm_C_medium/ckpt_latest.pt"); check(f"checkpoint v2 : n_players={p2['n_players']} -> OFSI_OBS={p2['env']['OFSI_OBS']}", p2["n_players"] == 24 and p2["env"]["OFSI_OBS"] == "v2")
            r = srv.post("/api/game/start", {**cfg, "agent": "runs/arm_C_medium/ckpt_latest.pt", "seed": "prof0001"}); s = T.wait_status(srv, ("finished", "stopped"), timeout=300)
            check(f"partie v2 : processus de jeu en profil {s['obs_profile']}, {s['n_players']} joueurs observes", s["obs_profile"] == "v2" and s["n_players"] == 24 and s["status"] == "finished", s.get("error"))
            r = srv.post("/api/game/start", {**cfg, "agent": "data/_viewer_test/v3_random.pt", "seed": "prof0002", "record": "train"}); check("demarrage v3 accepte (processus relance)", "error" not in r, r)
            s = T.wait_status(srv, ("finished", "stopped"), timeout=300)
            check(f"partie v3 : processus de jeu en profil {s['obs_profile']}, {s['n_players']} joueurs observes", s["obs_profile"] == "v3" and s["n_players"] == 64 and s["status"] == "finished", s.get("error"))
            rec = s["recording"]; d = pathlib.Path(rec["dir"]); man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
            check(f"manifeste v3 : obs_profile={man['obs_profile']}, n_players={man['n_players']}, agg={man['agg']}, s_dim={man['s_dim']}, type={man['trajectory_type']}", (man["obs_profile"], man["n_players"], man["agg"], man["s_dim"]) == ("v3", 64, True, 56) and man["trajectory_type"] == "on_policy")
            rd = subprocess.run([sys.executable, "-c", f"from ofsi.rl2.pretrain import Data; d=Data(r'{d}/shard_*.npz'); print('LU', d.n, d.D['players'].shape)"], cwd=ROOT, env={**os.environ, "OFSI_OBS": "v3"}, capture_output=True, text=True)
            check("Data() sous OFSI_OBS=v3 relit le shard v3 : " + rd.stdout.strip(), rd.stdout.startswith("LU") and "(64" not in rd.stdout[:3] and "64," in rd.stdout, rd.stderr[-300:])
            rd2 = subprocess.run([sys.executable, "-c", f"from ofsi.rl2.pretrain import Data; Data(r'{d}/shard_*.npz')"], cwd=ROOT, env={**os.environ, "OFSI_OBS": "v2"}, capture_output=True, text=True)
            check("Data() sous OFSI_OBS=v2 REFUSE le shard v3 (jamais de melange de profils)", rd2.returncode != 0 and "profil d'observation incompatible" in (rd2.stderr + rd2.stdout), rd2.stderr[-200:])
            r = srv.post("/api/game/start", {**cfg, "agent": "runs/arm_C_medium/ckpt_latest.pt", "seed": "prof0003"}); s = T.wait_status(srv, ("finished", "stopped"), timeout=300)
            check(f"retour en v2 : processus relance en profil {s['obs_profile']}", s["obs_profile"] == "v2" and s["n_players"] == 24)
        finally: srv.stop()
        # processus v2 force a charger un checkpoint v3 : erreur explicite, jamais de lecture silencieuse
        w = T.worker("v2", "24", "0")
        try:
            w.post("/api/game/start", {**cfg, "agent": "data/_viewer_test/v3_random.pt", "seed": "prof0004"}); time.sleep(8); s = w.get("/api/game/state")
            check("worker v2 + checkpoint v3 : erreur explicite (pas de partie silencieuse) : " + str(s.get("error"))[-110:].replace("\n", " "), s["status"] == "error" and "profil du processus" in (s["error"] or ""))
        finally: w.stop()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
        if REC.LIVE.exists():
            for x in list(REC.LIVE.iterdir()):
                if x.name not in before: shutil.rmtree(x, ignore_errors=True)
            if not live_existed:
                try: REC.LIVE.rmdir()
                except OSError: pass
    print(f"{sum(res)}/{len(res)} PASS"); sys.exit(0 if all(res) and res else 1)


if __name__ == "__main__": main()
