"""Agents HYBRIDES (options hierarchiques) au-dessus d'un eleve neuronal : TeacherV5 (script) decide dans une partie des etats, l'eleve ailleurs. docs/PREREGISTRATION_S1.md.
- "open5:<K>:<ckpt>"                       : v5 joue les K premieres decisions (apparition = decision 1), puis l'eleve. K=1 : apparition de v5 seulement.
- "guard5:<menace>:<voisin>:<maintien>:<ckpt>" : l'eleve joue (apparition comprise) sauf en etat FRAGILE, ou v5 decide :
    attaques recues (non en retraite) >= menace x mes troupes, OU plus fort voisin frontalier non allie >= voisin x mes troupes ; la main reste a v5 `maintien` decisions apres le dernier etat fragile.
- "openres5:<K>:<plancher>:<L>:<ckpt>"     : comme open5, mais a partir de la decision L+1 les ordres de troupes de l'eleve ne peuvent pas entamer la reserve de v5
    max(1,3 x attaques recues, plancher x troupes maximales) : quantite ecretee au surplus, ordre retire si le reste est inefficace (memes seuils que TeacherV5). docs/PREREGISTRATION_S5.md.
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


RES_MIN, RES_DEF = 1500.0, 1.3


def reserve_orders(out, st, cands, floor, diag=None):
    """Ecrete les ordres de troupes (attaque, bateau, don) au surplus au-dela de la reserve ; le surplus est partage entre les ordres d'une meme decision. Un ordre qui tient dans le surplus reste IDENTIQUE. Pur."""
    if st.get("spawnPhase") or "self" not in st: return out
    from ofsi.rl2 import space as S
    s = st["self"]; troops = float(s["troops"]); threat = sum(a["troops"] for a in st["incomingAttacks"] if not a["retreating"])
    if troops <= 0: return out
    avail = troops - max(RES_DEF * threat, floor * float(max(1, s["maxTroops"]))); res = []; d = diag if diag is not None else {}
    for t, ptr, par in out:
        name = S.TYPES[t]
        if name not in ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT", "DONATE_TROOPS"): res.append((t, ptr, par)); continue
        d["ordres_troupes"] = d.get("ordres_troupes", 0) + 1
        want = (par if isinstance(par, float) else float(S.FRACS[par])) * troops
        if want <= avail: res.append((t, ptr, par)); avail -= want; continue
        D = float(st["players"][ptr - S.OFF["players"][0]]["troops"]) if name == "ATTACK_PLAYER" else float(cands["boat"][ptr - S.OFF["boat"][0]].get("ownerTroops") or 0) if name == "BOAT" else 0.0
        if avail < max(RES_MIN, 1.22 * D): d["retires"] = d.get("retires", 0) + 1; continue
        d["ecretes"] = d.get("ecretes", 0) + 1; res.append((t, ptr, float(avail / troops))); avail = 0.0
    return res


class OpenRes5Agent(Open5Agent):
    def __init__(self, eleve, v5, k, floor, depuis):
        super().__init__(eleve, v5, k); self.floor, self.depuis = float(floor), int(depuis); self.diag.update(ordres_troupes=0, ecretes=0, retires=0)
    def act(self, obs, st, costs, cands):
        out = super().act(obs, st, costs, cands)
        return reserve_orders(out, st, cands, self.floor, self.diag) if self.n > max(self.k, self.depuis) else out


def make_hybrid(spec, seed_v5, seed_eleve):
    from ofsi.rl2.league import TeacherAgent, make_agent
    from ofsi.rl2.teacher_v5 import TeacherV5
    kind, rest = spec.split(":", 1); v5 = TeacherAgent(TeacherV5, seed_v5)
    if kind == "open5": k, ck = rest.split(":", 1); return Open5Agent(make_agent("spawngreedy:" + ck, seed=seed_eleve), v5, int(k))
    if kind == "openres5": k, f, l, ck = rest.split(":", 3); return OpenRes5Agent(make_agent("spawngreedy:" + ck, seed=seed_eleve), v5, int(k), float(f), int(l))
    if kind == "guard5": m, v, h, ck = rest.split(":", 3); return Guard5Agent(make_agent("spawngreedy:" + ck, seed=seed_eleve), v5, float(m), float(v), int(h))
    raise ValueError(f"hybride inconnu : {spec!r}")
