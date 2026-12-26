"""Scenario Forge, famille « naval_instrumentation » (DSL version 1) : EXERCER le suivi des transports (OFSI_NAVAL_TRACK, adapter/views4.mts boatTrack) et l'espace d'actions
d'escorte (OFSI_ESCORT=1, MOVE_WARSHIPS_N) sur le moteur officiel epingle, sans aucune regle de jeu modifiee ni injection d'etat.

DIFFERENCE ASSUMEE avec la famille « menace_reserve » (forge.py) : ici le slot 0 n'est PAS une politique etudiee mais un PILOTE D'INSTRUMENTATION declare
(agents.policy.driver = "instrumentation_script") ; le but est de TESTER la mesure (issue arrive / coule, destructeur) et la legalite des actions, jamais de mesurer un
comportement appris. Le validateur refuse ce pilote hors de cette famille, et les resultats portent purpose = "test_instrumentation". Les deux slots ne jouent que des actions
choisies PARMI LES MASQUES de l'espace d'actions (space.py) puis decodees en intents par space.decode, exactement comme une politique.

Configuration de TEST : overrides officiels du lobby `infiniteGold` + `instantBuild` (comme ofsi/rl2/audit_actions.py ; INTERDITS pour l'entrainement et l'evaluation) pour atteindre
ports et navires de guerre en quelques decisions ; 2 joueurs pilotes, 0 bot, nations desactivees, carte FourIslands compacte (4 iles separees par la mer).

Deroulement : (1) apparition des deux joueurs sur deux iles differentes (les plus proches) ; (2) expansion neutre ; (3) l'adversaire construit un port puis un navire de guerre
et le poste sur sa cote face au joueur 0 ; le joueur 0 construit un port ; (4) bifurcation (snapshot exact) quand le joueur 0 peut lancer un transport vers l'ile adverse ;
(5) bras apparies : `seul` (transport sans escorte), `escorte` (navires de guerre construits puis deplaces par MOVE_WARSHIPS_N vers la cote cible AVANT le transport),
`sans_danger` (transport immediat vers une TROISIEME ile, loin du navire adverse ; une 1re version ou l'adversaire « eloignait » son navire parmi ses 8 points de patrouille
laissait le transport couler : ces points restent a portee de la route), `embuscade` / `interception` (l'adversaire poste sa flotte par MOVE_WARSHIPS_N pres de la cote de depart
du joueur 0 ; longue / courte attente avant le transport). Mesures : issues du suivi, destructeur, verification EXACTE de chaque MOVE_WARSHIPS_N par l'etat du moteur
(tuile de patrouille des navires choisis = destination ; autres navires inchanges).
Limites : un seul adversaire ; pilote scripte (aucune conclusion sur une politique) ; le suivi de l'adaptateur est lie a l'objet partie : apres restore il repart a zero
(bifurcation AVANT tout transport, sinon les transports en mer seraient vus comme de nouveaux departs)."""
import os, json, copy, math, hashlib
import numpy as np
from ofsi.rl2 import space as S
from ofsi.rl2.neural_lab.forge import obs_hash, spec_hash, crc

DSL_VERSION = 1
FAMILY = "naval_instrumentation"
ARMS = ("seul", "escorte", "sans_danger", "embuscade", "interception")


def validate(spec):
    E = []
    if spec.get("dsl_version") != DSL_VERSION: E.append(f"dsl_version {spec.get('dsl_version')!r} inconnue")
    if spec.get("family") != FAMILY: E.append(f"famille {spec.get('family')!r} : ce module ne gere que {FAMILY}")
    for k in ("id", "engine", "seeds", "agents", "setup", "arms", "observe", "purpose"):
        if k not in spec: E.append(f"cle manquante : {k}")
    if E: return E
    if spec["purpose"] != "test_instrumentation": E.append("purpose doit valoir 'test_instrumentation' (pilote scripte : aucune mesure de comportement appris)")
    ag = spec["agents"]
    if ag.get("policy", {}).get("slot") != 0 or ag.get("adversary", {}).get("slot") != 1: E.append("slots : pilote 0, adversaire 1")
    if ag.get("policy", {}).get("driver") != "instrumentation_script": E.append("agents.policy.driver doit valoir 'instrumentation_script' dans cette famille")
    for a in spec["arms"]:
        if a not in ARMS: E.append(f"bras inconnu {a!r} (connus : {ARMS})")
    ov = spec["engine"].get("overrides") or {}
    if set(ov) - {"infiniteGold", "instantBuild"}: E.append(f"overrides non autorises : {sorted(set(ov) - {'infiniteGold', 'instantBuild'})}")
    if not S.V4: E.append("profil OFSI_OBS=v4 requis (suivi des transports, vues navales)")
    if {"escorte", "embuscade", "interception"} & set(spec["arms"]) and not S.ESCORT: E.append("bras `escorte` / `embuscade` : OFSI_ESCORT=1 requis (MOVE_WARSHIPS_N)")
    return E


def _d2(a, b): return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


class NavalExecutor:
    def __init__(self, spec, fast=None):
        errs = validate(spec); assert not errs, "spec invalide : " + "; ".join(errs)
        self.spec = spec; eng = spec["engine"]; os.environ["OFSI_FAST"] = str(eng.get("ofsi_fast", "1") if fast is None else fast)
        os.environ.setdefault("OFSI_NAVAL_TRACK", "1")
        from ofsi.rl2 import env2_multi as EM
        assert EM.NAVAL_TRACK, "OFSI_NAVAL_TRACK=1 requis"
        self.ms = EM.MultiSession(2, decide_every=int(eng.get("decide_every", 20)), max_steps=100000)
        self.cfg = {"map": eng["map"], "bots": int(eng.get("bots", 0)), "difficulty": eng.get("difficulty", "Medium"), "nations": eng.get("nations", "disabled"),
                    "compact": bool(eng.get("compact", True)), "overtime": bool(eng.get("overtime", False)), "overrides": eng.get("overrides") or None}
        self.log = []; self.moves = []; self.illegal = []

    def close(self): self.ms.close()

    # ---------- utilitaires ----------
    def st(self, i): return self.ms.views[i].cur[0]
    def cands(self, i): return self.ms.views[i].cur[2]
    def me_id(self, i): return (self.st(i).get("self") or {}).get("id")

    def legal(self, obs, name, rel=None):
        """Indices LEGAUX (masque) du domaine du type `name` ; rel = liste des candidats du domaine pour le tri."""
        t = S.T[name]
        if obs is None or not obs["type_mask"][t]: return []
        return [int(p) for p in np.flatnonzero(obs["ptr_mask"][t])]

    def choose(self, obs, name, dom, key):
        """Pointeur legal du type `name` minimisant key(candidat) (egalite : plus petit indice) ; None si aucun."""
        o0 = S.OFF[dom][0]; cs = self._dom_cands(dom); best = None
        for p in self.legal(obs, name):
            c = cs[p - o0]; k = key(c)
            if best is None or k < best[0]: best = (k, p)
        return None if best is None else best[1]

    def _dom_cands(self, dom, i=None):
        return self.cands(self._cur if i is None else i).get(dom, [])

    def act(self, i, name, ptr=0, frac=None):
        t = S.T[name]; obs = self.obs[i]; assert obs is not None and obs["type_mask"][t] and (t in S.NO_PTR or obs["ptr_mask"][t, ptr]), f"action non legale (masque) : {name} {ptr}"
        par = int(np.abs(S.FRACS - frac).argmin()) if frac is not None else 0
        return (t, ptr, par)

    def unit_xy(self, i, typ):
        W = self.ms.views[i].W; return [(u["x"] * W if u["x"] <= 1 else u["x"], u["y"]) for u in self.st(i)["units"] if u["type"] == typ]

    def warships(self, i): return self.ms.e.warships_info(agent=i)

    def step(self, a0, a1, tag):
        """Un pas de jeu ; verifie EXACTEMENT chaque MOVE_WARSHIPS_N par l'etat du moteur (tuiles de patrouille) ; journalise les intents decodes."""
        mv = []
        for i, acts in ((0, a0), (1, a1)):
            st, costs, cands = self.ms.views[i].cur
            for t, p, par in acts:
                it = S.decode(t, p, par, st, cands, st["units"])
                self.log.append({"tag": tag, "agent": i, "type": S.TYPES[t], "ptr": p, "param": par, "intent": it})
                if S.ESCORT and S.TYPES[t] == S.ESC_TYPE: mv.append((i, it, {w["id"]: w["patrol"] for w in self.warships(i)}))
        inv0 = [v.invalid_exec for v in self.ms.views]
        self.obs, info = self.ms.step([a0, a1])
        for i, it, before in mv:
            after = {w["id"]: w["patrol"] for w in self.warships(i)}; sel = set(it["unitIds"])
            ok = all(after.get(u) == it["tile"] for u in sel if u in after) and all(after[u] == before.get(u) for u in after if u not in sel and u in before)
            self.moves.append({"tag": tag, "agent": i, "ok": bool(ok), "n": len(sel), "dst": it["tile"], "selected_patrol": [after.get(u) for u in sorted(sel)]})
        for i, v in enumerate(self.ms.views):
            if v.invalid_exec != inv0[i]: self.illegal.append({"tag": tag, "agent": i, "n": v.invalid_exec - inv0[i]})
        return info

    # ---------- snapshot exact (vues v4 et suivi compris) ----------
    def _snap(self):
        ms = self.ms
        return {"snap": ms.e.snapshot(), "views": [(v.step_i, dict(v.cache), v.grid_at, v.last, v.cur, v.invalid_exec, v.exec_n, v.grid, getattr(v, "v4", None), getattr(v, "v4_at", -99), getattr(v, "grid_blk", None)) for v in ms.views],
                "ms": (ms.steps, ms.tick, ms.winner, list(ms.spawn_missing)), "obs": copy.deepcopy(self.obs), "sha": ms.e.call("snaphash")["sha"]}

    def _restore(self, sn):
        ms = self.ms; ms.e.restore(sn["snap"])
        for v, s in zip(ms.views, sn["views"]):
            v.step_i, v.cache, v.grid_at, v.last, v.cur, v.invalid_exec, v.exec_n, v.grid, v.v4, v.v4_at, v.grid_blk = s; v.cache = dict(s[1])
            v.naval_log = {"started": [], "done": [], "engine_trans": None, "active": 0, "calls": 0}      # le suivi de l'adaptateur est lie a l'objet partie (neuf apres restore) : on repart a zero
        ms.steps, ms.tick, ms.winner, ms.spawn_missing = sn["ms"][0], sn["ms"][1], sn["ms"][2], list(sn["ms"][3]); self.obs = copy.deepcopy(sn["obs"])

    # ---------- mise en place legale ----------
    def setup(self, seed):
        sp = self.spec; self.seed = seed; self.obs = self.ms.start(self.cfg, seed); rec = {"seed": seed}
        sc = self.cands(0)["spawn"]; o0 = S.OFF["spawn"][0]; _, of = self.ms.e.landmasses([c[3] for c in sc])
        l0 = [p - o0 for p in self.legal(self.obs[0], "SPAWN")]; l1 = set(p - o0 for p in self.legal(self.obs[1], "SPAWN"))
        if not l0: rec["status"] = "pas_de_spawn"; return rec
        j0 = l0[0]; others = [j for j in l1 if of[j] != of[j0]]
        if not others: rec["status"] = "pas_d_ile_adverse"; return rec
        j1 = min(others, key=lambda j: (_d2(sc[j], sc[j0]), j)); self.spawn = (sc[j0][:2], sc[j1][:2]); self.isles = (of[j0], of[j1])
        self.step([(S.T["SPAWN"], o0 + j0, 0)], [(S.T["SPAWN"], o0 + j1, 0)], "spawn")
        if self.ms.spawn_missing: rec["status"] = "spawn_echoue"; return rec
        rec["spawn"] = {"joueur0": self.spawn[0], "adversaire": self.spawn[1], "iles": [int(self.isles[0]), int(self.isles[1])], "distance": round(math.sqrt(_d2(*self.spawn)), 1)}
        ws_post = False
        for d in range(int(sp["setup"].get("max_decisions", 60))):
            if self.obs[0] is None or self.obs[1] is None: rec["status"] = "mort_avant_bifurcation"; return rec
            a0, a1 = [], []; u0, u1 = self.st(0)["self"]["units"], self.st(1)["self"]["units"]
            self._cur = 0
            if self.obs[0]["type_mask"][S.T["ATTACK_NEUTRAL"]] and d < int(sp["setup"].get("expand_decisions", 12)): a0.append(self.act(0, "ATTACK_NEUTRAL", 0, 0.3))
            if not u0.get("Port"):
                p = self.choose(self.obs[0], "BUILD_Port", "tiles_Port", lambda c: _d2((c["x"] * self.ms.views[0].W, c["y"] * self.ms.views[0].H), self.spawn[1]))
                if p is not None: a0.append(self.act(0, "BUILD_Port", p))
            self._cur = 1
            if self.obs[1]["type_mask"][S.T["ATTACK_NEUTRAL"]] and d < int(sp["setup"].get("expand_decisions", 12)): a1.append(self.act(1, "ATTACK_NEUTRAL", 0, 0.3))
            if not u1.get("Port"):
                p = self.choose(self.obs[1], "BUILD_Port", "tiles_Port", lambda c: _d2((c["x"] * self.ms.views[1].W, c["y"] * self.ms.views[1].H), self.spawn[0]))
                if p is not None: a1.append(self.act(1, "BUILD_Port", p))
            elif not u1.get("Warship"):
                p = self.choose(self.obs[1], "BUILD_Warship", "warship", lambda c: _d2((c["x"] * self.ms.views[1].W, c["y"] * self.ms.views[1].H), self.spawn[0]))
                if p is not None: a1.append(self.act(1, "BUILD_Warship", p))
            elif not ws_post:                                   # poste le navire sur la cote adverse la plus proche du joueur 0 (ordre legal, type historique MOVE_WARSHIPS)
                p = self.choose(self.obs[1], "MOVE_WARSHIPS", "warship", lambda c: _d2((c["x"] * self.ms.views[1].W, c["y"] * self.ms.views[1].H), self.spawn[0]))
                if p is not None: a1.append(self.act(1, "MOVE_WARSHIPS", p)); ws_post = True
            ready = d >= int(sp["setup"].get("min_decision", 14)) and ws_post and u0.get("Port") and self._boat_target() is not None
            if ready:
                self.snap = self._snap(); st0, st1 = self.st(0)["self"], self.st(1)["self"]
                rec.update(status="bifurcation", decision=d, tick=self.ms.tick, snaphash=self.snap["sha"][:16], joueur0={"tuiles": st0["tiles"], "troupes": round(st0["troops"]), "unites": st0["units"]},
                           adversaire={"tuiles": st1["tiles"], "troupes": round(st1["troops"]), "unites": st1["units"], "navires": self.warships(1)})
                return rec
            self.step(a0, a1, f"setup{d}")
        rec["status"] = "pas_de_bifurcation"; return rec

    def _boat_target(self):
        """Candidat `boat` legal du joueur 0 sur l'ile adverse, le plus proche du navire de guerre adverse (sinon de l'apparition adverse) ; priorite aux ESC_KBOAT premiers
        candidats (les seuls dont derivent des destinations d'escorte `warship_dst`), meme cible dans tous les bras."""
        self._cur = 0; cs = self.cands(0).get("boat", []); o0 = S.OFF["boat"][0]
        ws = [(w["x"], w["y"]) for w in self.warships(1)] or [self.spawn[1]]
        legal = [p - o0 for p in self.legal(self.obs[0], "BOAT") if cs[p - o0]["landmass"] == self.isles[1]]
        if not legal: return None
        return min(legal, key=lambda j: (j >= S.ESC_KBOAT, min(_d2((cs[j]["x"], cs[j]["y"]), w) for w in ws), j))

    # ---------- bras ----------
    def _launch(self, j, tag):
        return self.step([self.act(0, "BOAT", S.OFF["boat"][0] + j, float(self.spec["arms_cfg"].get("boat_fraction", 0.3)))], [], tag)

    def _follow(self, n, tag):
        """Suivi passif (aucun ordre) jusqu'a la fin des transports suivis ou n decisions."""
        for k in range(n):
            if self.obs[0] is None: break
            self.step([], [], f"{tag}{k}")
            L = self.ms.views[0].naval_log
            if L["started"] and len(L["done"]) >= len(L["started"]) and L["active"] == 0: break

    def run_arm(self, name):
        self._restore(self.snap); cfg = self.spec["arms_cfg"]; res = {"bras": name}; self.moves_before = len(self.moves)
        j = self._boat_target(); tgt = self.cands(0)["boat"][j]; res["cible"] = {"tile": tgt["tile"], "x": tgt["x"], "y": tgt["y"], "src": tgt.get("src"), "indice_boat": j}
        if name == "seul":
            self._launch(j, "S_boat")
        elif name in ("embuscade", "interception"):                               # l'adversaire poste TOUTE sa flotte (MOVE_WARSHIPS_N, destination legale de nature 0 = eau pres d'une cote de MON ile, la plus proche de la tuile de depart
            #                                                       du transport choisie par le moteur), attente, puis meme transport : exerce le cas « coule tres tot » (limite connue : transport non vu)
            src = tgt.get("src"); W = self.ms.views[0].W; sxy = (src % W, src // W) if isinstance(src, int) else self.spawn[0]
            cs1 = self.cands(1).get(S.ESC_DOM, []); o1 = S.OFF[S.ESC_DOM][0]; leg = [p - o1 for p in self.legal(self.obs[1], S.ESC_TYPE)]
            near = [q for q in leg if cs1[q]["kind"] == 0] or leg
            if not near: res["status"] = "embuscade_impossible"; return res
            q = min(near, key=lambda q: (_d2((cs1[q]["x"], cs1[q]["y"]), sxy), q)); res["poste_adverse"] = {"tile": cs1[q]["tile"], "x": cs1[q]["x"], "y": cs1[q]["y"], "dist_depart": round(math.sqrt(_d2((cs1[q]["x"], cs1[q]["y"]), sxy)), 1)}
            self.step([], [self.act(1, S.ESC_TYPE, o1 + q, 0.95)], "A_move")
            for k in range(int(cfg.get("ambush_wait" if name == "embuscade" else "intercept_wait", 10))): self.step([], [], f"AW{k}")      # interception : attente courte, le navire adverse est encore EN ROUTE (sur le trajet du transport)
            res["navire_adverse_avant"] = [(w["x"], w["y"]) for w in self.warships(1)]
            j2 = self._boat_target_same(tgt)
            if j2 is None: res["status"] = "cible_plus_legale"; return res
            self._launch(j2, "S_boat")
        elif name == "sans_danger":                               # meme instant, cible sur une TROISIEME ile (ni la mienne ni l'adverse), la plus eloignee du navire adverse : aucun ordre adverse
            cs = self.cands(0)["boat"]; o0 = S.OFF["boat"][0]; ws = [(w["x"], w["y"]) for w in self.warships(1)] or [self.spawn[1]]
            far = [p - o0 for p in self.legal(self.obs[0], "BOAT") if cs[p - o0]["landmass"] not in self.isles]
            if not far: res["status"] = "pas_de_troisieme_ile"; return res
            j3 = max(far, key=lambda q: (min(_d2((cs[q]["x"], cs[q]["y"]), w) for w in ws), -q)); t3 = cs[j3]
            res["cible"] = {"tile": t3["tile"], "x": t3["x"], "y": t3["y"], "src": t3.get("src"), "indice_boat": j3, "ile": t3["landmass"], "dist_min_navire_adverse": round(math.sqrt(min(_d2((t3["x"], t3["y"]), w) for w in ws)), 1)}
            self._launch(j3, "S_boat")
        else:                                                     # escorte : construire n navires (un ordre BUILD_Warship par decision), puis MOVE_WARSHIPS_N vers la cote cible du candidat choisi, attente, transport
            nb = int(cfg.get("escort_ships", 3))
            for k in range(nb):
                self._cur = 0; p = self.choose(self.obs[0], "BUILD_Warship", "warship", lambda c: _d2((c["x"] * self.ms.views[0].W, c["y"] * self.ms.views[0].H), (tgt["x"], tgt["y"])))
                if p is None: break
                self.step([self.act(0, "BUILD_Warship", p)], [], f"E_build{k}")
            res["navires_construits"] = len(self.warships(0))
            dst = self._escort_dst(tgt)
            res["destination"] = dst
            if dst is not None: self.step([self.act(0, S.ESC_TYPE, S.OFF[S.ESC_DOM][0] + dst["j"], float(cfg.get("escort_fraction", 0.95)))], [], "E_move")
            for k in range(int(cfg.get("wait_decisions", 6))):
                self.step([], [], f"W{k}")
            j2 = self._boat_target_same(tgt)
            if j2 is None: res["status"] = "cible_plus_legale"; return res
            t2 = self.cands(0)["boat"][j2]; res["cible_apres_attente"] = {"tile": t2["tile"], "x": t2["x"], "y": t2["y"], "identique": t2["tile"] == tgt["tile"]}
            self._launch(j2, "S_boat")
        self._follow(int(self.spec["observe"].get("follow_decisions", 40)), "F")
        L = self.ms.views[0].naval_log; adv = self.me_id(1)
        res["transports"] = L["done"]; res["actifs_fin"] = L["active"]; res["departs"] = L["started"]; res["moteur_trans"] = L.get("engine_trans")
        res["issues"] = [d["issue"] for d in L["done"]]; res["destructeurs"] = [d["destroyer"] for d in L["done"]]; res["id_adversaire"] = adv
        res["moves"] = self.moves[self.moves_before:]; res["navires_fin"] = {"joueur0": len(self.warships(0)), "adversaire": len(self.warships(1))}
        res["status"] = "ok"; return res

    def _escort_dst(self, tgt):
        """Destination `warship_dst` LEGALE de nature 0 (cote cible) derivee du candidat boat visant la meme tuile ; sinon la plus proche de la cible."""
        cs = self.cands(0).get(S.ESC_DOM, []); o0 = S.OFF[S.ESC_DOM][0]; legal = [p - o0 for p in self.legal(self.obs[0], S.ESC_TYPE)]
        if not legal: return None
        bc = self.cands(0).get("boat", [])
        same = [j for j in legal if cs[j]["kind"] == 0 and 0 <= cs[j]["ref"] < len(bc) and bc[cs[j]["ref"]]["tile"] == tgt["tile"]]
        j = same[0] if same else min(legal, key=lambda j: (_d2((cs[j]["x"], cs[j]["y"]), (tgt["x"], tgt["y"])), j))
        c = cs[j]; return {"j": j, "tile": c["tile"], "x": c["x"], "y": c["y"], "kind": c["kind"], "nShips": c["nShips"], "meme_candidat": bool(same)}

    def _boat_target_same(self, tgt):
        cs = self.cands(0).get("boat", []); o0 = S.OFF["boat"][0]; self._cur = 0
        legal = [p - o0 for p in self.legal(self.obs[0], "BOAT")]
        same = [j for j in legal if cs[j]["tile"] == tgt["tile"]]
        if same: return same[0]
        isl = [j for j in legal if cs[j]["landmass"] == self.isles[1]]
        return min(isl, key=lambda j: (_d2((cs[j]["x"], cs[j]["y"]), (tgt["x"], tgt["y"])), j)) if isl else None
