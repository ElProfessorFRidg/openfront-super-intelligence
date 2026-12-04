"""Environnement vectorise v2 : N sessions (un processus moteur chacune), pas concurrent par threads, reset automatique.
Recompense : terminale cle sur la victoire (+3 / -1 / 0) + faconnage potentiel sur la progression vers le seuil de victoire REEL du moteur.
STR-043 : la forme HISTORIQUE (shape_gamma=None) est SHAPE*(Phi_next - Phi_prev) SANS actualisation et avec le potentiel de l'etat terminal conserve : elle n'est PAS strictement invariante pour gamma<1 (l'ancien commentaire « invariance de politique » etait inexact). L'option shape_gamma=gamma (ppo2 --shape-gamma-match) applique la forme standard gamma*Phi(next) - Phi(prev) avec Phi(terminal)=0 (troncature : Phi conserve, amorcage par la valeur)."""
import random
from concurrent.futures import ThreadPoolExecutor
from ofsi.rl2.env2 import Session
from ofsi.rl2 import space as S

WIN_R, LOSS_R, SHAPE = 3.0, -1.0, 3.0


import math, os
REWARD_MODE = os.environ.get("OFSI_REWARD", "linear")      # "linear" (historique) | "log" : progression LOGARITHMIQUE, independante de la taille de carte (le lineaire donnait <= 0,02 sur World : signal negligeable)


def potential(st):
    if "self" not in st: return 0.0
    w = st.get("win") or {}; land = max(1, w.get("landTiles") or 1); thr = (w.get("thresholdTenths") or 800) / 1000.0
    if REWARD_MODE == "log": return min(1.2, math.log1p(st["self"]["tiles"]) / math.log1p(land * thr))
    return min(1.2, st["self"]["tiles"] / (land * thr))


def shaped_reward(pot_prev, pot_next, shape_gamma, true_terminal):
    """Terme de faconnage : None = historique (non actualise) ; sinon gamma*Phi(next)-Phi(prev) avec Phi(terminal vrai)=0 (invariance de politique pour l'objectif actualise, Ng et al. 1999)."""
    if shape_gamma is None: return SHAPE * (pot_next - pot_prev)
    return SHAPE * (shape_gamma * (0.0 if true_terminal else pot_next) - pot_prev)


def episode_seed(ns, counter):
    """Graine MOTEUR d'un episode : espace de noms (run/graine/reprise/processus) + compteur local. STR-042 : deux processus ou une reprise ne doivent jamais produire la meme chaine."""
    return f"{ns}{counter:08d}"


class VecEnv2:
    def __init__(self, n, cfg_fn, max_steps=1500, decide_every=20, seed_ns="w", shape_gamma=None):
        self.n, self.cfg_fn, self.max_steps, self.seed_ns, self.shape_gamma = n, cfg_fn, max_steps, seed_ns, shape_gamma
        self.sess = [Session(decide_every, max_steps) for _ in range(n)]; self.counter = 0
        self.pool = ThreadPoolExecutor(max_workers=n); self.pot = [0.0] * n; self.ep_ret = [0.0] * n; self.steps = [0] * n
        self.end_hook = None                      # facultatif : fn(i, sess, info) appelee AVANT la remise a zero d'une partie terminee (images finales des replays)
        self.obs = list(self.pool.map(self._start, range(n)))

    def _start(self, i):
        self.counter += 1; cfg = self.cfg_fn(); sess = self.sess[i]
        o = sess.start(cfg, cfg.get("_seed") or episode_seed(self.seed_ns, self.counter)); sess.cfg = cfg; self.pot[i] = 0.0; self.ep_ret[i] = 0.0; self.steps[i] = 0
        return o

    def _one(self, i, actions):
        sess = self.sess[i]; was_spawn = bool(sess.last["state"].get("spawnPhase"))
        r = sess.apply(actions); self.steps[i] += 1; st = r["state"]; ended = None; win = False
        if not r["ok"]: ended = "engine_error"
        if was_spawn and not ended:
            sess.spawn_wait(); st = sess.last["state"]; r = sess.last
            if "self" not in st: ended = "spawn_failed"
        alive = "self" in st and st["self"]["alive"]
        wid = r.get("winner"); me = st["self"]["id"] if "self" in st else None
        if wid is not None: win = (wid == me); ended = "win" if win else "loss_winner_other"
        elif not alive and not st.get("spawnPhase"): ended = "dead"
        elif self.steps[i] >= self.max_steps: ended = "timeout"
        sess.post, sess.post_ok = st, bool(r["ok"])          # etat apres la fenetre de decision (inspecteur de traces)
        pot = potential(st) if not st.get("spawnPhase") else 0.0
        rew = shaped_reward(self.pot[i], pot, self.shape_gamma, ended in ("win", "dead", "loss_winner_other")) + (WIN_R if win else LOSS_R if ended in ("dead", "loss_winner_other") else 0.0)
        self.pot[i] = pot; self.ep_ret[i] += rew; info = None
        if ended:
            info = {"end": ended, "win": win, "ret": self.ep_ret[i], "steps": self.steps[i], "cfg": sess.cfg, "tick": r["tick"], "progress": pot}
            if ended == "timeout" and alive: info["final_obs"] = sess.observe()          # TRONCATURE (pas une vraie fin) : l'etat final sert a amorcer la valeur (ppo2) au lieu de valoir 0
            if self.end_hook is not None and ended != "engine_error":
                try: self.end_hook(i, sess, info)
                except Exception: pass
            if ended == "engine_error":
                sess.close(); self.sess[i] = Session(sess.de, sess.max_steps)
            return rew, True, info, self._start(i)
        return rew, False, None, sess.observe()

    def step(self, actions_list):
        res = list(self.pool.map(lambda a: self._one(*a), list(enumerate(actions_list))))
        self.obs = [r[3] for r in res]
        return [r[0] for r in res], [r[1] for r in res], [r[2] for r in res]

    def close(self):
        for s in self.sess: s.close()
        self.pool.shutdown(wait=False)
