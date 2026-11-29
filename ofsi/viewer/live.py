"""Partie en direct pour le visualiseur : UN moteur OpenFront officiel (demon Node), UN agent (checkpoint ou professeur), vue omnisciente + enregistrement optionnel.
IMPORTANT : ce module importe ofsi.rl2.space (profil d'observation lu dans OFSI_OBS a l'import) ; le processus qui l'importe DOIT avoir OFSI_OBS/OFSI_N_PLAYERS/OFSI_AGG fixes avant
(ofsi/viewer/server.py les fixe a partir de l'architecture du checkpoint puis lance worker.py comme sous-processus : un processus = un profil).
Rien n'est simule : chaque nombre publie vient du moteur (commande `viewer` du demon, adapter/viewer.mts) ; la regle de recompense est celle de ofsi/rl2/vecenv2.py (importee)."""
import sys, os, json, time, zlib, base64, random, threading, collections, pathlib, traceback
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
from ofsi.rl2 import space as S
from ofsi.rl2.env2 import Session
from ofsi.rl2.vecenv2 import potential, WIN_R, LOSS_R, SHAPE
from ofsi.rl2.league import NeuralAgent, make_agent
from ofsi.viewer import record as REC

try:
    import torch; torch.set_num_threads(int(os.environ.get("OFSI_VIEWER_THREADS", "1")))      # inference B=1 : 1 fil suffit et evite la contention avec le moteur/les autres processus (modifiable)
except Exception: pass
TICKS_PER_S = 10                         # le moteur simule 10 ticks par seconde de jeu
SPEEDS = (0.5, 1, 2, 4, 8, 16, 32, 64, 0)    # 0 = maximum (aucune pause artificielle)
RING = 900


class LiveNeural(NeuralAgent):
    """NeuralAgent + sorties de politique du modele (logp, valeur, entropie, actions brutes [M_SUB]) : meme decodage que ofsi/rl2/league.py."""
    def act(self, obs, st, costs, cands):
        T = self.torch
        with T.no_grad(), T.autocast(device_type="cuda", dtype=T.bfloat16, enabled=self.bf16): out = self.m.act(self.collate([obs], self.dev), greedy=not self.sample)
        self.last = {"types": out["types"][0].cpu().numpy(), "ptrs": out["ptrs"][0].cpu().numpy(), "params": out["params"][0].cpu().numpy(),
                     "logp": float(out["logp"][0]), "value": float(out["value"][0]), "entropy": float(out["entropy"][0])}
        A = []
        for k in range(S.M_SUB):
            t = int(out["types"][0, k])
            if t == S.T["STOP"]: break
            A.append((t, int(out["ptrs"][0, k]), int(out["params"][0, k])))
        return A


def agent_info(spec, seed, sample):
    """(agent, description) ; checkpoint -> LiveNeural (SHA-256 verifie par ckpt.load, architecture lue dans le checkpoint)."""
    if str(spec).endswith(".pt"):
        from ofsi.rl2 import ckpt as C
        p = pathlib.Path(spec); p = p if p.is_absolute() else ROOT / p
        pay = C.load(str(p)); arch = {**C.arch_from_state(pay["model"]), **(pay.get("arch") or {})}        # arch du checkpoint ; formes du state_dict pour les champs absents (anciens checkpoints)
        if int(arch["n_players"]) != S.N_PLAYERS or bool(arch["agg"]) != bool(S.AGG):
            raise RuntimeError(f"profil du processus (n_players={S.N_PLAYERS}, agg={S.AGG}) different de l'architecture du checkpoint {arch}")
        ag = LiveNeural(str(p), sample=sample, seed=seed)
        return ag, {"kind": "checkpoint", "path": str(p), "sha256": C.sha(str(p)), "arch": arch, "update": pay.get("update"), "env_steps": pay.get("env_steps"), "meta": pay.get("meta"), "sample": bool(sample)}
    return make_agent(spec, seed=seed), {"kind": "script", "name": spec}


def git_head():
    import subprocess
    try: return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5, cwd=ROOT).stdout.strip() or None
    except Exception: return None


class Live:
    def __init__(self):
        self.cond = threading.Condition(threading.RLock()); self.thread = None; self.reset_state()

    def reset_state(self):
        self.status = "idle"; self.cfg = None; self.error = None; self.seq = 0; self.ring = collections.deque(maxlen=RING); self.W = self.H = 0
        self.owners = None; self.units = {}; self.roster = {}; self.last = {}; self.terrain_z = None; self.meta = None; self.agent_sid = None
        self.decisions = collections.deque(maxlen=400); self.events = collections.deque(maxlen=800); self.paused = False; self.speed = 8; self.stop = False; self.jobs = []
        self.step = 0; self.tick = 0; self.perf = collections.deque(maxlen=120); self.episode = {"over": False}; self.agent_desc = None; self.recording = None; self.t_start = None
        self.sess = None; self.ep_info = None; self._pending = None; self._deadline = time.time()

    # ------------------------------------------------------------------ API (threads HTTP)
    def start(self, cfg):
        with self.cond:
            if self.thread and self.thread.is_alive():
                self.stop = True; self.cond.notify_all()
        if self.thread and self.thread.is_alive(): self.thread.join(timeout=30)
        with self.cond:
            self.reset_state(); self.cfg = cfg; self.status = "starting"; self.speed = cfg.get("speed", 8); self.paused = bool(cfg.get("start_paused", False))
            self.thread = threading.Thread(target=self._run, daemon=True); self.thread.start()

    def control(self, action, value=None):
        with self.cond:
            if action == "pause": self.paused = True
            elif action == "play": self.paused = False
            elif action == "speed":
                v = float(value); self.speed = v if v in SPEEDS else min(SPEEDS[:-1], key=lambda s: abs(s - v)) if v else 0
            elif action == "stop": self.stop = True
            else: return {"ok": False, "error": "action inconnue"}
            self.cond.notify_all(); return {"ok": True, "paused": self.paused, "speed": self.speed}

    def run_job(self, fn, timeout=120):
        """Execute `fn` DANS le thread de jeu (le demon n'est pas thread-safe), entre deux images."""
        ev = threading.Event(); box = {}
        with self.cond:
            if not self.thread or not self.thread.is_alive(): return {"error": "aucune partie active"}
            self.jobs.append((fn, ev, box)); self.cond.notify_all()
        if not ev.wait(timeout): return {"error": "delai depasse"}
        return box.get("res", {"error": box.get("err")})

    def state(self):
        with self.cond:
            return {"status": self.status, "error": self.error, "paused": self.paused, "speed": self.speed, "seq": self.seq, "tick": self.tick, "step": self.step, "cfg": self.cfg,
                    "agent": self.agent_desc, "agent_sid": self.agent_sid, "recording": self.recording, "episode": self.episode, "map": {"W": self.W, "H": self.H}, "uptime_s": (time.time() - self.t_start) if self.t_start else 0,
                    "perf": list(self.perf)[-30:], "speeds": list(SPEEDS), "obs_profile": S.OBS_PROFILE, "n_players": S.N_PLAYERS}

    def snapshot(self):
        with self.cond:
            if self.owners is None: return None
            return {"seq": self.seq, "meta": self.meta, "roster": list(self.roster.values()), "units": list(self.units.values()), "last": self.last, "decisions": list(self.decisions)[-200:], "events": list(self.events)[-300:],
                    "agent_sid": self.agent_sid, "state": self.state()}

    def owners_bytes(self):
        with self.cond:
            if self.owners is None: return None, 0
            return zlib.compress(self.owners.tobytes(), 1), self.seq

    def frames_since(self, since):
        with self.cond:
            if self.seq == 0: return None
            if self.ring and since < self.ring[0]["seq"] - 1: return {"resync": True, "seq": self.seq}
            fr = [f["json"] for f in self.ring if f["seq"] > since]
            return {"raw": "{\"seq\":%d,\"frames\":[%s]}" % (self.seq, ",".join(fr))}

    # ------------------------------------------------------------------ boucle de jeu
    def _service(self, block_while_paused=True):
        """Appele entre deux images : execute les tâches en attente ; bloque tant que la partie est en pause."""
        with self.cond:
            while True:
                while self.jobs:
                    fn, ev, box = self.jobs.pop(0)
                    try: box["res"] = fn()
                    except Exception as e: box["err"] = traceback.format_exc()[-800:]
                    ev.set()
                if self.stop or not (self.paused and block_while_paused): return
                self.status = "paused"; self.cond.wait(0.1)

    def _pace(self, ticks):
        if self.speed and self.speed > 0:
            target = self._deadline + ticks / TICKS_PER_S / self.speed; now = time.time()
            if target > now: time.sleep(min(target - now, 5.0)); self._deadline = target
            else: self._deadline = now
        else: self._deadline = time.time()

    def _publish(self, extra=None):
        e = self.sess.e; t0 = time.time(); f = e.call("viewer", op="frame"); t1 = time.time()
        with self.cond:
            if f.get("resync") and self.owners is not None:                # le demon a perdu son etat (restore/nouveau runner) : on recharge la base complete
                o = e.call("viewer", op="owners"); self.owners = np.frombuffer(zlib.decompress(base64.b64decode(o["ownersZ"])), np.uint16).copy()
            if f["nTiles"]:
                raw = zlib.decompress(base64.b64decode(f["tilesZ"])); n = f["nTiles"]; idx = np.frombuffer(raw, np.uint32, n); val = np.frombuffer(raw, np.uint16, n, offset=4 * n); self.owners[idx] = val
            for p in f["newPlayers"]: self.roster[p["sid"]] = p
            for row in f["unitsUp"]: self.units[row[0]] = row
            for uid in f["unitsDel"]: self.units.pop(uid, None)
            self.tick = f["tick"]; self.seq += 1
            self.last = {k: f[k] for k in ("tick", "spawnPhase", "players", "alliances", "embargoes", "attacks", "targets", "unitCounts", "nUnits", "win", "error")}
            if self.agent_sid is None:
                for p in f["newPlayers"]:
                    if p.get("clientID") == self.sess.cid: self.agent_sid = p["sid"]
            for ev_ in f["events"]: self.events.append(ev_)
            out = {"seq": self.seq, "step": self.step, "tick": f["tick"], "spawnPhase": f["spawnPhase"], "nTiles": f["nTiles"], "tilesZ": f["tilesZ"], "newPlayers": f["newPlayers"], "players": f["players"], "alliances": f["alliances"],
                   "embargoes": f["embargoes"], "attacks": f["attacks"], "targets": f["targets"], "unitsUp": f["unitsUp"], "unitsDel": f["unitsDel"], "unitCounts": f["unitCounts"], "nUnits": f["nUnits"], "win": f["win"],
                   "events": f["events"], "eventsDropped": f["eventsDropped"], "error": f["error"], "perf": {"viewer_ms": round((time.time() - t0) * 1000, 1), "daemon_ms": round((t1 - t0) * 1000, 1)}}
            if extra: out.update(extra)
            if extra and extra.get("decision"): self.decisions.append(extra["decision"])
            if self._pending is not None: out["effect"] = self._pending; self.decisions.append({"effect_of_step": self._pending["step"], **self._pending}); self._pending = None
            js = json.dumps(out, separators=(",", ":")); self.ring.append({"seq": self.seq, "json": js}); self.perf.append(out["perf"]["viewer_ms"]); self.cond.notify_all()
        return f

    def _agent_row(self, f):
        for r in f["players"]:
            if r[0] == self.agent_sid: return r
        return None

    def _describe(self, A, st, cands, intents_all):
        """Decisions de l'IA en clair (type, cible, parametre) a partir des intents REELLEMENT envoyes au moteur."""
        by_id = {p["id"]: p for p in self.roster.values()}; out = []
        for (t, ptr, par), it in zip(A, intents_all):
            d = {"type": S.TYPES[t], "ptr": int(ptr), "param": int(par) if par is not None else None, "frac": float(S.FRACS[par]) if (par is not None and S.USES_PARAM[t]) else None, "intent": it, "sent": it is not None}
            tid = None if it is None else (it.get("targetID") or it.get("recipient") or it.get("requestor") or it.get("target"))
            if tid in by_id: d["target_sid"] = by_id[tid]["sid"]; d["target_name"] = by_id[tid]["displayName"] or by_id[tid]["name"]
            if it and it.get("tile") is not None: d["tile"] = int(it["tile"]); d["xy"] = [int(it["tile"]) % self.W, int(it["tile"]) // self.W]
            if it and it.get("dst") is not None: d["tile"] = int(it["dst"]); d["xy"] = [int(it["dst"]) % self.W, int(it["dst"]) // self.W]
            out.append(d)
        return out

    def _run(self):
        cfg = self.cfg; sess = None; rec = None; end = None; win = False; info = {}
        try:
            seed = cfg.get("seed") or "v" + "".join(random.Random().choice("0123456789abcdef") for _ in range(8))
            de, max_steps = int(cfg.get("decide_every", 20)), int(cfg.get("max_steps", 1500))
            mcfg = {"map": cfg["map"], "bots": cfg.get("bots", 0), "difficulty": cfg.get("difficulty", "Easy")}
            for k in ("nations", "profile", "compact", "overtime"):
                if cfg.get(k) is not None: mcfg[k] = cfg[k]
            agent, desc = agent_info(cfg.get("agent", "teacher2"), cfg.get("agent_seed", 0), bool(cfg.get("sample", True)))
            sess = Session(de, max_steps); self.sess = sess; self.agent_desc = desc
            obs = sess.start(mcfg, seed); self.t_start = time.time()
            init = sess.e.call("viewer", op="init")
            terrain_z = base64.b64decode(init["terrainZ"]); owners = np.frombuffer(zlib.decompress(base64.b64decode(init["ownersZ"])), np.uint16).copy()
            with self.cond:
                self.W, self.H = init["W"], init["H"]; self.owners = owners; self.terrain_z = terrain_z
                for p in init["players"]:
                    self.roster[p["sid"]] = p
                    if p.get("clientID") == sess.cid: self.agent_sid = p["sid"]
                self.meta = {"W": init["W"], "H": init["H"], "config": init["config"], "unitTypes": init["unitTypes"], "playerCols": init["playerCols"], "unitCols": init["unitCols"], "numLandTiles": init["numLandTiles"],
                             "terrainBits": init["terrainBits"], "types": S.TYPES, "fracs": [float(x) for x in S.FRACS], "seed": seed, "game_cfg": mcfg, "decide_every": de, "max_steps": max_steps}
            run_id = time.strftime("%Y%m%d_%H%M%S") + "_" + "".join(c if c.isalnum() else "" for c in cfg["map"])[:12] + "_" + seed[-4:]
            role = {"train": "train", "eval": "eval"}.get(cfg.get("record", "off"))
            if role:
                kind = "off_policy_teacher" if desc["kind"] == "script" else ("on_policy" if desc["sample"] else "off_policy_greedy")
                rec = REC.Recorder(role, run_id, kind, {"agent": desc, "game_config": mcfg, "seed": seed, "decide_every": de, "max_steps": max_steps, "full_game_config_engine": init["config"],
                                                         "reward_spec": {"source": "ofsi/rl2/vecenv2.py", "WIN_R": WIN_R, "LOSS_R": LOSS_R, "SHAPE": SHAPE, "potential": "tuiles / (terre * seuil victoire reel du moteur)"},
                                                         "repo_git_head": git_head(), "model_sha256": desc.get("sha256"), "launched_from": "ofsi/viewer (dashboard)"})
                self.recording = {"role": role, "dir": str(rec.dir), "trajectory_type": kind, "run_id": run_id}
            self.status = "running"; self._deadline = time.time(); self.ep_info = {"seed": seed}
            self._publish({"hello": True}); pot_prev = 0.0; steps = 0; ep_ret = 0.0; self.episode = {"over": False}
            while not self.stop:
                self._service()
                if self.stop: break
                self.status = "running"; st, costs, cands = sess.cur
                tdec = time.time(); A = agent.act(obs, st, costs, cands) if obs is not None else []; dt_agent = time.time() - tdec
                lab = (A + [(0, 0, 0)] * S.M_SUB)[:S.M_SUB]; pol = getattr(agent, "last", None) if desc["kind"] == "checkpoint" else None
                intents, shown = [], []
                for t, ptr, par in A[:S.M_SUB]:
                    try: it = S.decode(t, ptr, par, st, cands, st["units"])
                    except Exception: it = None; sess.invalid_exec += 1
                    sess.exec_n += 1
                    if it is not None: it["clientID"] = sess.cid; intents.append(it)
                    shown.append(it)
                was_spawn = bool(sess.last["state"].get("spawnPhase")); ticks = 1 if was_spawn else de
                ft = de if not self.speed or self.speed >= 32 else max(1, min(5, de)); chunks = [ft] * (ticks // ft) + ([ticks % ft] if ticks % ft else []) or [ticks]
                row0 = self._agent_row({"players": self.last["players"]}) if self.last else None
                dec = {"step": steps, "tick": self.tick, "spawn": was_spawn, "actions": self._describe(A[:S.M_SUB], st, cands, shown), "n_sent": len(intents), "agent_ms": round(dt_agent * 1000, 1),
                       "policy": ({"logp": pol["logp"], "value": pol["value"], "entropy": pol["entropy"]} if pol else None), "agent_alive": obs is not None}
                ok = True; r = None; self.step = steps
                for ci, n in enumerate(chunks):
                    if ci == len(chunks) - 1: r = sess.e.call("step_state", ticks=n, intents=intents if ci == 0 else [], agent=0, maxPlayers=S.N_PLAYERS); ok = ok and r["ok"]
                    else: rr = sess.e.step(n, intents if ci == 0 else None); ok = ok and rr.get("ok", False)
                    f = self._publish({"decision": dec} if ci == 0 else None); self._pace(n); self._service()
                    if self.stop: break
                if self.stop or r is None: break
                sess.last = r; sess.step_i += 1; steps += 1; stt = r["state"]; ended = None; win = False
                if not r["ok"] or not ok: ended = "engine_error"
                if was_spawn and not ended:
                    while True:                                                                      # fin de la phase d'apparition (identique a Session.spawn_wait, avec images intermediaires)
                        rr = sess.e.step(10)
                        self._publish(); self._pace(10); self._service()
                        if self.stop or not rr.get("spawnPhase", False): break
                    if self.stop: break
                    r = sess.e.step_state(0); sess.last = r; sess.step_i = 0; stt = r["state"]
                    if "self" not in stt: ended = "spawn_failed"
                alive = "self" in stt and stt["self"]["alive"]; wid = r.get("winner"); me = stt["self"]["id"] if "self" in stt else None
                if wid is not None: win = (wid == me); ended = "win" if win else "loss_winner_other"
                elif not alive and not stt.get("spawnPhase"): ended = "dead"
                elif steps >= max_steps: ended = "timeout"
                pot = potential(stt) if not stt.get("spawnPhase") else 0.0
                rew = SHAPE * (pot - pot_prev) + (WIN_R if win else LOSS_R if ended in ("dead", "loss_winner_other") else 0.0); pot_prev = pot; ep_ret += rew
                if rec is not None and obs is not None:
                    if pol: rec.add(obs, pol["types"], pol["ptrs"], pol["params"], rew, pol["logp"], pol["value"], pol["entropy"])
                    else: rec.add(obs, [x[0] for x in lab], [x[1] for x in lab], [x[2] for x in lab], rew)
                row1 = self._agent_row({"players": self.last["players"]}) if self.last else None
                eff = {"step": dec["step"], "reward": round(rew, 5), "potential": round(pot, 5), "dTiles": (row1[2] - row0[2]) if row0 and row1 else None, "dTroops": (row1[3] - row0[3]) if row0 and row1 else None,
                       "dGold": (row1[4] - row0[4]) if row0 and row1 else None, "tiles": row1[2] if row1 else None, "troops": row1[3] if row1 else None, "gold": row1[4] if row1 else None, "ended": ended}
                self._pending = eff                                                                  # attache a la PROCHAINE image publiee (observation de l'effet)
                if ended:
                    end = ended; info = {"steps": steps, "tick": r["tick"], "progress": pot, "return": ep_ret}
                    with self.cond: self.episode = {"over": True, "end": end, "win": win, "steps": steps, "tick": r["tick"], "return": round(ep_ret, 4)}
                    self._publish({"episode_end": end})
                    break
                obs = sess.observe()
            if end is None: end = "stopped"; info = {"steps": steps, "tick": self.tick}
            if rec is not None: rec.finalize(end, win, info)
            # apres la fin de l'episode d'apprentissage, on laisse la partie se terminer (observation seule) tant que l'utilisateur n'arrete pas
            ft = 20
            while not self.stop and cfg.get("continue_after_end", True) and end not in ("stopped", "engine_error", "spawn_failed") and self.last.get("win", {}).get("winner") is None and self.tick < cfg.get("post_max_ticks", 60000):
                self._service(); rr = sess.e.step(ft)
                if not rr.get("ok", True): break
                self._publish({"post_episode": True}); self._pace(ft)
            with self.cond: self.status = "finished" if not self.stop else "stopped"
        except Exception:
            err = traceback.format_exc()
            with self.cond: self.status = "error"; self.error = err[-2500:]
            try:
                if rec is not None: rec.finalize("engine_error", False, {"error": err[-500:]})
            except Exception: pass
        finally:
            with self.cond: self.cond.notify_all()
            try:
                if sess is not None: sess.close()
            except Exception: pass
