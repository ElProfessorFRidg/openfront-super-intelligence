"""Environnement vectorise d'AUTO-JEU (MISSION §28) : dans chaque moteur, l'apprenant (siege 0) joue contre un adversaire NEURONAL GELE (siege 1) en plus des bots.
Meme interface que VecEnv2 (obs, step -> (rewards, dones, infos), sess, close), donc utilisable tel quel par ppo2.py. Seules les transitions du siege 0 sont retournees.
Recompense du siege 0 identique a VecEnv2 (victoire +3 / defaite -1 + faconnage par potentiel). L'episode se termine quand l'apprenant gagne, meurt, ou qu'un autre joueur gagne."""
import random
from concurrent.futures import ThreadPoolExecutor
from ofsi.rl2.env2_multi import MultiSession
from ofsi.rl2.vecenv2 import potential, WIN_R, LOSS_R, SHAPE
from ofsi.rl2.league import NeuralAgent


def selfplay_seed(ns, counter):
    return f"{ns}sp{counter:08d}"      # ns='' : format legacy sp%08d


class VecSelfPlay2:
    def __init__(self, n, cfg_fn, opp_ckpt, max_steps=1500, decide_every=20, opp_sample=True, seed_ns=""):
        self.seed_ns = seed_ns      # STR-083 B : namespace de graines moteur ('' = legacy sp%08d, collisions possibles entre runs/reprises)
        self.n, self.cfg_fn, self.max_steps = n, cfg_fn, max_steps; self.ms = [MultiSession(2, decide_every, max_steps) for _ in range(n)]
        self.sess = [m.views[0] for m in self.ms]; self.opp = NeuralAgent(opp_ckpt, sample=opp_sample); self.pool = ThreadPoolExecutor(max_workers=n)
        self.pot = [0.0] * n; self.ep_ret = [0.0] * n; self.steps = [0] * n; self.cfg = [None] * n; self.all_obs = [None] * n; self.counter = 0
        self.obs = list(self.pool.map(self._start, range(n)))

    def _start(self, i):
        self.counter += 1; cfg = self.cfg_fn(); self.cfg[i] = cfg; obs = self.ms[i].start(cfg, cfg.get("_seed") or selfplay_seed(self.seed_ns, self.counter)); self.all_obs[i] = obs
        self.pot[i] = 0.0; self.ep_ret[i] = 0.0; self.steps[i] = 0; return obs[0]

    def _one(self, i, actions):
        m = self.ms[i]; o1 = self.all_obs[i][1]
        opp = self.opp.act(o1, *m.views[1].cur) if o1 is not None else []                 # l'adversaire gele joue (echantillonne)
        obs, info = m.step([actions, opp]); self.all_obs[i] = obs; self.steps[i] += 1; s0 = info["status"][0]; st0 = m.views[0].last["state"]
        win = bool(s0["win"]); ended = None
        if win: ended = "win"
        elif s0["end"] == "loss_winner_other": ended = "loss_winner_other"
        elif s0["end"] == "dead": ended = "dead"                                            # l'apprenant est mort : fin d'episode pour lui meme si l'adversaire joue encore
        elif info["done"] or self.steps[i] >= self.max_steps: ended = "timeout"
        pot = potential(st0) if not st0.get("spawnPhase") else 0.0
        rew = SHAPE * (pot - self.pot[i]) + (WIN_R if win else LOSS_R if ended in ("dead", "loss_winner_other") else 0.0); self.pot[i] = pot; self.ep_ret[i] += rew
        if ended:
            inf = {"end": ended, "win": win, "ret": self.ep_ret[i], "steps": self.steps[i], "cfg": self.cfg[i], "tick": info["tick"], "progress": pot}
            return rew, True, inf, self._start(i)
        return rew, False, None, obs[0]

    def step(self, actions_list):
        res = list(self.pool.map(lambda a: self._one(*a), list(enumerate(actions_list)))); self.obs = [r[3] for r in res]
        return [r[0] for r in res], [r[1] for r in res], [r[2] for r in res]

    def close(self):
        for m in self.ms: m.close()
        self.pool.shutdown(wait=False)
