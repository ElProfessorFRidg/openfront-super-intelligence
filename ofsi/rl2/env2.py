"""Session d'environnement v2 : un agent, observations riches + candidats legaux (cache a duree de vie courte pour les requetes coûteuses)."""
import random
import numpy as np
from ofsi.client import OFEnvProc
from ofsi.rl2 import space as S
from ofsi.rl2 import spawn_view as SV      # perception pre-apparition sv5 (OPT-IN OFSI_SPAWNVIEW=v5 ; sans ce drapeau : aucun effet, aucune requete)

TTL = {"boat": 8, "tiles": 4, "upgrade": 4, "nuke": 3, "warship": 6}      # en decisions
_LAND_CACHE = {}
import os as _os, base64 as _b64
# OPT-IN : vues v4 (OFSI_OBS=v4) et suivi des transports (OFSI_NAVAL_TRACK=1 ; actif par defaut en v4). Sans eux, AUCUNE requete supplementaire au moteur (v2/v3 inchanges).
V4_EVERY = int(_os.environ.get("OFSI_V4_EVERY", "1"))                    # rafraichissement des vues v4 (decisions) ; la grille v3 (canaux 0..3) garde son rythme de 5
NAVAL_TRACK = _os.environ.get("OFSI_NAVAL_TRACK", "1" if S.V4 else "0") == "1"


def decode_views4(v):
    """Reponse views4 (adapter/views4.mts) -> tableaux numpy [NV, G, G] (quantification uint8 / 255) + liste navale, navires de guerre, portee, centre de mon territoire."""
    assert tuple(v.get("ch", S.V4_CH)) == S.V4_CH, f"canaux v4 de l'adaptateur {v.get('ch')} != space.V4_CH (adaptateur et code Python desynchronises)"
    if not v.get("alive"): return {"range": v.get("range")}
    nv = S.NV; out = {"range": v["range"], "me": v["me"], "naval": v["naval"], "warships": v["warships"]}
    d1 = np.frombuffer(_b64.b64decode(v["v1"]["data"]), np.uint8).astype(np.float32).reshape(v["v1"]["gh"], v["v1"]["gw"], nv) / 255.0
    g1 = np.zeros((nv, S.G, S.G), np.float32); gh, gw = min(S.G, d1.shape[0]), min(S.G, d1.shape[1]); g1[:, :gh, :gw] = d1[:gh, :gw].transpose(2, 0, 1); out["g1x"] = g1
    for k, kk in (("v2", "g2"), ("v3", "g3")): out[kk] = np.ascontiguousarray(np.frombuffer(_b64.b64decode(v[k]["data"]), np.uint8).astype(np.float32).reshape(S.G, S.G, nv).transpose(2, 0, 1) / 255.0)
    out["loc"] = (v["v3"]["x0"], v["v3"]["y0"], v["v3"]["cell"]); out["reg"] = (v["v2"]["x0"], v["v2"]["y0"], v["v2"]["cell"])
    return out


def local_center(grid, blk, boat_cands):
    """Centre de la vue locale V3, a partir d'informations OBSERVABLES : cellule de la grille v3 ou j'ai du territoire et ou le voisinage 3x3 contient le plus de territoire « autre »
    (front visible le plus dense) ; a defaut, cote du 1er candidat `boat` (plus grande masse) ; a defaut None (= centre de mon territoire, calcule par l'adaptateur)."""
    if blk:
        mine, foe = grid[1], grid[3]; fp = np.pad(foe, 1); nb = sum(fp[1 + dy:1 + dy + S.G, 1 + dx:1 + dx + S.G] for dy in (-1, 0, 1) for dx in (-1, 0, 1))
        sc = np.where(mine > 0, mine * nb, 0.0)
        if sc.max() > 0: cy, cx = np.unravel_index(int(np.argmax(sc)), sc.shape); return [float((cx + 0.5) * blk), float((cy + 0.5) * blk)]
    if boat_cands: return [float(boat_cands[0]["x"]), float(boat_cands[0]["y"])]
    return None


class Session:
    def __init__(self, decide_every=20, max_steps=1500):
        self.e = OFEnvProc(); self.de = decide_every; self.max_steps = max_steps
        self.cid = None; self.cfg = None; self.step_i = 0; self.cache = {}; self.grid = np.zeros((4, S.G, S.G), np.float32); self.grid_at = -99
        self.land_total = 1; self.n_start = 1; self.spawn_cands = []; self.last = None; self.pot = 0.0; self.invalid_exec = 0; self.exec_n = 0

    # ---------- cycle de vie ----------
    def start(self, cfg, seed):
        self.cfg = cfg; self.step_i = 0; self.cache = {}; self.grid_at = -99; self.grid = np.zeros((4, S.G, S.G), np.float32)      # STR-046 : jamais la grille de l'episode PRECEDENT (fuite au spawn dans les Session reutilisees)
        self.v4 = None; self.v4_at = -99; self.grid_blk = None; self.naval_log = {"started": [], "done": [], "engine_trans": None, "active": 0, "calls": 0}      # OPT-IN v4 / suivi naval : remis a zero a chaque episode
        r = self.e.reset(map=cfg["map"], seed=seed, agents=1, difficulty=cfg["difficulty"], nations=cfg.get("nations", "default"), **{k: cfg[k] for k in ("bots", "profile", "compact", "overtime", "overrides") if cfg.get(k) is not None}); self.cid = r["agentIds"][0]
        key = (cfg["map"], bool(cfg.get("compact")))      # STR-060 : Normal et Compact ont des cartes differentes (cle = nom seul : land_total faux si les deux tournent dans un processus)
        if key not in _LAND_CACHE:
            sizes, _ = self.e.landmasses([]); _LAND_CACHE[key] = sum(sizes)
        self.land_total = _LAND_CACHE[key]
        c = self.e.spawn_candidates(stride=10, min_tiles=40); sizes, of = self.e.landmasses(c)
        W = r["mapW"]; rng = random.Random(seed)
        idx = list(range(len(c))); rng.shuffle(idx); idx = sorted(idx[:64])
        self.spawn_cands = [(c[i] % W, c[i] // W, sizes[of[i]] / self.land_total, c[i]) for i in idx]
        self.W, self.H = W, r["mapH"]
        self.sv5 = None
        if SV.ON and SV.WAIT > 0:                           # OPT-IN (bras de protocole distinct) : decision apres WAIT ticks d'apparition ; candidats deja occupes retires
            s = self.e.step_state(1 + SV.WAIT)
            occ = SV.occupied(SV.fetch(self.e, [c[3] for c in self.spawn_cands]))
            self.spawn_cands = [c for c, o in zip(self.spawn_cands, occ) if not o]
        else:
            s = self.e.step_state(1)                        # etat initial (phase de spawn)
        self.last = s; self.n_start = 1; self.pot = 0.0
        return self.observe()

    def close(self): self.e.close()

    # ---------- candidats ----------
    def _fresh(self, key, ttl):
        c = self.cache.get(key)
        return c is not None and self.step_i - c[0] < ttl

    def _cands(self, st, costs):
        s = st["self"]; out = {}
        if st.get("spawnPhase"): return {"spawn": self.spawn_cands}
        gold, u = s["gold"], s["units"]
        def get(key, ttl, fn):
            if not self._fresh(key, ttl): self.cache[key] = (self.step_i, fn())
            return self.cache[key][1]
        if s["boats"] < s["boatsMax"] and s["troops"] > 5000: out["boat"] = get("boat", TTL["boat"], lambda: self.e.cands("boat", max=24))
        aff = [k for k in S.BUILD_KINDS if gold >= costs.get(k, 1e18)]
        if aff:                                                    # UN seul passage moteur pour tous les types abordables
            allc = get("tiles_all|" + ",".join(aff), TTL["tiles"], lambda: self.e.cands("build_all", units=aff, max=16, probe=160))
            for k in aff: out["tiles_" + k] = allc.get(k, [])
        if gold > 1000: out["upgrade"] = get("upgrade", TTL["upgrade"], lambda: self.e.cands("upgrade"))
        if u.get("Missile Silo", 0) > 0 and gold >= costs.get("Atom Bomb", 1e18): out["nuke"] = get("nuke", TTL["nuke"], lambda: self.e.cands("nuke", unit="Atom Bomb", max=16))
        if (u.get("Port", 0) > 0 and gold >= costs.get("Warship", 1e18)) or u.get("Warship", 0) > 0: out["warship"] = get("warship", TTL["warship"], lambda: self.e.cands("warship", max=8))
        if S.ESCORT and u.get("Warship", 0) > 0:          # OPT-IN escorte : destinations legales recalculees a CHAQUE decision (positions des navires) a partir des candidats boat VUS par la politique
            out[S.ESC_DOM] = self.e.warship_dst(boats=[[c["tile"], c.get("src")] for c in (out.get("boat") or [])[:S.ESC_KBOAT]], max=S.ESC_NDST)
        return out

    def _grid(self):
        if self.step_i - self.grid_at >= 5:
            g = self.e.grid2(); a = np.zeros((4, S.G, S.G), np.float32)
            d = np.array(g["data"], np.float32).reshape(g["gh"], g["gw"], 4).transpose(2, 0, 1); a[:, :g["gh"], :g["gw"]] = d; self.grid = a; self.grid_at = self.step_i
            if S.V4: self.grid_blk = g.get("blk")
        return self.grid

    def _views4(self, cands):
        """Vues v4 (OFSI_OBS=v4 uniquement) : une requete views4 toutes les V4_EVERY decisions ; centre local choisi ici (local_center)."""
        if getattr(self, "v4", None) is None or self.step_i - getattr(self, "v4_at", -99) >= V4_EVERY:      # getattr : MultiSession construit ses vues sans start()
            loc = local_center(self.grid, getattr(self, "grid_blk", None), cands.get("boat") or [])
            self.v4 = decode_views4(self.e.views4(loc=loc)); self.v4_at = self.step_i
        return self.v4

    def _track(self):
        """Suivi des transports (OPT-IN, lecture seule) : accumule departs / issues dans self.naval_log (voir adapter/views4.mts boatTrack)."""
        t = self.e.boat_track(); L = self.naval_log; L["started"] += t["started"]; L["done"] += t["done"]; L["active"] = t["active"]; L["calls"] += 1
        if t.get("engine_trans") is not None: L["engine_trans"] = t["engine_trans"]
        L["last_step"] = t

    # ---------- observation / action ----------
    def _blank_state(self, st):
        """Etat neutre pour la phase de spawn (l'agent n'existe pas encore dans le moteur)."""
        z = {"id": "", "alive": True, "spawned": False, "immune": False, "traitor": False, "decaying": False, "gold": 0, "troops": 0, "maxTroops": 1, "tiles": 0, "borderTiles": 0, "tradeGold": 0,
             "trainGold": 0, "piracyGold": 0, "goldEarned": 0, "allies": [], "tradingPartners": 0, "canEmbargoAll": False, "boatsMax": 1, "boats": 0, "units": {}, "incomingAllianceRequests": []}
        return {"tick": st.get("tick", 0), "spawnPhase": True, "map": {"w": self.W, "h": self.H}, "win": {"landTiles": self.land_total, "thresholdTenths": 800}, "self": z, "units": [],
                "outgoingAttacks": [], "incomingAttacks": [], "players": [], "nOthersAlive": 0}

    def observe(self):
        st, costs = self.last["state"], self.last["costs"]
        if "self" not in st:
            if not st.get("spawnPhase"): return None                      # agent elimine / absent hors spawn
            st = self._blank_state(st)
        cands = self._cands(st, costs)
        if self.step_i == 0 and not st.get("spawnPhase"): self.n_start = 1 + st["nOthersAlive"]
        ctx = {"land_total": self.land_total, "n_start": self.n_start, "grid": self._grid() if not st.get("spawnPhase") else self.grid}
        if S.V4 and not st.get("spawnPhase"): ctx["v4"] = self._views4(cands)
        obs = S.build_obs(st, costs, cands, ctx); self.cur = (st, costs, cands)
        if SV.ON and st.get("spawnPhase"):                  # OPT-IN sv5 : cles AJOUTEES seulement (aucune cle existante modifiee)
            sp = cands.get("spawn", [])[:SV.N_SPAWN]; self.sv5 = SV.fetch(self.e, [c[3] for c in sp]); obs.update(SV.build(self.sv5, len(sp), wait=SV.WAIT))
        return obs

    def apply(self, actions):
        """actions : liste de (type, indice_banque, parametre). Retourne le resultat du step."""
        st, costs, cands = self.cur; intents = []
        for t, ptr, par in actions[:S.M_SUB]:
            if S.param_violation(t, par): self.mask_viol_param = getattr(self, "mask_viol_param", 0) + 1      # STR-082 : distinct d'invalid_exec (getattr : vues MultiSession)
            try: it = S.decode(t, ptr, par, st, cands, st["units"])
            except Exception: it = None; self.invalid_exec += 1
            self.exec_n += 1
            if it is not None: it["clientID"] = self.cid; intents.append(it)
        ticks = 1 if st.get("spawnPhase") else self.de
        self.last = self.e.step_state(ticks, intents); self.step_i += 1
        if NAVAL_TRACK and not st.get("spawnPhase"): self._track()
        return self.last

    def spawn_wait(self):
        """Apres le spawn, laisser la phase de spawn se terminer."""
        while True:                                   # pas de 40 ticks sans etat (bon marche), puis UN seul releve d'etat
            r = self.e.step(40)
            if not r.get("spawnPhase", False): break
        self.last = self.e.step_state(0)
        self.step_i = 0
        return self.observe()
