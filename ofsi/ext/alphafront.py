"""AlphaFront-reimpl. OFSI : agent de REFERENCE PUBLIQUE pilote dans NOTRE arene, avec les poids MIT publies par josh-freeman (HF).

Ecrit UNIQUEMENT a partir de la specification en prose docs/SPEC_ALPHAFRONT.md (le code de reference AGPL-3.0 a ete lu pour rediger la
specification, il n'est ni copie ni paraphrase ici). Les numeros « §x » renvoient aux sections de cette specification.

- Poids : lus HORS depot (OFSI_EXT_WEIGHTS_DIR, defaut /home/user/ext_refs/weights_josh), SHA-256 verifie AVANT tout depickling, puis
  torch.load(..., map_location="cpu", weights_only=True) ; tout ecart (empreinte, cles, formes) -> WeightsRefused.
- Observation (96) construite depuis NOTRE etat (state2 + candidats + grille grossiere grid2 de l'observation) : §2.
- Politique : 3 tetes (type 17, cible 16, troupes 5), masques conditionnels, decodage echantillonne (graine) ou glouton : §3-§4.
- Traduction vers NOS candidats legaux (jamais d'intent hors candidats/masques) ; si aucune correspondance : action nulle, comptee : §5.
- Cadence : 1 action par appel d'`act` (eval_big : 1 decision / 20 ticks, contre 1 / 10 ticks a l'entrainement) : §6.
Spec d'agent : ext:alphafront[:v19b|:best][:greedy]  (defaut : v19b, echantillonne)."""
import os, math, hashlib, pathlib
import numpy as np
from ofsi.rl2 import space as S

OBS_DIM, N_SLOT, SLOT_F, SELF_F, N_TYPE, N_TROOP = 96, 16, 5, 16, 17, 5
(A_NOOP, A_ATTACK, A_BOAT, A_RETREAT, A_CITY, A_FACTORY, A_DEFENSE, A_PORT, A_SAM, A_SILO, A_WARSHIP,
 A_ATOM, A_HBOMB, A_MIRV, A_MOVE_WS, A_UPGRADE, A_DELETE) = range(N_TYPE)
ACTION_NAMES = ("noop", "attack", "boat_attack", "retreat", "build_city", "build_factory", "build_defense", "build_port", "build_sam", "build_silo",
                "build_warship", "atom", "hbomb", "mirv", "move_warship", "upgrade", "delete_unit")
BUILD_OF = {A_CITY: "City", A_FACTORY: "Factory", A_DEFENSE: "Defense Post", A_PORT: "Port", A_SAM: "SAM Launcher", A_SILO: "Missile Silo"}
NUKE_OF = {A_ATOM: "Atom Bomb", A_HBOMB: "Hydrogen Bomb", A_MIRV: "MIRV"}
NUKE_GOLD = {A_ATOM: 750_000, A_HBOMB: 5_000_000, A_MIRV: 10_000_000}       # seuils FIXES du masque de reference (§4.1), distincts de nos couts moteur
TARGETED = {A_ATTACK, A_BOAT, A_ATOM, A_HBOMB, A_MIRV, A_MOVE_WS}
SEA_TYPES = {A_BOAT, A_ATOM, A_HBOMB, A_MIRV, A_MOVE_WS}
BANDS = {"City": (0.8, None, 1.0), "Factory": (0.8, None, 1.0), "Defense Post": (0.2, 0.4, 0.3), "SAM Launcher": (0.2, 0.4, 0.3), "Missile Silo": (0.4, 0.6, 0.5)}   # §5.4 (bas, haut, repli)

WEIGHTS_DIR = os.environ.get("OFSI_EXT_WEIGHTS_DIR", "/home/user/ext_refs/weights_josh")
VARIANTS = {"v19b": ("v19b/best_model.pt", "27c58dc5395db5d91a4fa9bb7ce5f75ddd0262b0f6a50cdb816ba42918821868"),
            "best": ("best_model.pt", "318595890c88c67d5b3bfd933e18f8b8615a88c188e84f7326af372ce7b820b1")}       # docs/FAISABILITE_REFERENCES_PUBLIQUES.md, addendum
SHAPES = {"backbone.0.weight": (512, 96), "backbone.0.bias": (512,), "backbone.2.weight": (512, 512), "backbone.2.bias": (512,),
          "backbone.4.weight": (256, 512), "backbone.4.bias": (256,), "action_type_head.weight": (17, 256), "action_type_head.bias": (17,),
          "target_head.weight": (16, 256), "target_head.bias": (16,), "troop_head.weight": (5, 256), "troop_head.bias": (5,),
          "value_head.weight": (1, 256), "value_head.bias": (1,)}
GRID_CELLS = 32                              # grille grid2 de l'adaptateur : blk = ceil(max(W, H) / 32)


class WeightsRefused(RuntimeError):
    """Fichier de poids refuse (empreinte, cles ou formes inattendues, ou chargement weights_only impossible)."""


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


_W_CACHE = {}


def load_weights(path, expected_sha):
    """SHA-256 verifie AVANT le depickling ; puis weights_only=True ; puis cles/formes exactes. Retourne {cle: torch.Tensor float32}."""
    path = str(path); key = (path, expected_sha)
    if key in _W_CACHE: return _W_CACHE[key]
    if not os.path.isfile(path): raise WeightsRefused(f"poids introuvables : {path}")
    got = sha256_file(path)
    if got != expected_sha: raise WeightsRefused(f"SHA-256 inattendu pour {path} : {got} (attendu {expected_sha})")
    import torch
    try: sd = torch.load(path, map_location="cpu", weights_only=True)
    except Exception as e: raise WeightsRefused(f"chargement weights_only refuse : {type(e).__name__}: {e}")
    if isinstance(sd, dict) and "model" in sd and isinstance(sd["model"], dict): sd = sd["model"]
    if not isinstance(sd, dict) or set(sd) != set(SHAPES): raise WeightsRefused(f"cles inattendues : {sorted(sd) if isinstance(sd, dict) else type(sd).__name__}")
    for k, shp in SHAPES.items():
        if tuple(sd[k].shape) != shp: raise WeightsRefused(f"forme inattendue {k} : {tuple(sd[k].shape)} != {shp}")
    sd = {k: v.detach().to(torch.float32).contiguous() for k, v in sd.items()}
    _W_CACHE[key] = sd
    return sd


class Net:
    """MLP de la spec §3 : 96 -> 512 -> 512 -> 256 (ReLU) puis 4 tetes lineaires. Inference CPU float32, sans etat."""
    def __init__(self, sd):
        import torch
        self.torch = torch; self.sd = sd
    def forward(self, x):
        T = self.torch; sd = self.sd
        with T.inference_mode():
            h = T.as_tensor(np.asarray(x, np.float32)).reshape(1, OBS_DIM)
            for i in (0, 2, 4): h = T.relu(T.nn.functional.linear(h, sd[f"backbone.{i}.weight"], sd[f"backbone.{i}.bias"]))
            out = {k: T.nn.functional.linear(h, sd[f"{k}_head.weight"], sd[f"{k}_head.bias"])[0].numpy().astype(np.float64) for k in ("action_type", "target", "troop", "value")}
        out["value"] = float(out["value"][0]); return out


# ------------------------------------------------------------------ geometrie (grille grossiere grid2) : §2.3-§2.4
def grid_geometry(grid, W, H):
    """grid = [>=4, 32, 32] (canaux terre, moi, allie, autre ; fractions d'echantillons par cellule). Retourne None si absente ou vide."""
    if grid is None: return None
    g = np.asarray(grid, np.float64)
    if g.ndim != 3 or g.shape[0] < 4 or not g[:4].any(): return None
    blk = max(1, math.ceil(max(W, H) / GRID_CELLS)); gw, gh = min(GRID_CELLS, math.ceil(W / blk)), min(GRID_CELLS, math.ceil(H / blk))
    land, mine, ally, foe = (g[c, :gh, :gw] for c in range(4))
    neutral = np.clip(land - mine - ally - foe, 0.0, None); neutral[neutral < 1e-6] = 0.0
    cw = np.array([min(blk, W - x * blk) for x in range(gw)], np.float64); ch = np.array([min(blk, H - y * blk) for y in range(gh)], np.float64)
    return {"blk": blk, "gw": gw, "gh": gh, "W": W, "H": H, "land": land, "mine": mine, "foe": foe, "neutral": neutral, "area": np.outer(ch, cw)}


def _n4(y, x, gh, gw):
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        yy, xx = y + dy, x + dx
        if 0 <= yy < gh and 0 <= xx < gw: yield yy, xx


def _center(geo, y, x):
    b = geo["blk"]; return (min(geo["W"], x * b + b / 2.0), min(geo["H"], y * b + b / 2.0))


def _components(cells, gh, gw):
    cells = set(cells); seen = set(); comps = []
    for c in sorted(cells):
        if c in seen: continue
        seen.add(c); stack = [c]; comp = []
        while stack:
            cur = stack.pop(); comp.append(cur)
            for nb in _n4(cur[0], cur[1], gh, gw):
                if nb in cells and nb not in seen: seen.add(nb); stack.append(nb)
        comps.append(sorted(comp))
    return comps


def wilderness(geo):
    """Pseudo-voisins « terre sauvage » (§2.3) : composantes 4-connexes de cellules contenant de la terre NEUTRE et touchant mon territoire
    (cellule mixte ou voisine d'une cellule a moi). Taille estimee = min(tuiles neutres des cellules, 4 x blk x contacts) (ref. : frange + 3 couches BFS)."""
    if geo is None: return []
    gh, gw, mine, neu = geo["gh"], geo["gw"], geo["mine"], geo["neutral"]; fr = {}
    for y in range(gh):
        for x in range(gw):
            if neu[y, x] <= 0: continue
            k = (1 if mine[y, x] > 0 else 0) + sum(1 for yy, xx in _n4(y, x, gh, gw) if mine[yy, xx] > 0)
            if k: fr[(y, x)] = k
    out = []
    for comp in _components(fr, gh, gw):
        ntiles = float(sum(neu[y, x] * geo["area"][y, x] for y, x in comp)); contact = sum(fr[c] for c in comp)
        out.append({"tiles": max(1, int(round(min(ntiles, 4.0 * geo["blk"] * contact)))), "cells": comp})
    return out


def my_centroids(geo):
    """Centroides des composantes de MA frontiere (§2.4) : composantes 4-connexes de mes cellules ; centroide des cellules frontiere de chacune
    (cellule non entierement a moi, ou voisine d'une cellule sans moi, ou au bord de la carte)."""
    if geo is None: return []
    gh, gw, mine = geo["gh"], geo["gw"], geo["mine"]; cells = [(y, x) for y in range(gh) for x in range(gw) if mine[y, x] > 0]; out = []
    for comp in _components(cells, gh, gw):
        bd = [(y, x) for y, x in comp if mine[y, x] < 0.99 or len(list(_n4(y, x, gh, gw))) < 4 or any(mine[yy, xx] <= 0 for yy, xx in _n4(y, x, gh, gw))] or comp
        pts = [_center(geo, y, x) for y, x in bd]; out.append((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)))
    return out


def foe_contact_points(geo):
    """Centres des cellules contenant du territoire « autre » au contact du mien (cellule mixte ou voisine 4-connexe d'une des miennes)."""
    if geo is None: return []
    gh, gw, mine, foe = geo["gh"], geo["gw"], geo["mine"], geo["foe"]
    return [_center(geo, y, x) for y in range(gh) for x in range(gw) if foe[y, x] > 0 and (mine[y, x] > 0 or any(mine[yy, xx] > 0 for yy, xx in _n4(y, x, gh, gw)))]


def player_hints(cands, W, H):
    """Positions CONNUES de tuiles d'un joueur, tirees de nos candidats : cotes cibles `boat` (coordonnees tuiles) et cibles `nuke` (normalisees)."""
    out = {}
    for c in (cands or {}).get("boat", []) or []:
        if c.get("owner") is not None: out.setdefault(c["owner"], []).append((float(c["x"]), float(c["y"])))
    for c in (cands or {}).get("nuke", []) or []:
        if c.get("owner") is not None: out.setdefault(c["owner"], []).append((float(c["x"]) * W, float(c["y"]) * H))
    return out


def _min_l1(cs, ps):
    return min((abs(a[0] - b[0]) + abs(a[1] - b[1]) for a in cs for b in ps), default=None)


def _rel(r):
    if isinstance(r, (int, float)) and not isinstance(r, bool): return float(r)
    return float({"Hostile": 0, "Distrustful": 1, "Neutral": 2, "Friendly": 3}.get(str(r), 2))


# ------------------------------------------------------------------ observation (96) : §2
def build_neighbors(st, cands, geo):
    """Liste ordonnee des voisins (§2.2) : joueurs listes par state2 + pseudo-voisins de terre sauvage ; tri stable (voisin terrestre d'abord, puis tuiles decroissantes)."""
    W, H = st["map"]["w"], st["map"]["h"]; diag = float(W + H); cents = my_centroids(geo); contact = foe_contact_points(geo); hints = player_hints(cands, W, H)
    nb = []
    for i, p in enumerate(st.get("players", [])):
        pts = (list(contact) if p.get("border") else []) + hints.get(p["id"], [])
        d = _min_l1(cents, pts) if cents and pts else None
        nb.append({"kind": "player", "id": p["id"], "st_idx": i, "tiles": float(p["tiles"]), "troops": float(p["troops"]), "relation": _rel(p.get("relation", 2)),
                   "land": bool(p.get("border")), "allied": bool(p.get("allied")), "distance": 1.0 if d is None else min(1.0, d / diag)})
    for k, w in enumerate(wilderness(geo)):
        nb.append({"kind": "wild", "id": f"wilderness_{k}", "st_idx": None, "tiles": float(w["tiles"]), "troops": 0.0, "relation": 0.0, "land": True, "allied": False, "distance": 0.0})
    nb.sort(key=lambda n: (0 if n["land"] else 1, -n["tiles"]))
    return nb


def build_observation(st, cands, grid, mem):
    """Vecteur de 96 flottants (§2.1-§2.2) depuis NOTRE etat. mem = {'tick0', 'last_build', 'last_ok'} (etat interne de l'agent)."""
    me = st["self"]; W, H = st["map"]["w"], st["map"]["h"]; total = float(max(1, W * H)); u = me.get("units", {}) or {}
    geo = grid_geometry(grid, W, H); nb = build_neighbors(st, cands, geo); n_wild = sum(1 for n in nb if n["kind"] == "wild")
    v = np.zeros(OBS_DIM, np.float32)
    v[0] = me["tiles"] / total; v[1] = me["troops"] / 1e5; v[2] = me["gold"] / 1e6; v[3] = me["tiles"] / total
    v[4] = len(st.get("incomingAttacks", [])) / 10.0; v[5] = len(st.get("outgoingAttacks", [])) / 10.0; v[6] = len(st.get("units", [])) / 20.0
    v[7] = (int(st.get("nOthersAlive", len(st.get("players", [])))) + n_wild) / float(N_SLOT)
    v[8] = float(u.get("Missile Silo", 0) > 0); v[9] = float(u.get("Port", 0) > 0); v[10] = float(u.get("SAM Launcher", 0) > 0)
    v[11] = u.get("Warship", 0) / 5.0; v[12] = (u.get("Atom Bomb", 0) + u.get("Hydrogen Bomb", 0) + u.get("MIRV", 0)) / 5.0
    v[13] = max(0, st.get("tick", 0) - (mem.get("tick0") if mem.get("tick0") is not None else st.get("tick", 0))) / 1e5
    v[14] = float(mem.get("last_build", 0)); v[15] = float(bool(mem.get("last_ok", False)))
    for i, n in enumerate(nb[:N_SLOT]):
        b = SELF_F + SLOT_F * i
        v[b:b + SLOT_F] = [n["tiles"] / total, n["troops"] / 1e5, n["relation"] / 3.0, float(n["land"]), n["distance"]]
    return v, nb, geo


# ------------------------------------------------------------------ masques et traduction : §4-§5
def _ptr_ok(obs, tname, dom, i):
    o, sz = S.OFF[dom]; pm = obs.get("ptr_mask")
    return pm is not None and 0 <= i < sz and bool(pm[S.T[tname], o + i])


def _has_coast(st, cands, geo):
    """Approximation de « une de mes ~200 premieres tuiles frontiere touche l'eau » (§4.1, incertain) : cellule a moi contenant de l'eau,
    ou candidat de construction cotier, ou candidat `boat`, ou un port."""
    if (st["self"].get("units") or {}).get("Port", 0) > 0 or (cands or {}).get("boat"): return True
    if any(c.get("shore") for k in S.BUILD_KINDS for c in (cands or {}).get("tiles_" + k, []) or []): return True
    return bool(geo is not None and ((geo["mine"] > 0) & (geo["land"] < 0.99)).any())


class Translator:
    """Pour chaque (type, cible), decide si NOTRE espace d'actions peut l'exprimer et construit le triplet (type_OFSI, pointeur, parametre)."""
    def __init__(self, obs, st, cands, nb, geo, rng):
        self.obs, self.st, self.cands, self.nb, self.geo, self.rng = obs, st, cands or {}, nb[:N_SLOT], geo, rng
        self.W, self.H = st["map"]["w"], st["map"]["h"]; self.units = st["self"].get("units", {}) or {}

    def _boat_idx(self, pid):
        if self.units.get("Port", 0) <= 0: return None                        # exige un port, comme l'executeur de reference (§5.2)
        for j, c in enumerate(self.cands.get("boat", [])[:S.OFF["boat"][1]]):
            if c.get("owner") == pid and _ptr_ok(self.obs, "BOAT", "boat", j): return j
        return None

    def _nuke_idx(self, a, pid):
        for j, c in enumerate(self.cands.get("nuke", [])[:S.OFF["nuke"][1]]):
            if c.get("owner") == pid and _ptr_ok(self.obs, "NUKE_" + NUKE_OF[a], "nuke", j): return j
        return None

    def _hint(self, pid):
        h = player_hints(self.cands, self.W, self.H).get(pid); return h[0] if h else None

    def _ws_idx(self, pid, tname):
        hint = self._hint(pid) if pid is not None else None
        ok = [j for j in range(len(self.cands.get("warship", [])[:S.OFF["warship"][1]])) if _ptr_ok(self.obs, tname, "warship", j)]
        if not ok: return None
        if tname == "MOVE_WARSHIPS":
            if hint is None: return None
            ref = hint
        else:
            port = next((x for x in self.st.get("units", []) if x["type"] == "Port"), None)
            if port is None: return ok[0]
            ref = (port["x"], port["y"])
        c = self.cands["warship"]
        return min(ok, key=lambda j: (abs(c[j]["x"] * self.W - ref[0]) + abs(c[j]["y"] * self.H - ref[1]), j))

    def target_ok(self, a, i):
        """La cible i (slot) est-elle exprimable pour le type a ?"""
        if i >= len(self.nb): return False
        n = self.nb[i]
        if a == A_ATTACK:
            if n["kind"] == "wild": return bool(self.obs["type_mask"][S.T["ATTACK_NEUTRAL"]])
            return n["st_idx"] < S.OFF["players"][1] and _ptr_ok(self.obs, "ATTACK_PLAYER", "players", n["st_idx"])
        if n["kind"] == "wild": return False
        if a == A_BOAT: return self._boat_idx(n["id"]) is not None
        if a in NUKE_OF: return self._nuke_idx(a, n["id"]) is not None
        if a == A_MOVE_WS: return self._ws_idx(n["id"], "MOVE_WARSHIPS") is not None
        return False

    def type_ok(self, a):
        o = self.obs
        if a == A_NOOP: return True
        if a in TARGETED: return any(self.target_ok(a, i) for i in range(len(self.nb)))
        if a == A_RETREAT: return self._retreat_idx() is not None
        if a in BUILD_OF: return any(_ptr_ok(o, "BUILD_" + BUILD_OF[a], "tiles_" + BUILD_OF[a], j) for j in range(S.OFF["tiles_" + BUILD_OF[a]][1]))
        if a == A_WARSHIP: return self._ws_idx(None, "BUILD_Warship") is not None
        if a == A_UPGRADE: return self._first(A_UPGRADE) is not None
        if a == A_DELETE: return self._first(A_DELETE) is not None
        return False

    def _retreat_idx(self):
        oa = self.st.get("outgoingAttacks", []); k = len(oa) - 1
        if k < 0 or oa[k].get("retreating"): return None                          # reference : DERNIERE attaque sortante, si elle ne bat pas deja en retraite
        return k if _ptr_ok(self.obs, "CANCEL_ATTACK", "myatt", k) else None

    def _first(self, a):
        tname, dom = ("UPGRADE", "upgrade") if a == A_UPGRADE else ("DELETE_UNIT", "myunit")
        idx = [j for j in range(S.OFF[dom][1]) if _ptr_ok(self.obs, tname, dom, j)]
        if not idx: return None
        return idx[0] if a == A_UPGRADE else idx[-1]                              # amelioration : premiere ameliorable ; suppression : derniere unite

    def _build_idx(self, kind):
        dom = "tiles_" + kind; cs = self.cands.get(dom, []); ok = [j for j in range(min(len(cs), S.OFF[dom][1])) if _ptr_ok(self.obs, "BUILD_" + kind, dom, j)]
        if not ok: return None
        if kind == "Port": return ok[int(self.rng.integers(len(ok)))]
        refs = foe_contact_points(self.geo) or [(self.W / 2.0, self.H / 2.0)]       # §5.4 : distance a l'ennemi au contact ; a defaut, au centre de la carte
        sc = sorted(ok, key=lambda j: (min(abs(cs[j]["x"] * self.W - r[0]) + abs(cs[j]["y"] * self.H - r[1]) for r in refs), j))
        lo_f, hi_f, fb = BANDS[kind]; n = len(sc); lo = int(math.floor(n * lo_f))
        band = sc[lo:] if hi_f is None else sc[lo:max(int(math.floor(n * hi_f)), lo + 1)]
        if not band: return sc[min(n - 1, int(math.floor(n * fb)))] if hi_f is not None else sc[-1]
        return band[int(self.rng.integers(len(band)))]

    def translate(self, a, i, b):
        """-> (type_OFSI, pointeur, parametre) ou None (aucune correspondance legale : action nulle)."""
        frac = float(min(1.0, max(0.1, (b + 1) * 0.2)))
        n = self.nb[i] if i < len(self.nb) else None
        if a == A_NOOP: return None
        if a == A_ATTACK and n is not None and self.target_ok(a, i):
            if n["kind"] == "wild": return (S.T["ATTACK_NEUTRAL"], 0, frac)
            return (S.T["ATTACK_PLAYER"], S.OFF["players"][0] + n["st_idx"], frac)
        if a == A_BOAT and n is not None and n["kind"] == "player":
            j = self._boat_idx(n["id"]); return None if j is None else (S.T["BOAT"], S.OFF["boat"][0] + j, frac)
        if a in NUKE_OF and n is not None and n["kind"] == "player":
            j = self._nuke_idx(a, n["id"]); return None if j is None else (S.T["NUKE_" + NUKE_OF[a]], S.OFF["nuke"][0] + j, 0)
        if a == A_MOVE_WS and n is not None and n["kind"] == "player":
            j = self._ws_idx(n["id"], "MOVE_WARSHIPS"); return None if j is None else (S.T["MOVE_WARSHIPS"], S.OFF["warship"][0] + j, 0)
        if a == A_RETREAT:
            k = self._retreat_idx(); return None if k is None else (S.T["CANCEL_ATTACK"], S.OFF["myatt"][0] + k, 0)
        if a in BUILD_OF:
            j = self._build_idx(BUILD_OF[a]); return None if j is None else (S.T["BUILD_" + BUILD_OF[a]], S.OFF["tiles_" + BUILD_OF[a]][0] + j, 0)
        if a == A_WARSHIP:
            j = self._ws_idx(None, "BUILD_Warship"); return None if j is None else (S.T["BUILD_Warship"], S.OFF["warship"][0] + j, 0)
        if a in (A_UPGRADE, A_DELETE):
            j = self._first(a); dom, tn = ("upgrade", "UPGRADE") if a == A_UPGRADE else ("myunit", "DELETE_UNIT")
            return None if j is None else (S.T[tn], S.OFF[dom][0] + j, 0)
        return None


def reference_masks(st, cands, nb, geo, costs):
    """Masques de la REFERENCE, approximes depuis notre etat (§4.1) : type [17], cible terrestre [16], cible maritime [16]."""
    me = st["self"]; u = me.get("units", {}) or {}; gold, troops = me["gold"], me["troops"]; costs = costs or {}
    land = np.zeros(N_SLOT); sea = np.zeros(N_SLOT); coast = _has_coast(st, cands, geo); port = u.get("Port", 0) > 0
    for i, n in enumerate(nb[:N_SLOT]):
        if n["kind"] == "wild": land[i] = 1.0; continue
        if n["land"] and not n["allied"]: land[i] = 1.0
        if not n["allied"] and (coast or port): sea[i] = 1.0
    nunits = len(st.get("units", [])); silo = u.get("Missile Silo", 0) > 0; seaok = sea.any()
    afford = lambda k: gold >= costs.get(k, float("inf"))
    m = np.zeros(N_TYPE, bool); m[A_NOOP] = True
    m[A_ATTACK] = land.any() and troops > 10; m[A_BOAT] = seaok and troops > 10; m[A_RETREAT] = len(st.get("outgoingAttacks", [])) > 0
    for a, k in BUILD_OF.items(): m[a] = afford(k)
    m[A_PORT] = m[A_PORT] and coast; m[A_WARSHIP] = afford("Warship") and port
    for a in NUKE_OF: m[a] = silo and gold >= NUKE_GOLD[a] and seaok
    m[A_MOVE_WS] = u.get("Warship", 0) > 0 and seaok; m[A_UPGRADE] = nunits > 0 and gold >= 50_000
    m[A_DELETE] = nunits > 0 and bool((st.get("win") or {}).get("canDeleteUnit", True))
    return m, land, sea


def _pick(logits, mask, rng, greedy):
    z = np.where(mask, logits, -np.inf)
    if not np.isfinite(z).any(): return 0
    if greedy: return int(np.argmax(z))
    p = np.exp(z - z[np.isfinite(z)].max()); p /= p.sum(); c = np.cumsum(p)
    k = int(np.searchsorted(c, rng.random() * c[-1], side="right")); k = min(k, len(p) - 1)
    while not mask[k]: k -= 1                                                   # garde-fou numerique : jamais un indice masque
    return k


class AlphaFrontAgent:
    """Interface OFSI : act(obs, st, costs, cands) -> liste d'au plus 1 triplet (type, pointeur, parametre)."""
    def __init__(self, variant="v19b", greedy=False, seed=0, weights_dir=None, state_dict=None):
        if variant not in VARIANTS: raise ValueError(f"variante inconnue {variant!r} (connues : {sorted(VARIANTS)})")
        rel, sha = VARIANTS[variant]; self.variant, self.greedy, self.seed = variant, bool(greedy), int(seed)
        self.weights_path = str(pathlib.Path(weights_dir or WEIGHTS_DIR) / rel); self.weights_sha256 = sha
        if state_dict is not None:                                             # TESTS UNIQUEMENT : poids injectes (jamais par make_agent)
            self.weights_path, self.weights_sha256 = None, "injecte"; self.net = Net(state_dict)
        else: self.net = Net(load_weights(self.weights_path, sha))
        self.rng = np.random.default_rng(self.seed)
        self.mem = {"tick0": None, "last_build": 0, "last_ok": False}
        self.diag = {"decisions": 0, "spawn": 0, "noop": 0, "emitted": 0, "null_action": 0, "null_by_type": {}, "chosen": {}, "ref_allowed_ours_not": 0}
        self.last = None

    def act(self, obs, st, costs, cands):
        if st.get("spawnPhase"):                                               # pas de tete d'apparition chez la reference : regle declaree, uniforme sur nos candidats (§6.2)
            pl = np.flatnonzero(obs["ptr_mask"][S.T["SPAWN"]]); self.diag["spawn"] += 1
            return [(S.T["SPAWN"], int(pl[int(self.rng.integers(len(pl)))]), 0)] if len(pl) else []
        if self.mem["tick0"] is None: self.mem["tick0"] = st.get("tick", 0)    # origine du temps = 1re decision apres l'apparition (§2.1, indice 13)
        x, nb, geo = build_observation(st, cands, obs.get("grid") if isinstance(obs, dict) else None, self.mem)
        tr = Translator(obs, st, cands, nb, geo, self.rng); ref, land, sea = reference_masks(st, cands, nb, geo, costs)
        tmask = {a: ((land > 0) if a == A_ATTACK else (sea > 0)) & np.array([tr.target_ok(a, i) for i in range(N_SLOT)], bool) for a in TARGETED}
        ours = np.array([bool(tmask[a].any()) if a in TARGETED else tr.type_ok(a) for a in range(N_TYPE)], bool)     # cibles : (masque de reference) ET (exprimable chez nous)
        m = ref & ours; m[A_NOOP] = True
        self.diag["ref_allowed_ours_not"] += int((ref & ~ours).sum())
        out = self.net.forward(x); a = _pick(out["action_type"], m, self.rng, self.greedy)
        tm = tmask[a] if a in TARGETED else np.ones(N_SLOT, bool)              # types non cibles : cible tiree sans masque (sans effet), comme la reference
        i = _pick(out["target"], tm, self.rng, self.greedy)
        b = _pick(out["troop"], np.ones(N_TROOP, bool), self.rng, self.greedy)
        act = tr.translate(a, i, b) if a != A_NOOP else None
        name = ACTION_NAMES[a]; d = self.diag; d["decisions"] += 1; d["chosen"][name] = d["chosen"].get(name, 0) + 1
        if a == A_NOOP: d["noop"] += 1
        elif act is None: d["null_action"] += 1; d["null_by_type"][name] = d["null_by_type"].get(name, 0) + 1
        else: d["emitted"] += 1
        self.mem["last_ok"] = (a == A_NOOP) or act is not None                  # semantique « ordre emis », pas « accepte par le moteur » (§2.1, indices 14-15)
        self.mem["last_build"] = (1 if act is not None else -1) if (a in BUILD_OF or a == A_WARSHIP) else 0
        self.last = {"obs": x, "type": a, "target": i, "troop": b, "value": out["value"], "neighbors": nb[:N_SLOT], "act": act}
        return [act] if act is not None else []


def parse_spec(spec):
    """'ext:alphafront[:v19b|:best][:greedy]' -> (variante, glouton)."""
    parts = spec.split(":")
    if parts[:2] != ["ext", "alphafront"]: raise ValueError(f"spec invalide : {spec!r}")
    variant, greedy = "v19b", False
    for p in parts[2:]:
        if p in VARIANTS: variant = p
        elif p == "greedy": greedy = True
        elif p == "sample": greedy = False
        else: raise ValueError(f"option inconnue {p!r} dans {spec!r}")
    return variant, greedy


def make_from_spec(spec, seed=0):
    variant, greedy = parse_spec(spec); return AlphaFrontAgent(variant=variant, greedy=greedy, seed=seed)
