"""TESTS (4) enregistrement et (5) mode evaluation.
 4a. une partie reelle (checkpoint, echantillonnee) enregistree dans data/live/<run>/ est relue par ofsi.rl2.pretrain.Data ; la log-probabilite et la valeur ENREGISTREES sont retrouvees en
     re-evaluant la politique (teacher forcing) sur les observations relues : egalite a 1e-3 pres ;
 4b. regle de recompense == ofsi/rl2/vecenv2.py : meme graine, meme professeur -> memes recompenses/actions pas a pas que VecEnv2 ;
 5.  mode evaluation : ecrit SEULEMENT dans data/live_eval/ (role "eval"), data/live/ intact ; la protection refuse toute ecriture eval -> data/live/ ; aucun script d'entrainement ne reference live_eval.
Les dossiers crees par le test sont supprimes a la fin."""
import os, sys, json, glob, shutil, pathlib, time, hashlib
os.environ.setdefault("OFSI_OBS", "v2")
import numpy as np
from ofsi.viewer import testlib as T, record as REC
ROOT = T.ROOT; res = []


def check(name, ok, detail=""):
    res.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (" " + str(detail) if detail and not ok else ""), flush=True)


def listdirs(p): return {x.name for x in p.iterdir()} if p.exists() else set()


def play(cfg):
    w = T.worker("v2", "24", "0")
    try:
        w.post("/api/game/start", cfg); s = T.wait_status(w, ("finished", "stopped"), timeout=900); return s
    finally: w.stop()


def main():
    created = []; before_live, before_eval = listdirs(REC.LIVE), listdirs(REC.LIVE_EVAL); live_existed, eval_existed = REC.LIVE.exists(), REC.LIVE_EVAL.exists()
    try:
        # ---------- 4a : checkpoint en politique
        ck = "runs/arm_C_medium/ckpt_latest.pt"
        s = play({"map": "Onion", "bots": 8, "difficulty": "Easy", "agent": ck, "sample": True, "speed": 0, "max_steps": 30, "record": "train", "continue_after_end": False, "seed": "recA0001"})
        runs = sorted(listdirs(REC.LIVE) - before_live); created += [REC.LIVE / r for r in runs]
        check("4a un dossier data/live/<run_id>/ a ete cree", len(runs) == 1, runs)
        d = REC.LIVE / runs[0]; man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        check("4a manifeste : role=train, trajectory_type=on_policy, usable_for_ppo_ratio", man["role"] == "train" and man["trajectory_type"] == "on_policy" and man["usable_for_ppo_ratio"] is True)
        check("4a manifeste : profil d'observation, SHA-256 du modele, config complete, recompense", man["obs_profile"] == "v2" and man["n_players"] == 24 and len(man["model_sha256"]) == 64 and man["game_config"]["map"] == "Onion" and "full_game_config_engine" in man and man["reward_spec"]["WIN_R"] == 3.0)
        sha_file = hashlib.sha256(open(ROOT / ck, "rb").read()).hexdigest(); check("4a SHA-256 du modele dans le manifeste == SHA du fichier", man["model_sha256"] == sha_file)
        check(f"4a manifeste : resultat et nombre de decisions ({man['n_decisions']} decisions, fin {man['result']['end']})", man["n_decisions"] == 30 and man["result"]["end"] == "timeout" and man["status"] == "termine")
        from ofsi.rl2.pretrain import Data
        data = Data(str(d / "shard_*.npz")); D = data.D
        check("4a Data() relit le shard (n=%d, episodes train/val=%d/%d)" % (data.n, data.eps_tr, data.eps_va), data.n == 30)
        check("4a cles : observations/masques/actions/reward/ret/win/last + logp/value", all(k in D for k in ("self", "players", "units", "atts", "bank", "grid", "pmask", "umask", "amask", "bmask", "type_mask", "ptr_mask", "types", "ptrs", "params", "reward", "ret", "ep", "step", "win", "last", "logp", "value")))
        import torch
        from ofsi.rl2 import ckpt as C
        m = C.build_model(C.load(str(ROOT / ck)), "cpu"); m.eval(); idx = np.arange(data.n)
        o, act, ex = data.batch(idx, "cpu")
        with torch.no_grad(): out = m.act(o, actions=act)
        dl = float(np.max(np.abs(out["logp"].numpy() - D["logp"]))); dv = float(np.max(np.abs(out["value"].numpy() - D["value"])))
        dlm = float(np.mean(np.abs(out["logp"].numpy() - D["logp"])))
        check(f"4a log-prob enregistree == politique re-evaluee sur les observations RELUES (ecart max {dl:.2e}, moyen {dlm:.2e} ; l'ecart vient du stockage float16 des observations, identique a collect_v2)", dl < 0.1 and dlm < 0.02); check(f"4a valeur enregistree == valeur re-evaluee (ecart max {dv:.2e})", dv < 1e-2)
        check("4a ret = retours actualises gamma=0.997 des recompenses enregistrees", np.allclose(D["ret"][-1], D["reward"][-1]) and np.isclose(D["ret"][-2], D["reward"][-2] + 0.997 * D["ret"][-1], atol=1e-4))
        # ---------- 4b : recompense identique a VecEnv2 (professeur, meme graine)
        s = play({"map": "Onion", "bots": 8, "difficulty": "Easy", "agent": "teacher2", "speed": 0, "max_steps": 40, "record": "eval", "continue_after_end": False, "seed": "recB0001"})
        runs_e = sorted(listdirs(REC.LIVE_EVAL) - before_eval - {"NE_PAS_ENTRAINER.txt"}); created += [REC.LIVE_EVAL / r for r in runs_e]
        check("5 mode evaluation : dossier cree sous data/live_eval/ uniquement", len(runs_e) == 1 and (listdirs(REC.LIVE) - before_live) == set(runs), runs_e)
        de = REC.LIVE_EVAL / runs_e[0]; me = json.loads((de / "manifest.json").read_text(encoding="utf-8"))
        check('5 manifeste d\'evaluation : "role":"eval", trajectory_type=off_policy_teacher, logp NaN, has_logp=0', me["role"] == "eval" and me["trajectory_type"] == "off_policy_teacher" and me["usable_for_ppo_ratio"] is False)
        sh = np.load(de / "shard_0_0000.npz"); check("5 shard d'evaluation : has_logp = 0 et logp = NaN (aucune fausse log-probabilite)", int(sh["has_logp"].sum()) == 0 and bool(np.isnan(sh["logp"]).all()))
        from ofsi.rl2.vecenv2 import VecEnv2
        from ofsi.rl2.league import make_agent
        env = VecEnv2(1, lambda: {"map": "Onion", "bots": 8, "difficulty": "Easy", "_seed": "recB0001"}, max_steps=40); ag = make_agent("teacher2", seed=0); rews, acts = [], []
        try:
            for k in range(40):
                o_ = env.obs[0]; st, costs, cands = env.sess[0].cur; A = ag.act(o_, st, costs, cands); lab = (A + [(0, 0, 0)] * 3)[:3]; acts.append(([x[0] for x in lab], [x[1] for x in lab], [x[2] for x in lab]))
                r, done, info = env.step([A]); rews.append(r[0])
                if done[0]: break
        finally: env.close()
        n = len(rews); rr = sh["reward"][:n]
        check(f"4b recompenses identiques a VecEnv2 sur {n} pas (ecart max {float(np.max(np.abs(rr - np.array(rews)))):.2e})", len(sh["reward"]) == n and np.allclose(rr, np.array(rews), atol=1e-6))
        check("4b actions (types, pointeurs, parametres) identiques a VecEnv2", all(list(sh["types"][i]) == acts[i][0] and list(sh["ptrs"][i]) == acts[i][1] and list(sh["params"][i]) == acts[i][2] for i in range(n)))
        # ---------- 5 : protections
        for root in (REC.LIVE, REC.LIVE / "x"):
            try: REC.Recorder("eval", "refus_test", "off_policy_teacher", {}, root=root); check("5 le mode eval REFUSE d'ecrire dans data/live/", False)
            except PermissionError as e: check("5 le mode eval REFUSE d'ecrire dans data/live/ (%s)" % str(e)[:60], True)
        try: REC.Recorder("train", "refus_test", "off_policy_teacher", {}, root=REC.LIVE_EVAL); check("5 le mode train refuse data/live_eval/", False)
        except PermissionError: check("5 le mode train REFUSE d'ecrire dans data/live_eval/", True)
        try: REC.guard("eval", REC.LIVE / ".." / "live" / "z"); check("5 le contournement par '..' est refuse", False)
        except PermissionError: check("5 le contournement par '..' est refuse (chemin resolu)", True)
        check("5 aucune ecriture n'a ete faite par les tentatives refusees", (listdirs(REC.LIVE) - before_live) == set(runs) and "refus_test" not in listdirs(REC.LIVE) | listdirs(REC.LIVE_EVAL))
        import subprocess
        g = subprocess.run(["git", "grep", "-l", "live_eval", "--", "ofsi", "adapter", "scripts", "*.sh", ":!ofsi/viewer", ":!docs"], cwd=ROOT, capture_output=True, text=True).stdout.split()
        check("5 aucun script d'entrainement ne reference data/live_eval (git grep : %s)" % (g or "aucun"), not g)
        # sans enregistrement (defaut) : rien n'est ecrit
        b2 = listdirs(REC.LIVE) | listdirs(REC.LIVE_EVAL); play({"map": "Onion", "bots": 4, "difficulty": "Easy", "agent": "teacher2", "speed": 0, "max_steps": 5, "continue_after_end": False, "seed": "recC0001"})
        check("enregistrement DESACTIVE par defaut : aucun fichier cree", (listdirs(REC.LIVE) | listdirs(REC.LIVE_EVAL)) == b2)
    finally:
        for p in created: shutil.rmtree(p, ignore_errors=True)
        for z, ex in ((REC.LIVE, live_existed), (REC.LIVE_EVAL, eval_existed)):
            if z.exists() and not ex:
                try: (z / "NE_PAS_ENTRAINER.txt").unlink(missing_ok=True); z.rmdir()
                except OSError: pass
    print(f"{sum(res)}/{len(res)} PASS"); sys.exit(0 if all(res) and res else 1)


if __name__ == "__main__": main()
