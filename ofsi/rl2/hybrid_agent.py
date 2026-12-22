"""Agents HYBRIDES (options hierarchiques) au-dessus d'un eleve neuronal : TeacherV5 (script) decide dans une partie des etats, l'eleve ailleurs. docs/PREREGISTRATION_S1.md.
- "open5:<K>:<ckpt>"                       : v5 joue les K premieres decisions (apparition = decision 1), puis l'eleve. K=1 : apparition de v5 seulement.
- "guard5:<menace>:<voisin>:<maintien>:<ckpt>" : l'eleve joue (apparition comprise) sauf en etat FRAGILE, ou v5 decide :
    attaques recues (non en retraite) >= menace x mes troupes, OU plus fort voisin frontalier non allie >= voisin x mes troupes ; la main reste a v5 `maintien` decisions apres le dernier etat fragile.
Specifications sans '|' ni accolades (filtre d'arguments des workers). L'eleve = NeuralAgent spawn_greedy, comme "spawngreedy:<ckpt>".
v5 observe toutes les decisions (compteur, historique de territoire) ; quand ses ordres ne sont PAS joues, ses memoires d'ordres (demandes d'alliance, dernier bateau) sont restaurees.
Un hybride n'est PAS une preuve de force neuronale : une partie des decisions vient d'un script. `diag` compte la part de chaque decideur."""


def fragile(st, menace, voisin):
    """Etat fragile (pur). Hors apparition seulement ; faux si l'agent est absent."""
    if st.get("spawnPhase") or "self" not in st: return False
    s = st["self"]; mine = max(1.0, float(s["troops"]))
    inc = sum(a["troops"] for a in st["incomingAttacks"] if not a["retreating"])
    if inc >= menace * mine: return True
    nb = max((float(p["troops"]) for p in st["players"] if p.get("border") and not p.get("allied") and p["id"] != s["id"]), default=0.0)
    return nb >= voisin * mine


class Open5Agent:
    def __init__(self, eleve, v5, k): self.eleve, self.v5, self.k, self.n = eleve, v5, int(k), 0; self.diag = {"decisions": 0, "v5": 0}
    def act(self, obs, st, costs, cands):
        self.n += 1; v = self.n <= self.k; self.diag["decisions"] += 1; self.diag["v5"] += v
        return (self.v5 if v else self.eleve).act(obs, st, costs, cands)


class Guard5Agent:
    def __init__(self, eleve, v5, menace, voisin, maintien):
        self.eleve, self.v5, self.menace, self.voisin, self.maintien, self.reste = eleve, v5, float(menace), float(voisin), int(maintien), 0
        self.diag = {"decisions": 0, "v5": 0, "entrees": 0}
    def act(self, obs, st, costs, cands):
        t = self.v5.t; mem = (dict(t.asked), dict(t.pending), t.last_boat, len(t.events)); a5 = self.v5.act(obs, st, costs, cands); self.diag["decisions"] += 1
        if fragile(st, self.menace, self.voisin):
            if self.reste == 0: self.diag["entrees"] += 1
            self.reste = self.maintien + 1
        if self.reste > 0: self.reste -= 1; self.diag["v5"] += 1; return a5
        t.asked, t.pending, t.last_boat = mem[:3]; del t.events[mem[3]:]
        return self.eleve.act(obs, st, costs, cands)


def make_hybrid(spec, seed_v5, seed_eleve):
    from ofsi.rl2.league import TeacherAgent, make_agent
    from ofsi.rl2.teacher_v5 import TeacherV5
    kind, rest = spec.split(":", 1); v5 = TeacherAgent(TeacherV5, seed_v5)
    if kind == "open5": k, ck = rest.split(":", 1); return Open5Agent(make_agent("spawngreedy:" + ck, seed=seed_eleve), v5, int(k))
    if kind == "guard5": m, v, h, ck = rest.split(":", 3); return Guard5Agent(make_agent("spawngreedy:" + ck, seed=seed_eleve), v5, float(m), float(v), int(h))
    raise ValueError(f"hybride inconnu : {spec!r}")
