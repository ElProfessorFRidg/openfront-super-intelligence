"""Apprentissage en temps reel SANS toucher aux poids du reseau (MISSION §30) : etats adaptatifs mis a jour a chaque observation (lois Beta avec oubli, regression logistique en ligne),
evalues en SEQUENTIEL (chaque prediction est faite AVANT de voir l'issue : « prequential »). Sert a mesurer (a) l'adaptation au sein d'une partie, (b) le transfert entre parties, (c) la reaction a un changement de distribution.
Un evenement : {"type": "BOT|NATION|HUMAN", "rel": 0..3, "ratio": float, "border": bool, "ok": 0|1}."""
import math, random
import numpy as np

TYPES = ("BOT", "NATION", "HUMAN")


class Const:
    name = "P0 constante 0,5 (sans apprentissage)"
    def __init__(self, p=0.5): self.p = p
    def new_game(self): pass
    def predict(self, ev, pid=None): return self.p
    def update(self, ev, ok, pid=None): pass


class GlobalBeta:
    """Taux d'acceptation global appris dans la partie (reinitialise a chaque partie)."""
    def __init__(self, carry=False, gamma=1.0, prior=(1.0, 1.0)): self.carry, self.g, self.prior = carry, gamma, prior; self.name = f"{'P1c' if carry else 'P1'} global {'transfere' if carry else 'dans la partie'}" + (f" (oubli {gamma})" if gamma < 1 else ""); self.ab = list(prior)
    def new_game(self):
        if not self.carry: self.ab = list(self.prior)
    def predict(self, ev, pid=None): return self.ab[0] / (self.ab[0] + self.ab[1])
    def update(self, ev, ok, pid=None): self.ab[0] = self.g * self.ab[0] + ok; self.ab[1] = self.g * self.ab[1] + (1 - ok)


class TypeBeta:
    """Une loi Beta par type d'adversaire ; `carry` : conservee d'une partie a l'autre (transfert) ; `gamma` < 1 : oubli (changement de distribution) ; `per_player` : hierarchique (loi individuelle regularisee vers celle du type)."""
    def __init__(self, carry=False, gamma=1.0, per_player=False, k=2.0, prior=(1.0, 1.0)):
        self.carry, self.g, self.pp, self.k, self.prior = carry, gamma, per_player, k, prior; self.T = {t: list(prior) for t in TYPES}; self.P = {}
        self.name = ("P3" if per_player else "P2") + " " + ("type+joueur" if per_player else "par type") + (" transfere" if carry else " dans la partie") + (f" (oubli {gamma})" if gamma < 1 else "")
    def new_game(self):
        if not self.carry: self.T = {t: list(self.prior) for t in TYPES}
        self.P = {}
    def _m(self, t): a, b = self.T[t]; return a / (a + b)
    def predict(self, ev, pid=None):
        m = self._m(ev["type"])
        if not self.pp or pid not in self.P: return m
        a, b = self.P[pid]; return (a + self.k * m) / (a + b + self.k)
    def update(self, ev, ok, pid=None):
        a = self.T[ev["type"]]; a[0] = self.g * a[0] + ok; a[1] = self.g * a[1] + (1 - ok)
        if self.pp: pb = self.P.setdefault(pid, [0.0, 0.0]); pb[0] += ok; pb[1] += 1 - ok


class OnlineLogistic:
    """Regression logistique en ligne (descente de gradient stochastique) sur le contexte (type, relation, ratio de troupes, frontiere) ; poids conserves entre parties (`carry`)."""
    def __init__(self, carry=True, lr=0.15, l2=1e-3): self.carry, self.lr, self.l2 = carry, lr, l2; self.w = np.zeros(1 + 3 + 4 + 2); self.name = "P5 logistique contextuelle " + ("transferee" if carry else "dans la partie")
    def new_game(self):
        if not self.carry: self.w = np.zeros_like(self.w)
    def x(self, ev):
        v = np.zeros_like(self.w); v[0] = 1; v[1 + TYPES.index(ev["type"])] = 1; v[4 + int(ev["rel"])] = 1; v[8] = ev["ratio"] / 4.0; v[9] = float(ev["border"]); return v
    def predict(self, ev, pid=None): return 1.0 / (1.0 + math.exp(-float(self.w @ self.x(ev))))
    def update(self, ev, ok, pid=None): x = self.x(ev); p = 1.0 / (1.0 + math.exp(-float(self.w @ x))); self.w += self.lr * ((ok - p) * x - self.l2 * self.w)


def prequential(games, predictor):
    """games : liste de listes d'evenements (ordre chronologique). Retourne [(game_idx, rang_dans_la_partie, p_predite, issue)]."""
    out = []
    for g, evs in enumerate(games):
        predictor.new_game()
        for r, ev in enumerate(evs):
            p = min(max(predictor.predict(ev, ev.get("pid")), 1e-3), 1 - 1e-3); out.append((g, r, p, ev["ok"])); predictor.update(ev, ev["ok"], ev.get("pid"))
    return out


def brier(rows): return float(np.mean([(p - y) ** 2 for _, _, p, y in rows])) if rows else float("nan")
def logloss(rows): return float(np.mean([-(y * math.log(p) + (1 - y) * math.log(1 - p)) for _, _, p, y in rows])) if rows else float("nan")


def bootstrap_diff(rows_a, rows_b, n=2000, seed=0):
    """IC95 (bootstrap PAR PARTIE) de brier(a) - brier(b) ; negatif = a meilleur. Les deux listes doivent etre alignees (memes evenements)."""
    assert len(rows_a) == len(rows_b); by = {}
    for ra, rb in zip(rows_a, rows_b): by.setdefault(ra[0], []).append((ra[2] - ra[3]) ** 2 - (rb[2] - rb[3]) ** 2)
    gs = list(by.values()); rng = random.Random(seed); ds = []
    for _ in range(n):
        s = [x for _ in gs for x in rng.choice(gs)]; ds.append(sum(s) / len(s))
    ds.sort(); allv = [x for g in gs for x in g]; return sum(allv) / len(allv), ds[int(0.025 * n)], ds[int(0.975 * n)]
