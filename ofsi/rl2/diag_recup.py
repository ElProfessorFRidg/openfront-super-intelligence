"""DIAGNOSTIC de recuperation (docs/DIAGNOSTIC_RECUPERATION.md) : rejoue UNE partie d'eval_big a l'identique (meme fonction `play`, meme spec, memes drapeaux) et journalise,
EN LECTURE SEULE :
  - a CHAQUE decision (journal leger `log`) : etat vu par l'agent avant d'agir (tuiles, troupes, max, or, unites, attaques entrantes/sortantes) et ordres decodes (type, cible, fraction,
    troupes demandees) ; l'etat apres la derniere decision (`post`) ;
  - dans la fenetre --trace-from/--trace-to (trace detaillee `trace`) : masques de types et de pointeurs, candidats ATTACK_PLAYER, nombre de candidats BOAT, distributions de la tete de
    types (et de fractions) de l'agent neuronal a chaque sous-action, intents, mes transports (position, cible, troupes), voisinage exact de mes tuiles quand j'en ai <= --detail-tiles
    (proprietaires des 4 voisins, cote oceanique, bord de carte, terre neutre adjacente, predicat d'enclave E-b, conquetes possibles et annexion previsible apres conquete), embargos,
    evenements du moteur me concernant (conquetes, messages).
La trace detaillee lit le moteur par la commande EXISTANTE `viewer` (adapter/viewer.mts, lecture seule), incompatible avec l'optimisation de presentation « view » : le pilote refuse de
tracer si OFSI_FAST contient view (utiliser OFSI_FAST=border,inter,land,grid,build,spawn,boat,ghost OFSI_TICKS=1 ; porte de fidelite P2 sur le resultat).
Aucune regle de jeu, aucun generateur aleatoire, aucune decision n'est modifie : on enveloppe Session.apply / Session.observe / NeuralAgent.act / model._cat pour COPIER des valeurs.

Agents : ceux d'eval_big + "relay:K1:K2:A|B" (A jusqu'a la decision K1 exclue, B pour les decisions K1..K2-1, puis A ; B = "reseed<N>" : temoin, A continue avec le RNG torch reinitialise a K1).
Indice de decision = `step` d'eval_big (0 = apparition).
Usage : . reports/diag_recuperation/env.sh ; python ofsi/rl2/diag_recup.py --agent $E08 --id 1 --out reports/diag_recuperation/x.json [--trace-from 220 --trace-to 9999]"""
import sys, os, json, time, pathlib, argparse, zlib, base64
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np

RESERVED_MAPS = ("GiantWorldMap", "Australia", "MiddleEast")


def _dez(s, dt):
    return np.frombuffer(zlib.decompress(base64.b64decode(s)), dtype=dt).copy() if s else np.zeros(0, dt)


class Probe:
    """Etat omniscient tenu a jour par la commande viewer (init une fois, puis frame apres chaque decision de la fenetre). Lecture seule."""
    def __init__(self, sess):
        self.e = sess.e; v = self.e.call("viewer", op="init")
        self.W, self.H = v["W"], v["H"]; self.terrain = _dez(v["terrainZ"], np.uint8); self.owners = _dez(v["ownersZ"], np.uint16)
        self.utypes = v["unitTypes"]; self.pcols = v["playerCols"]; self.meta = {p["sid"]: p for p in v["players"]}
        self.units = {}; self.prow = {}; self.rel = {}; self.my_sid = None; self.cid = sess.cid; self.events = []; self.frame()

    def frame(self):
        f = self.e.call("viewer", op="frame")
        for p in f.get("newPlayers", []): self.meta[p["sid"]] = p
        n = f.get("nTiles", 0)
        if n:
            b = zlib.decompress(base64.b64decode(f["tilesZ"])); idx = np.frombuffer(b[:4 * n], np.uint32); val = np.frombuffer(b[4 * n:4 * n + 2 * n], np.uint16); self.owners[idx] = val
        if f.get("fullUnits"): self.units = {}
        for r in f.get("unitsUp", []): self.units[r[0]] = r
        for i in f.get("unitsDel", []): self.units.pop(i, None)
        self.prow = {r[0]: dict(zip(self.pcols, r)) for r in f.get("players", [])}
        self.rel = {k: f.get(k) for k in ("alliances", "embargoes", "attacks", "targets")}
        if self.my_sid is None: self.my_sid = next((s for s, p in self.meta.items() if p.get("clientID") == self.cid), None)
        self.events = f.get("events", []); self.tick = f.get("tick")
        return f

    def pid(self, sid): m = self.meta.get(int(sid)) if sid else None; return (m or {}).get("id")
    def ptype(self, sid): m = self.meta.get(int(sid)) if sid else None; return (m or {}).get("type")
    # terrain (GameMapImpl : bit7 terre, bit6 rivage, bit5 ocean, bits0-4 magnitude ; 31 = infranchissable)
    def land(self, t): return bool(self.terrain[t] & 0x80)
    def ocean(self, t): return bool(self.terrain[t] & 0x20)
    def impass(self, t): return self.land(t) and (self.terrain[t] & 0x1F) == 31
    def own(self, t): return int(self.owners[t] & 0x7FFF)
    def fallout(self, t): return bool(self.owners[t] & 0x8000)

    def nb4(self, t):
        W, H = self.W, self.H; x, y = t % W, t // W; out = []
        if x > 0: out.append(t - 1)
        if x < W - 1: out.append(t + 1)
        if y > 0: out.append(t - W)
        if y < H - 1: out.append(t + W)
        return out

    def ocean_shore(self, t): return self.land(t) and any(self.ocean(n) for n in self.nb4(t))
    def edge(self, t):
        W, H = self.W, self.H; x, y = t % W, t // W
        return x == 0 or x == W - 1 or y == 0 or y == H - 1 or any(self.impass(n) for n in self.nb4(t))

    def friendly(self, a, b):
        return any((x[0] == a and x[1] == b) or (x[0] == b and x[1] == a) for x in (self.rel.get("alliances") or []))

    def enclave(self, tiles):
        """Predicat E-b (PlayerExecution.surroundedBySamePlayer, passe 0) applique a l'ensemble `tiles` : sid de l'unique voisin non ami qui l'entoure, sinon None.
        (Approximation : le moteur l'applique a l'amas principal 8-connexe ; ici a tout l'ensemble donne.)"""
        me = self.my_sid; single = 0; bx = [1e9, 1e9, -1e9, -1e9]; cx = [1e9, 1e9, -1e9, -1e9]; S = set(int(t) for t in tiles)
        for t in S:
            x, y = t % self.W, t // self.W; cx = [min(cx[0], x), min(cx[1], y), max(cx[2], x), max(cx[3], y)]
            if self.ocean_shore(t) or self.edge(t): return None
            for n in self.nb4(t):
                if n in S: continue
                o = self.own(n)
                if o == me: continue
                if o == 0: return None
                if single == 0: single = o
                elif single != o: return None
                nx, ny = n % self.W, n // self.W; bx = [min(bx[0], nx), min(bx[1], ny), max(bx[2], nx), max(bx[3], ny)]
        if single and bx[0] <= cx[0] and bx[1] <= cx[1] and bx[2] >= cx[2] and bx[3] >= cx[3] and not self.friendly(me, single): return single
        return None

    def neighborhood(self, max_tiles):
        me = self.my_sid
        mine = np.flatnonzero((self.owners & 0x7FFF) == me) if me is not None else np.zeros(0, np.int64)
        out = {"n_tiles_scan": int(len(mine))}
        if len(mine) == 0 or len(mine) > max_tiles: return out
        tiles, adj_owner, neutral, cands = [], {}, 0, []
        Sm = set(int(t) for t in mine)
        for t in Sm:
            nbs = self.nb4(t)
            tiles.append({"tile": t, "x": t % self.W, "y": t // self.W, "ocean_shore": self.ocean_shore(t), "edge": self.edge(t), "shore": bool(self.terrain[t] & 0x40),
                          "voisins": [[n % self.W, n // self.W, ("eau" if not self.land(n) else ("infranch" if self.impass(n) else "terre")), self.pid(self.own(n)) if self.own(n) else None] for n in nbs]})
            for n in nbs:
                if n in Sm or not self.land(n) or self.impass(n): continue
                o = self.own(n)
                if o == me: continue
                if o == 0: neutral += 1
                else: adj_owner[o] = adj_owner.get(o, 0) + 1
                ann = self.enclave(Sm | {n})               # annexion previsible juste apres la conquete de n (E-b)
                cands.append({"tile": n, "x": n % self.W, "y": n // self.W, "owner": self.pid(o) if o else None, "owner_type": self.ptype(o) if o else None,
                              "ami": bool(o and self.friendly(me, o)), "annexion_apres": self.pid(ann) if ann else None, "fallout": self.fallout(n)})
        enc = self.enclave(Sm)
        out.update({"tiles": tiles[:40], "terre_neutre_adjacente": neutral, "voisins_joueurs": {self.pid(o): {"tuiles_adjacentes": c, "type": self.ptype(o), "ami": self.friendly(me, o),
                    "troupes": (self.prow.get(o) or {}).get("troops"), "tuiles": (self.prow.get(o) or {}).get("tiles")} for o, c in adj_owner.items()},
                    "enclave_de": self.pid(enc) if enc else None, "conquetes_possibles": cands[:60], "conquetes_sans_annexion": sum(1 for c in cands if not c["ami"] and c["annexion_apres"] is None),
                    "cote_oceanique": any(x["ocean_shore"] for x in tiles)})
        return out

    def my_transports(self):
        ti = self.utypes.index("Transport") if "Transport" in self.utypes else -1; out = []
        for r in self.units.values():
            if r[1] != ti or r[2] != self.my_sid: continue
            tt = r[7]
            out.append({"id": r[0], "x": r[3] % self.W, "y": r[3] // self.W, "troupes": r[5], "cible": (None if tt is None or tt < 0 else [tt % self.W, tt // self.W, self.pid(self.own(tt)) if self.own(tt) else None, ("eau" if not self.land(tt) else "terre")]), "flags": r[8]})
        return out

    def embargo_counts(self):
        me = self.my_sid; E = self.rel.get("embargoes") or []
        return {"moi_contre": sum(1 for a, b in E if a == me), "contre_moi": sum(1 for a, b in E if b == me)}

    def my_events(self):
        me = self.my_sid; mid = self.pid(me); out = []
        for e in self.events:
            if e.get("k") == "conquest" and me in (e.get("conqueror"), e.get("conquered")): out.append({"t": e["t"], "k": "conquest", "conquerant": self.pid(e.get("conqueror")), "conquis": self.pid(e.get("conquered")), "or": e.get("gold")})
            elif e.get("k") in ("display", "embargo_on", "embargo_off", "alliance_accepted", "alliance_rejected", "alliance_broken", "alliance_expired", "target", "unit_incoming") and mid in (e.get("player"), e.get("from"), e.get("to")):
                out.append({kk: e.get(kk) for kk in ("t", "k", "message", "messageType", "params", "from", "to", "player")})
        return out[:60]


def act_info(S, t, ptr, par, st, cands):
    name = S.TYPES[t]; s = st.get("self") or {}
    fr = float(par) if isinstance(par, float) else (float(S.FRACS[par]) if (par is not None and S.USES_PARAM[t] and name != "EMOJI" and 0 <= int(par) < len(S.FRACS)) else None)
    e = {"type": name, "fraction": (round(fr, 5) if fr is not None else None)}
    if name in ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT", "DONATE_TROOPS") and fr is not None: e["troupes"] = int((s.get("troops") or 0) * fr)
    dom = None
    if ptr is not None and t not in S.NO_PTR: dom = next((n for n, (o, sz) in S.OFF.items() if o <= int(ptr) < o + sz), None)
    if dom == "players":
        try: q = st["players"][int(ptr) - S.OFF["players"][0]]; e["cible"] = {"id": q["id"], "type": str(q["type"]), "troupes": q["troops"], "tuiles": q["tiles"], "border": q["border"], "canAttack": q["canAttack"], "allied": q["allied"]}
        except Exception: e["cible"] = "hors_liste"
    elif dom == "boat":
        try: c = cands["boat"][int(ptr) - S.OFF["boat"][0]]; e["cible"] = {"x": c["x"], "y": c["y"], "owner": c["owner"], "ownerTroops": c["ownerTroops"], "landmassSize": c["landmassSize"]}
        except Exception: e["cible"] = "hors_liste"
    elif dom: e["domaine"] = dom
    return e


class ExitProbe:
    """SONDE POST HOC (NON pre-enregistree, docs/DIAGNOSTIC_RECUPERATION.md) : agent « sortie:<interne> » = l'agent interne (e08), sauf deux regles scriptees qui ne
    choisissent que des actions AUTORISEES par les masques exacts :
      (1) si ATTACK_PLAYER est autorise et qu'un joueur frontalier visable a D troupes avec mes troupes >= 1,22 D : l'attaquer avec 1,67 D (seuils du professeur v5) ;
      (2) sinon, si ALLY_BREAK est autorise contre un allie FRONTALIER avec mes troupes >= 1,22 D : rompre l'alliance (l'attaque suit a une decision suivante par la regle 1).
    Sert a montrer qu'une sortie legale existe ou non dans le moteur ; ce n'est PAS une politique proposee."""
    def __init__(self, inner): self.inner = inner; self.n = {"attaque": 0, "rupture": 0}
    def act(self, obs, st, costs, cands):
        from ofsi.rl2 import space as S
        if st.get("spawnPhase") or "self" not in st: return self.inner.act(obs, st, costs, cands)
        troops = float(st["self"]["troops"]); pl = st["players"]; po = S.OFF["players"][0]; tm, pm, T = obs["type_mask"], obs["ptr_mask"], S.T
        if tm[T["ATTACK_PLAYER"]]:
            sl = [int(j) for j in np.flatnonzero(pm[T["ATTACK_PLAYER"]])]; j = min(sl, key=lambda j: pl[j - po]["troops"]); D = float(pl[j - po]["troops"])
            if troops >= 1.22 * D: self.n["attaque"] += 1; return [(T["ATTACK_PLAYER"], j, float(min(0.95, max(1.67 * D, 1.0) / max(1.0, troops))))]
        if tm[T["ALLY_BREAK"]]:
            sl = [int(j) for j in np.flatnonzero(pm[T["ALLY_BREAK"]]) if pl[int(j) - po]["border"] and troops >= 1.22 * pl[int(j) - po]["troops"]]
            if sl: self.n["rupture"] += 1; return [(T["ALLY_BREAK"], min(sl, key=lambda j: pl[j - po]["troops"]), 0)]
        return self.inner.act(obs, st, costs, cands)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--agent", required=True); ap.add_argument("--id", type=int, required=True); ap.add_argument("--maps", default="Europe,NorthAmerica,Asia"); ap.add_argument("--bots", default="20,100")
    ap.add_argument("--games", type=int, default=18); ap.add_argument("--seed0", type=int, default=74000000); ap.add_argument("--horizon", type=int, default=2500); ap.add_argument("--out", required=True)
    ap.add_argument("--teacher-seed", type=int, default=None); ap.add_argument("--trace-from", type=int, default=None); ap.add_argument("--trace-to", type=int, default=10 ** 9); ap.add_argument("--detail-tiles", type=int, default=200)
    a = ap.parse_args()
    if a.seed0 + a.games * 6 >= 82000001 or a.seed0 >= 82000000: sys.exit("graines reservees (>= 82 000 001) interdites")
    _fast = os.environ.get("OFSI_FAST", "1").strip()
    if a.trace_from is not None and (_fast in ("1", "all") or "view" in [x.strip() for x in _fast.split(",")]):
        sys.exit("trace detaillee impossible avec OFSI_FAST contenant « view » (commande viewer refusee) : OFSI_FAST=border,inter,land,grid,build,spawn,boat,ghost OFSI_TICKS=1")
    from ofsi.rl2 import eval_big as EB, env2 as E2, eval_resume as ER, space as S, league as L, model as MD
    spec = next(s for s in EB.specs(a.maps.split(","), [int(x) for x in a.bots.split(",")], ["Medium"], a.games, a.seed0) if s["_id"] == a.id)
    if spec["map"] in RESERVED_MAPS: sys.exit("carte reservee")
    LOG, TRACE, POST, DIAG, PROBE, STEP = [], [], {}, {"caps": None, "last": None, "who": None}, {"p": None}, [0]

    # --- distributions de la tete de l'agent neuronal (copie des logits deja calcules ; aucun tirage) ---
    _cat0 = MD._cat
    def _cat(logits):
        if DIAG["caps"] is not None:
            import torch
            DIAG["caps"].append(torch.softmax(logits.float(), -1)[0].detach().cpu().numpy())
        return _cat0(logits)
    MD._cat = _cat
    _nact = L.NeuralAgent.act
    def nact(self, obs, st, costs, cands):
        tr = a.trace_from is not None and a.trace_from <= STEP[0] <= a.trace_to
        DIAG["caps"] = [] if tr else None
        try: r = _nact(self, obs, st, costs, cands)
        finally:
            caps = DIAG["caps"]; DIAG["caps"] = None
        DIAG["last"] = caps; DIAG["who"] = "neuronal"
        return r
    L.NeuralAgent.act = nact

    _obs0 = E2.Session.observe
    def observe(self):
        o = _obs0(self); self._last_obs = o; return o
    E2.Session.observe = observe

    _apply0 = E2.Session.apply
    def apply(self, actions):
        s = STEP[0]; st, costs, cands = self.cur; me = st.get("self") or {}; sp = bool(st.get("spawnPhase"))
        inc = [x for x in st.get("incomingAttacks", []) if not x.get("retreating")]
        acts = []
        for j, (t, p, par) in enumerate(actions):
            try: e = act_info(S, t, p, par, st, cands)
            except Exception as ex: e = {"type": S.TYPES[t], "erreur": type(ex).__name__}
            if j >= S.M_SUB: e["statut"] = "tronque"
            acts.append(e)
        LOG.append({"s": s, "tick": st.get("tick"), "spawn": sp, "tiles": me.get("tiles"), "troops": me.get("troops"), "max": me.get("maxTroops"), "gold": me.get("gold"), "units": dict(me.get("units") or {}),
                    "boats": me.get("boats"), "inc": [round(sum(x["troops"] for x in inc)), len(inc)], "out": [round(sum(x["troops"] for x in st.get("outgoingAttacks", []))), len(st.get("outgoingAttacks", []))],
                    "tradeGold": me.get("tradeGold"), "partners": me.get("tradingPartners"), "nalive": st.get("nOthersAlive"), "acts": acts})
        tr = a.trace_from is not None and a.trace_from <= s <= a.trace_to and not sp and "self" in st
        rec = None
        if tr:
            if PROBE["p"] is None: PROBE["p"] = Probe(self)
            P = PROBE["p"]; obs = getattr(self, "_last_obs", None); tm = obs["type_mask"]; pm = obs["ptr_mask"]
            caps = DIAG["last"] if DIAG.get("who") == "neuronal" else None
            sub = []
            if caps:                                                          # 3 distributions par sous-action (type, pointeur, parametre), dans l'ordre d'appel
                for k in range(0, len(caps), 3):
                    tp = caps[k]; top = np.argsort(-tp)[:8]; d = {"types_top": [[S.TYPES[i], round(float(tp[i]), 4)] for i in top if tp[i] > 1e-4]}
                    if k + 2 < len(caps): pp = caps[k + 2]; d["param_top"] = [[round(float(S.FRACS[i]), 5) if i < len(S.FRACS) else int(i), round(float(pp[i]), 4)] for i in np.argsort(-pp)[:5]]
                    sub.append(d)
            pl = st.get("players", [])
            ap_c = [{"id": q["id"], "type": str(q["type"]), "troupes": q["troops"], "tuiles": q["tiles"], "border": q["border"], "canAttack": q["canAttack"], "allied": q["allied"]} for q in pl if q["border"]]
            rec = {"s": s, "tick": st.get("tick"), "self": {k: me.get(k) for k in ("tiles", "troops", "maxTroops", "gold", "boats", "boatsMax", "units", "tradeGold", "tradingPartners", "canEmbargoAll", "borderTiles", "allies")},
                   "types_autorises": [S.TYPES[i] for i in np.flatnonzero(tm)], "pointeurs_autorises": {S.TYPES[i]: int(pm[i].sum()) for i in np.flatnonzero(tm) if pm[i].any()},
                   "candidats_boat": len(cands.get("boat") or []), "joueurs_frontaliers_listes": ap_c, "inc": [[x["from"], x["troops"]] for x in inc], "out": [[x.get("target"), x["troops"], x.get("retreating")] for x in st.get("outgoingAttacks", [])],
                   "dist_agent": sub, "ordres": acts, "transports": P.my_transports(), "voisinage": P.neighborhood(a.detail_tiles), "embargos": P.embargo_counts(),
                   "joueur_moteur": P.prow.get(P.my_sid)}
            try: rec["intents"] = [S.decode(t, p, par, st, cands, st["units"]) for t, p, par in actions[:S.M_SUB]]
            except Exception as ex: rec["intents"] = "erreur " + type(ex).__name__
        r = _apply0(self, actions); STEP[0] += 1
        if rec is not None:
            P = PROBE["p"]; P.frame()
            try: bt = self.e.call("boat_track", agent=0)["t"]; rec["transports_suivi"] = {"departs": bt["started"], "issues": bt["done"], "actifs": bt["active"]}
            except Exception as ex: rec["transports_suivi"] = "erreur " + str(ex)[:80]
            stt = r["state"].get("self") or {}
            rec["apres"] = {"tick": r["state"].get("tick"), "tiles": stt.get("tiles"), "troops": stt.get("troops"), "gold": stt.get("gold"), "alive": stt.get("alive"), "evenements": P.my_events(),
                            "joueur_moteur": P.prow.get(P.my_sid), "voisinage_n": P.neighborhood(a.detail_tiles).get("n_tiles_scan"), "transports": P.my_transports()}
            TRACE.append(rec)
        stt = r["state"].get("self")
        POST.clear(); POST.update({"s": s, "tick": r["state"].get("tick"), "self": ({k: stt.get(k) for k in ("tiles", "troops", "maxTroops", "gold", "alive", "units")} if stt else None)})
        return r
    E2.Session.apply = apply

    PROBES = []; _mk0 = L.make_agent
    def make_agent(spec_, seed=0, **kw):
        if spec_.startswith("sortie:"): p = ExitProbe(_mk0(spec_[7:], seed=seed, **kw)); PROBES.append(p); return p
        return _mk0(spec_, seed=seed, **kw)
    L.make_agent = make_agent
    agent = a.agent
    if a.teacher_seed is not None:
        _TA = L.TeacherAgent; ts = a.teacher_seed
        class _TAs(_TA):
            def __init__(self, cls, seed=0, **kw): super().__init__(cls, ts, **kw)
        L.TeacherAgent = _TAs
    if agent.startswith("relay:"):
        k1, k2, ab = agent[6:].split(":", 2); _A, _B = ab.split("|", 1); reseed = int(_B[6:]) if _B.startswith("reseed") else None
        class Relay:
            def __init__(self, A, B, k): self.a, self.b, self.n, self.k1, self.k2 = A, B, 0, int(k1), int(k2)
            def act(self, obs, st, costs, cands):
                self.n += 1                                       # n = 1 : decision 0 (apparition) ; B joue les decisions K1..K2-1
                if reseed is not None:
                    if self.n == self.k1 + 1: import torch; torch.manual_seed(reseed)
                    return self.a.act(obs, st, costs, cands)
                if self.k1 < self.n <= self.k2: DIAG["who"] = "B"; return self.b.act(obs, st, costs, cands)
                return self.a.act(obs, st, costs, cands)
        ER.SwitchAgent = Relay; agent = f"switch:0:{_A}|{_A if reseed is not None else _B}"
    t0 = time.time(); r = EB.play((spec, agent, a.horizon)); dt = round(time.time() - t0)
    res = {"agent_demande": a.agent, "teacher_seed": a.teacher_seed, "spec": spec, "secondes": dt, "env_ofsi": {k: ("<REDACTED>" if any(w in k for w in ("TOKEN", "KEY", "SECRET", "PIN", "PASS")) else v) for k, v in sorted(os.environ.items()) if k.startswith("OFSI_")},
           "resultat": {k: r.get(k) for k in ("end", "win", "steps", "tick", "spawn", "tuiles_hist", "tuiles_max_observees", "rang", "part_territoire", "survit", "ledger", "error")},
           "integrite": r.get("integrite"), "log": LOG, "post": dict(POST), "trace": TRACE, "sonde_sortie": [p.n for p in PROBES]}
    p = pathlib.Path(a.out); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(res, default=lambda o: float(o) if hasattr(o, "__float__") else str(o)), encoding="utf-8")
    print(a.agent, "ts", a.teacher_seed, "id", a.id, spec["map"], spec["bots"], "->", r.get("end"), "decisions", r.get("steps"), "tick", r.get("tick"), "tuiles_hist", r.get("tuiles_hist"), f"{dt}s", "trace", len(TRACE),
          (r.get("error") or "")[:300], flush=True)


if __name__ == "__main__":
    main()
