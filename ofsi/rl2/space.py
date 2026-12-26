"""Espace d'actions v2 : hierarchique (type -> pointeur vers candidat legal -> parametre), masquage dynamique exact, jusqu'a M actions/decision.
Couvre TOUS les intents de gameplay du moteur (voir registry/coverage.md). Les candidats et leur legalite viennent du moteur (cands.mts/state2.mts)."""
import math, os
import numpy as np

# --- PROFIL D'OBSERVATION (variable d'environnement OFSI_OBS) : v2 = 24 joueurs (historique, tous les anciens checkpoints) ; v3 = 64 joueurs listes par PERTINENCE STRATEGIQUE + resume agrege des joueurs restants.
# Un processus = un profil (les dimensions du reseau en dependent) ; les checkpoints enregistrent le leur (`arch.n_players`, `arch.agg`).
OBS_PROFILE = os.environ.get("OFSI_OBS", "v2")
# v4 (OPT-IN, docs/PLAN_VISION_ET_INVASION.md) = v3 (memes 64 joueurs + agregat) + vues geographiques multi-echelles + jetons navals + candidats `boat` enrichis (bloc V4 plus bas).
V4 = OBS_PROFILE == "v4"
N_PLAYERS = int(os.environ.get("OFSI_N_PLAYERS", 64 if OBS_PROFILE in ("v3", "v4") else 24)); AGG = OBS_PROFILE in ("v3", "v4") or os.environ.get("OFSI_AGG") == "1"

M_SUB = 3                                   # actions par decision (autoregressif, doublons de type interdits)
FRAC_PROFILE = os.environ.get("OFSI_FRACS", "v1")      # "v1" : 5 fractions historiques (5, 15, 30, 50, 80 %) ; "fine" : 24 niveaux GEOMETRIQUES de 0,05 % a 95 % (mesure sur le professeur v5 : fraction mediane d'expansion neutre 0,4 %, bateaux 0,2 %, attaque de joueur 11 % ; la grille v1 sur-envoie jusqu'a ×12)
FRACS = (np.geomspace(0.0005, 0.95, 24) if FRAC_PROFILE == "fine" else np.array([0.05, 0.15, 0.30, 0.50, 0.80])).astype(np.float32)
TYPES = ["STOP", "ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT", "BUILD_City", "BUILD_Port", "BUILD_Defense Post", "BUILD_Factory", "BUILD_SAM Launcher", "BUILD_Missile Silo",
         "UPGRADE", "NUKE_Atom Bomb", "NUKE_Hydrogen Bomb", "NUKE_MIRV", "BUILD_Warship", "MOVE_WARSHIPS", "CANCEL_ATTACK", "CANCEL_BOAT", "DELETE_UNIT",
         "ALLY_REQUEST", "ALLY_REJECT", "ALLY_EXTEND", "ALLY_BREAK", "TARGET_PLAYER", "DONATE_GOLD", "DONATE_TROOPS", "EMBARGO_ON", "EMBARGO_OFF",
         "EMBARGO_ALL_ON", "EMBARGO_ALL_OFF", "SPAWN", "EMOJI"]
NT_BASE = len(TYPES)                        # 32 : types de tous les checkpoints existants (v2/v3/v4 sans escorte)
# --- ESCORTE NAVALE (OPT-IN : OFSI_OBS=v4 ET OFSI_ESCORT=1 ; v2/v3/v4 sans escorte STRICTEMENT inchanges) : docs/PLAN_VISION_ET_INVASION.md « Espace d'actions pour l'escorte ».
# Ajoute EN FIN de liste (indices existants inchanges) le type MOVE_WARSHIPS_N et le domaine de candidats `warship_dst` (destinations maritimes legales, adapter/escort.mts) :
#   type -> pointeur vers une destination -> parametre = part f de MA flotte deplacable vers cette destination (grille FRACS) ; N = min(k, max(1, ceil(f * k))) navires, les N PLUS PROCHES
#   de la destination parmi les k que le moteur accepte d'y deplacer (meme composante d'eau). Aucune regle de comportement : la politique choisit destination et part ; aucun lien automatique transport <-> navires.
ESCORT = os.environ.get("OFSI_ESCORT", "0") == "1"
if ESCORT and not V4: raise RuntimeError("OFSI_ESCORT=1 exige OFSI_OBS=v4 (l'escorte n'existe que dans le profil v4 ; v2/v3 inchanges)")
ESC_TYPE, ESC_DOM, ESC_NDST, ESC_KBOAT = "MOVE_WARSHIPS_N", "warship_dst", 16, 6      # type ajoute, domaine ajoute, taille du domaine, nombre de candidats `boat` derives (cote cible + milieu de route)
ESC_KINDS = 5                               # nature d'une destination : 0 cote cible boat, 1 milieu de route boat, 2 pres de mes cotes, 3 position d'un de mes transports, 4 cote cible d'un de mes transports
if ESCORT: TYPES = TYPES + [ESC_TYPE]
NT = len(TYPES)
T = {n: i for i, n in enumerate(TYPES)}
PARAM_TYPES = {T["ATTACK_NEUTRAL"], T["ATTACK_PLAYER"], T["BOAT"], T["DONATE_GOLD"], T["DONATE_TROOPS"], T["EMOJI"]} | ({T[ESC_TYPE]} if ESCORT else set())
# EMOJI : le parametre choisit parmi les 5 emojis a EFFET DE JEU sur les nations (index plat dans emojiTable) : paix, coeur, applaudissements, clown (-10 relation), doigt d'honneur (-100)
EMOJI_IDX = [27, 48, 16, 11, 14]
def param_valid_table():
    """[NT, len(FRACS)] bool : indices de parametre LEGAUX par type (STR-082). Defaut : tous ; EMOJI : len(EMOJI_IDX) premiers."""
    v = [[True] * len(FRACS) for _ in range(NT)]
    v[T["EMOJI"]] = [i < len(EMOJI_IDX) for i in range(len(FRACS))]
    return v
USES_PARAM = np.zeros(NT, bool); USES_PARAM[list(PARAM_TYPES)] = True
_PV = None
def param_violation(t, par):
    """STR-082 : vrai si un parametre ENTIER (indice de la tete de parametres) est hors du domaine legal du type t (param_valid_table) ; flottant (professeur a ratio continu) ou None : jamais.
    Compteur `mask_viol_param` (env2/ppo2/eval_big) DISTINCT des echecs de decodage (`invalid_exec`) : un indice hors domaine qui ne fait pas planter le decodeur reste visible."""
    global _PV
    if par is None or isinstance(par, float) or not USES_PARAM[t]: return False
    if _PV is None: _PV = param_valid_table()
    p = int(par); return not (0 <= p < len(_PV[t]) and _PV[t][p])
# --- MASQUES EXACTS (OPT-IN : OFSI_MASKFIX=1 ; defaut OFF = masques legacy STRICTEMENT inchanges, benchmarks/checkpoints reproduits) -------------------------------------------
#   ATTACK_NEUTRAL : legal seulement si une tuile neutre (terra nullius, terre franchissable) touche ma frontiere (self.neutralFront, adapter/state2.mts = test de AttackExecution) ;
#                    sans elle le moteur fait retreat() a l'init : ordre NUL (STR-002/085 : cible_faible_v1 e08, 21/21 ordres sans effet, aucune frontiere neutre).
#   DELETE_UNIT    : unite sur MON territoire ET sur terre (unit.delOk) ET cooldown expire (win.canDeleteUnit) : conditions de DeleteUnitExecution.init (navires en mer refuses, 0/13 acceptes).
# Exige l'adaptateur lance avec la MEME variable (le daemon herite de l'environnement) ; champ absent -> RuntimeError (jamais de repli silencieux sur le masque legacy).
# Changer le defaut exige une evaluation appariee pre-enregistree (le masque change les distributions comparees).
MASKFIX = os.environ.get("OFSI_MASKFIX", "0") == "1"
NO_PTR = {T["STOP"], T["ATTACK_NEUTRAL"], T["EMBARGO_ALL_ON"], T["EMBARGO_ALL_OFF"]}
BUILD_KINDS = ["City", "Port", "Defense Post", "Factory", "SAM Launcher", "Missile Silo"]
UNIT_T = ["Transport", "Warship", "Port", "Atom Bomb", "Hydrogen Bomb", "Trade Ship", "Missile Silo", "Defense Post", "SAM Launcher", "City", "MIRV", "Train", "Factory"]
UPG_T = ["City", "Port", "Factory", "SAM Launcher", "Missile Silo"]
NUKE_T = ["Atom Bomb", "Hydrogen Bomb", "MIRV"]

# --- banque de candidats : un seul tenseur [NB, FC], domaines a offsets fixes ---
FC = 24
import os as _os
SPAWNFEAT = _os.environ.get("OFSI_SPAWNFEAT", "legacy")     # "legacy" : masse/land (~1e-7, quasi invisible : DEFAUT, reproduit les benchmarks existants) ; "share" : part de masse terrestre c[2] (in [0,1]) -> a utiliser pour les modeles entraines apres le diagnostic d'apparition (journal 2026-12-02)
DOM = [("players", N_PLAYERS), ("boat", 24)] + [("tiles_" + k, 16) for k in BUILD_KINDS] + [("upgrade", 16), ("nuke", 16), ("warship", 8), ("myatt", 8), ("myboat", 8), ("myunit", 48), ("spawn", 64)]
NB_BASE = sum(sz for _, sz in DOM)          # banque de tous les checkpoints existants (352 en v3/v4 : 64 joueurs)
if ESCORT: DOM = DOM + [(ESC_DOM, ESC_NDST)]  # domaine AJOUTE EN FIN : offsets existants inchanges
OFF, o = {}, 0
for n, sz in DOM:
    OFF[n] = (o, sz); o += sz
NB = o                                      # 312 en v2, 352 en v3/v4, 368 avec l escorte
DOM_ID = np.concatenate([np.full(sz, i, np.int64) for i, (n, sz) in enumerate(DOM)])
N_UNITS, N_ATT = 48, 16
FP, FU, FA = 28, 20, 6
S_DIM = 48 + (8 if AGG else 0)
G = 32                                      # grille geographique GxG, 4 canaux

# --- PROFIL v4 (OFSI_OBS=v4 uniquement ; v2/v3 strictement inchanges) -------------------------------------------------------------------------
# Toutes les entrees v4 viennent de adapter/views4.mts (lecture seule, ce qu'un humain voit a l'ecran). Contrat :
#   grid     [G1C, 32, 32] : canaux 0..3 = grille v3 EXACTE (grid2 : terre, moi, allie, autre ; rafraichie tous les 5 pas) + V4_CH sur le MEME reseau de cellules (blk carre :
#                            proportions de la carte conservees, coin haut-gauche ; canal `onmap` = 1 sur la carte, 0 dans le remplissage)
#   grid_reg [NV, 32, 32]  : V2 regionale, carre centre sur la boite de mon territoire + 50 % (cote >= 64 tuiles) ; map_x/map_y/scale = position en coordonnees de CARTE
#   grid_loc [NV, 32, 32]  : V3 locale, 64 x 64 tuiles (2 tuiles/cellule) autour du front visible le plus dense (grille v3), sinon de la cote du 1er candidat `boat`, sinon de mon territoire
#   naval    [N_NAV, FN] + nmask : unites navales VISIBLES (navires de guerre, transports, marchands, ports) de TOUS les joueurs ; tri : adverses d'abord, puis distance a mon territoire
#   bank[boat, BOATX_OFF:BOATX_OFF+BOATX] : distance depart->cible (borne inf. de la route), navires de guerre adverses/propres a portee de la cible et du segment
V4_CH = ("onmap", "land", "shore", "mine", "ally", "hostile", "neutral", "my_landmass", "my_water", "my_struct", "hostile_struct", "my_port", "hostile_port", "my_ships",
         "hostile_warship", "hostile_transport", "map_x", "map_y", "scale")         # = adapter/views4.mts V4_CH (verifie a chaque appel par env2)
NV = len(V4_CH); G1C = 4 + NV
N_NAV, FN = 32, 16
NAV_T = ("Warship", "Transport", "Trade Ship", "Port")
BOATX_OFF, BOATX = 10, 6                    # colonnes de la banque `boat` TOUJOURS nulles en v2/v3 (10 caracteristiques utilisees sur FC=24)
V4_F16 = ("grid_reg", "grid_loc", "naval")   # cles flottantes AJOUTEES en v4 (en plus de `grid` elargie) ; masque booleen ajoute : nmask


def lg(x, s): return math.log1p(max(0.0, float(x))) / s


def player_feat(p, me_troops, max_rank_tiles):
    rel = [0.0] * 4; rel[int(p["relation"])] = 1.0 if isinstance(p["relation"], int) else 0.0
    if not isinstance(p["relation"], int): rel[{"Hostile": 0, "Distrustful": 1, "Neutral": 2, "Friendly": 3}.get(p["relation"], 2)] = 1.0
    ty = [0.0] * 3; ty[{"BOT": 0, "HUMAN": 1, "NATION": 2}.get(str(p["type"]).upper(), 0)] = 1.0
    f = [lg(p["tiles"], 12), lg(p["troops"], 14), min(4.0, p["troops"] / max(1.0, me_troops)) / 4.0, p["tiles"] / max(1, max_rank_tiles)] + rel + ty
    f += [float(p[k]) for k in ("allied", "traitor", "immune", "border", "canAttack", "canTrade", "embargoedByMe", "embargoesMe", "incomingRequest", "canAlly", "canDonateGold", "canDonateTroops", "canTarget", "canBreak", "canEmbargo", "canEmoji")]
    f += [1.0]
    return np.array(f + [0.0] * (FP - len(f)), np.float32)[:FP]


def build_obs(st, costs, cands, ctx):
    """st = state2 (dict), costs = {unit: gold}, cands = {'boat':[], 'tiles_<K>':[], 'upgrade':[], 'nuke':[], 'warship':[], 'spawn':[]}, ctx = {land_total, n_start, grid(np[4,G,G]), W, H, landmass_total}.
    Retourne dict de tableaux numpy + masques (type_mask [NT], ptr_mask [NT, NB])."""
    s = st["self"]; W, H = st["map"]["w"], st["map"]["h"]; mx = max(1, s["maxTroops"]); gold = s["gold"]; troops = s["troops"]
    w = st.get("win") or {}; land = max(1, w.get("landTiles") or ctx["land_total"]); thr = (w.get("thresholdTenths") or 800) / 1000.0     # VRAIE condition de victoire du moteur
    inc = sum(a["troops"] for a in st["incomingAttacks"] if not a["retreating"]); out_t = sum(a["troops"] for a in st["outgoingAttacks"])
    pl = st["players"][:N_PLAYERS]; max_rank = max([p["tiles"] for p in pl] + [s["tiles"], 1])
    u = s["units"]
    afford = [1.0 if gold >= costs.get(k, 1e18) else 0.0 for k in BUILD_KINDS + ["Warship"] + NUKE_T]
    sv = [lg(gold, 18), lg(troops, 15), troops / mx, s["tiles"] / land, min(1.5, s["tiles"] / (land * thr)), s["borderTiles"] / max(1, s["tiles"]), st["tick"] / 40000.0, float(s["immune"]), float(s["traitor"]), float(s["decaying"]),
          len(s["allies"]) / 4.0, s["tradingPartners"] / 8.0, s["boats"] / max(1, s["boatsMax"]), float(s["canEmbargoAll"]), lg(s["tradeGold"], 20), lg(s["trainGold"], 20), lg(s["piracyGold"], 20),
          inc / mx, out_t / mx, st["nOthersAlive"] / max(1, ctx["n_start"]), float(st["spawnPhase"]) if "spawnPhase" in st else 0.0]
    sv += [lg(u.get(k, 0), 4) for k in UNIT_T] + afford
    if AGG:                                                  # resume agrege des joueurs vivants NON listes (st['othersSummary'])
        sm = st.get('othersSummary') or {}; hc, ht, hr = sm.get('count', 0), sm.get('tiles', 0), sm.get('troops', 0)
        sv = sv + [0.0] * (48 - len(sv)) + [lg(hc, 9), lg(ht, 22), lg(hr, 24), lg(sm.get('maxTroops', 0), 20), lg(sm.get('maxTiles', 0), 20), sm.get('nations', 0) / max(1, hc), ht / land, min(4.0, sm.get('maxTroops', 0) / max(1.0, troops)) / 4.0]
    sv = np.array(sv + [0.0] * (S_DIM - len(sv)), np.float32)[:S_DIM]
    players = np.zeros((N_PLAYERS, FP), np.float32); pmask = np.zeros(N_PLAYERS, bool)
    for i, p in enumerate(pl): players[i] = player_feat(p, troops, max_rank); pmask[i] = True
    units = np.zeros((N_UNITS, FU), np.float32); umask = np.zeros(N_UNITS, bool); myu = st["units"][:N_UNITS]
    for i, x in enumerate(myu):
        oh = [0.0] * len(UNIT_T)
        if x["type"] in UNIT_T: oh[UNIT_T.index(x["type"])] = 1.0              # types transitoires (Shell, SAMMissile, MIRVWarhead) : vecteur nul, sans planter
        units[i, :len(UNIT_T) + 4] = oh + [x["level"] / 5.0, x["x"] / W, x["y"] / H, float(x["upgradable"])]; umask[i] = True
    atts = np.zeros((N_ATT, FA), np.float32); amask = np.zeros(N_ATT, bool)
    for i, a in enumerate(st["outgoingAttacks"][:8]): atts[i] = [1, a["troops"] / mx, float(a["retreating"]), float(a["target"] is not None), 0, 0]; amask[i] = True
    for i, a in enumerate(st["incomingAttacks"][:8]): atts[8 + i] = [0, a["troops"] / mx, float(a["retreating"]), 1, 0, 0]; amask[8 + i] = True
    bank = np.zeros((NB, FC), np.float32); bmask = np.zeros(NB, bool)

    def put(dom, i, vec):
        o, sz = OFF[dom]
        if i < sz: bank[o + i, :min(FC, len(vec))] = vec[:FC]; bmask[o + i] = True
    for i, p in enumerate(pl): put("players", i, players[i, :FC])
    for i, c in enumerate(cands.get("boat", [])[:24]):
        ot = [0.0] * 3
        if c["ownerType"]: ot[{"BOT": 0, "HUMAN": 1, "NATION": 2}.get(str(c["ownerType"]).upper(), 0)] = 1.0
        put("boat", i, np.array([c["x"] / W, c["y"] / H, c["landmassSize"] / land, float(c["owner"] is None), lg(c["ownerTiles"], 12), lg(c["ownerTroops"], 14), min(4.0, c["ownerTroops"] / max(1.0, troops)) / 4.0] + ot, np.float32))
    for k in BUILD_KINDS:
        for i, c in enumerate(cands.get("tiles_" + k, [])[:16]): put("tiles_" + k, i, np.array([c["x"], c["y"], float(c["shore"]), c["mag"], float(c["border"]), float(c["railOverlap"]), lg(c["cost"], 15)], np.float32))
    for i, c in enumerate(cands.get("upgrade", [])[:16]):
        oh = [0.0] * len(UPG_T)
        if c["type"] in UPG_T: oh[UPG_T.index(c["type"])] = 1.0
        put("upgrade", i, np.array(oh + [c["level"] / 5.0, c["x"] / W, c["y"] / H, lg(c["cost"][0] if c["cost"] else 1e12, 15), float(bool(c["cost"]) and gold >= c["cost"][0])], np.float32))
    for i, c in enumerate(cands.get("nuke", [])[:16]):
        put("nuke", i, np.array([c["x"], c["y"], lg(c["ownerTiles"], 12), lg(c["cost"], 18)], np.float32))
    for i, c in enumerate(cands.get("warship", [])[:8]): put("warship", i, np.array([c["x"], c["y"], lg(c["cost"], 15)], np.float32))
    for i, a in enumerate(st["outgoingAttacks"][:8]): put("myatt", i, np.array([a["troops"] / mx, float(a["retreating"])], np.float32))
    boats = [x for x in myu if x["type"] == "Transport"][:8]
    for i, b in enumerate(boats): put("myboat", i, np.array([b["x"] / W, b["y"] / H], np.float32))
    for i, x in enumerate(myu): put("myunit", i, units[i, :len(UNIT_T) + 4])
    for i, c in enumerate(cands.get("spawn", [])[:64]): put("spawn", i, np.array([c[0] / W, c[1] / H, (c[2] if SPAWNFEAT == "share" else c[2] / land)], np.float32))
    if ESCORT:
        v4c = ctx.get("v4") or {}
        for i, c in enumerate(cands.get(ESC_DOM, [])[:ESC_NDST]): put(ESC_DOM, i, esc_feat(c, v4c.get("warships") or [], W, H, v4c.get("range") or 130))
    # ---- masques de types et de pointeurs (exacts : fournis par le moteur) ----
    tm = np.zeros(NT, bool); pm = np.zeros((NT, NB), bool); spawn_phase = bool(st.get("spawnPhase", False))
    def ptr(t, dom, sel=None):
        o, sz = OFF[dom]; m = bmask[o:o + sz].copy()
        if sel is not None: m &= sel[:sz]
        pm[T[t], o:o + sz] = m; tm[T[t]] = bool(m.any())
    if spawn_phase:
        ptr("SPAWN", "spawn"); tm[T["STOP"]] = False
        o = {"self": sv, "players": players, "pmask": pmask, "units": units, "umask": umask, "atts": atts, "amask": amask, "bank": bank, "bmask": bmask, "type_mask": tm, "ptr_mask": pm, "grid": ctx["grid"]}
        return _v4_extend(o, st, cands, ctx, pl) if V4 else o
    tm[T["STOP"]] = True
    P = lambda key: np.array([bool(p[key]) for p in pl] + [False] * (N_PLAYERS - len(pl)), bool)
    notal = np.array([not p["allied"] for p in pl] + [False] * (N_PLAYERS - len(pl)), bool)
    ok_troops = troops > 2000
    if MASKFIX and ("neutralFront" not in s or any("delOk" not in x for x in myu)):
        raise RuntimeError("OFSI_MASKFIX=1 mais l'etat ne contient pas neutralFront/delOk : lancer l'adaptateur avec OFSI_MASKFIX=1 (adapter/state2.mts)")
    if ok_troops and (not MASKFIX or s["neutralFront"]): tm[T["ATTACK_NEUTRAL"]] = True
    if ok_troops: ptr("ATTACK_PLAYER", "players", P("border") & P("canAttack") & notal)
    if ok_troops and s["boats"] < s["boatsMax"] and troops > 5000: ptr("BOAT", "boat")
    for k in BUILD_KINDS:
        if gold >= costs.get(k, 1e18): ptr("BUILD_" + k, "tiles_" + k)
    up = np.array([bool(c["cost"]) and gold >= c["cost"][0] for c in cands.get("upgrade", [])[:16]] + [False] * 16, bool)[:16]
    ptr("UPGRADE", "upgrade", up)
    for nk in NUKE_T:
        if u.get("Missile Silo", 0) > 0 and gold >= costs.get(nk, 1e18): ptr("NUKE_" + nk, "nuke")
    if u.get("Port", 0) > 0 and gold >= costs.get("Warship", 1e18): ptr("BUILD_Warship", "warship")
    if u.get("Warship", 0) > 0: ptr("MOVE_WARSHIPS", "warship")
    if ESCORT: ptr(ESC_TYPE, ESC_DOM, np.array([c["nShips"] > 0 for c in cands.get(ESC_DOM, [])[:ESC_NDST]] + [False] * ESC_NDST, bool)[:ESC_NDST])      # legal ssi le moteur deplacerait >= 1 navire
    ptr("CANCEL_ATTACK", "myatt", np.array([not a["retreating"] for a in st["outgoingAttacks"][:8]] + [False] * 8, bool)[:8])
    del_ok = (lambda x: bool(x["delOk"]) and bool(w.get("canDeleteUnit", True))) if MASKFIX else (lambda x: True)
    ptr("CANCEL_BOAT", "myboat"); ptr("DELETE_UNIT", "myunit", np.array([x["type"] not in ("Transport", "Trade Ship", "Train") and del_ok(x) for x in myu] + [False] * N_UNITS, bool)[:N_UNITS])
    ptr("ALLY_REQUEST", "players", P("canAlly") | P("incomingRequest")); ptr("ALLY_REJECT", "players", P("incomingRequest"))
    ptr("ALLY_EXTEND", "players", P("allied")); ptr("ALLY_BREAK", "players", P("canBreak")); ptr("TARGET_PLAYER", "players", P("canTarget"))
    if gold > 0: ptr("DONATE_GOLD", "players", P("canDonateGold"))
    if troops > 0: ptr("DONATE_TROOPS", "players", P("canDonateTroops"))
    ptr("EMOJI", "players", P("canEmoji"))
    ptr("EMBARGO_ON", "players", P("canEmbargo") & ~P("embargoedByMe")); ptr("EMBARGO_OFF", "players", P("embargoedByMe"))
    if s["canEmbargoAll"]: tm[T["EMBARGO_ALL_ON"]] = True; tm[T["EMBARGO_ALL_OFF"]] = True
    o = {"self": sv, "players": players, "pmask": pmask, "units": units, "umask": umask, "atts": atts, "amask": amask, "bank": bank, "bmask": bmask, "type_mask": tm, "ptr_mask": pm, "grid": ctx["grid"]}
    return _v4_extend(o, st, cands, ctx, pl) if V4 else o


def _lc(n): return min(1.0, math.log1p(max(0, n)) / math.log(9.0))


def _seg_d2(px, py, ax, ay, bx, by):
    """Distance euclidienne au carre du point P au segment AB."""
    vx, vy = bx - ax, by - ay; L = vx * vx + vy * vy; t = 0.0 if L <= 0 else max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / L))
    qx, qy = ax + t * vx - px, ay + t * vy - py; return qx * qx + qy * qy


def boat_extra(c, ws, W, H, rng):
    """Enrichissement v4 d'un candidat `boat` (BOATX valeurs) a partir de positions VISIBLES : distance depart->cible / max(W,H) (borne inferieure de la route ; le moteur choisit le
    chemin), navires de guerre adverses a portee de la cible, adverses a portee du segment depart->cible, propres a portee du segment, propres a portee de la cible (echelle log), 1 (present).
    ws = [[x, y, rel]] (rel 0 = moi, 1 = allie, 2 = autre) ; rng = portee de ciblage des navires de guerre (moteur, warshipTargettingRange)."""
    mx = float(max(W, H, 1)); r2 = float(rng) ** 2; dx, dy = c["x"], c["y"]
    sx, sy = (c["src"] % W, c["src"] // W) if isinstance(c.get("src"), (int, float)) and not isinstance(c.get("src"), bool) else (dx, dy)
    hd = sum(1 for w in ws if w[2] == 2 and (w[0] - dx) ** 2 + (w[1] - dy) ** 2 <= r2); md = sum(1 for w in ws if w[2] == 0 and (w[0] - dx) ** 2 + (w[1] - dy) ** 2 <= r2)
    hs = sum(1 for w in ws if w[2] == 2 and _seg_d2(w[0], w[1], sx, sy, dx, dy) <= r2); ms = sum(1 for w in ws if w[2] == 0 and _seg_d2(w[0], w[1], sx, sy, dx, dy) <= r2)
    return [math.hypot(dx - sx, dy - sy) / mx, _lc(hd), _lc(hs), _lc(ms), _lc(md), 1.0]


def _v4_extend(o, st, cands, ctx, pl):
    """Ajoute les entrees v4 a l'observation v3 `o`. Aucune entree v3 n'est modifiee, sauf les colonnes BOATX de la banque `boat` (TOUJOURS nulles en v3).
    ctx['v4'] = sortie decodee de views4 (env2.Session._views4) ; absente (phase d'apparition, agent mort) -> vues et jetons navals nuls."""
    v = ctx.get("v4") or {}; W, H = st["map"]["w"], st["map"]["h"]; mx = float(max(W, H, 1)); z = lambda: np.zeros((NV, G, G), np.float32)
    o["grid"] = np.concatenate([np.asarray(ctx["grid"], np.float32), v["g1x"] if "g1x" in v else z()], 0)
    o["grid_reg"] = v["g2"] if "g2" in v else z(); o["grid_loc"] = v["g3"] if "g3" in v else z()
    nav = np.zeros((N_NAV, FN), np.float32); nm = np.zeros(N_NAV, bool)
    slot = {p["id"]: i for i, p in enumerate(pl)}; me = v.get("me") or {}; cx, cy = me.get("cx", W / 2), me.get("cy", H / 2)
    for i, r in enumerate((v.get("naval") or [])[:N_NAV]):
        ti, rel, oid, x, y, lvl = r; k = slot.get(oid); f = [0.0] * FN; f[int(ti)] = 1.0; f[4 + int(rel)] = 1.0
        f[7:15] = [x / W, y / H, lvl / 5.0, float(k is not None), (k + 1) / N_PLAYERS if k is not None else 0.0, math.hypot(x - cx, y - cy) / mx, 0.0, 1.0]
        nav[i] = f; nm[i] = True
    o["naval"] = nav; o["nmask"] = nm
    if "warships" in v:
        a, sz = OFF["boat"]
        for i, c in enumerate(cands.get("boat", [])[:sz]): o["bank"][a + i, BOATX_OFF:BOATX_OFF + BOATX] = boat_extra(c, v["warships"], W, H, v.get("range") or 130)
    return o


def esc_arch():
    """Champ `arch.escort` d'un reseau avec l'escorte (verifie au chargement, ofsi/rl2/model.py) : constantes du contrat, independantes du processus."""
    return {"type": ESC_TYPE, "dom": ESC_DOM, "n_dst": ESC_NDST, "nt": NT_BASE + 1, "nb": NB_BASE + ESC_NDST, "kinds": ESC_KINDS}


def esc_feat(c, ws, W, H, rng):
    """Caracteristiques d'une destination `warship_dst` (ESCORT) : x/W, y/H, nature one-hot (ESC_KINDS), rang du candidat/transport d'origine, navires deplacables (log), distance du plus proche / max(W,H),
    navires de guerre adverses et propres a portee de la destination (positions VISIBLES, vue v4), 1 (present)."""
    mx = float(max(W, H, 1)); r2 = float(rng) ** 2; x, y = c["x"], c["y"]; k = [0.0] * ESC_KINDS; k[int(c["kind"])] = 1.0
    hos = sum(1 for w in ws if w[2] == 2 and (w[0] - x) ** 2 + (w[1] - y) ** 2 <= r2); mine = sum(1 for w in ws if w[2] == 0 and (w[0] - x) ** 2 + (w[1] - y) ** 2 <= r2)
    return np.array([x / W, y / H] + k + [(c["ref"] + 1) / 24.0, _lc(c["nShips"]), c["d0"] / mx, _lc(hos), _lc(mine), 1.0], np.float32)


def esc_n(param, k):
    """Nombre de navires deplaces par MOVE_WARSHIPS_N : part f = FRACS[param] (flottant accepte : professeurs/tests) de k navires deplacables, au moins 1 ; param None -> 1."""
    f = float(param) if isinstance(param, float) else (float(FRACS[param]) if param is not None else 0.0)
    return int(min(k, max(1, math.ceil(f * k - 1e-9))))


def decode(t, ptr_idx, param, st, cands, me_units):
    """(type, indice dans la banque, parametre) -> intent moteur (sans clientID) ou None."""
    name = TYPES[t]; s = st["self"]; fr = float(param) if isinstance(param, float) else (float(FRACS[param]) if param is not None else 0.0)       # param FLOTTANT = fraction continue (professeurs a ratio dynamique uniquement) ; entier = indice dans FRACS (reseau neuronal)
    def at(dom): return ptr_idx - OFF[dom][0]
    if name == "STOP": return None
    if name == "SPAWN": c = cands["spawn"][at("spawn")]; return {"type": "spawn", "tile": c[3]}
    if name == "ATTACK_NEUTRAL": return {"type": "attack", "targetID": None, "troops": int(s["troops"] * fr)}
    if name == "ATTACK_PLAYER": return {"type": "attack", "targetID": st["players"][at("players")]["id"], "troops": int(s["troops"] * fr)}
    if name == "BOAT": return {"type": "boat", "dst": cands["boat"][at("boat")]["tile"], "troops": int(s["troops"] * fr)}
    if name.startswith("BUILD_") and name != "BUILD_Warship": k = name[6:]; return {"type": "build_unit", "unit": k, "tile": cands["tiles_" + k][at("tiles_" + k)]["tile"]}
    if name == "BUILD_Warship": return {"type": "build_unit", "unit": "Warship", "tile": cands["warship"][at("warship")]["tile"]}
    if name == "UPGRADE": c = cands["upgrade"][at("upgrade")]; return {"type": "upgrade_structure", "unit": c["type"], "unitId": c["id"], "amount": 1}
    if name.startswith("NUKE_"): return {"type": "build_unit", "unit": name[5:], "tile": cands["nuke"][at("nuke")]["tile"]}
    if name == "MOVE_WARSHIPS": return {"type": "move_warship", "unitIds": [x["id"] for x in me_units if x["type"] == "Warship"], "tile": cands["warship"][at("warship")]["tile"]}
    if ESCORT and name == ESC_TYPE: c = cands[ESC_DOM][at(ESC_DOM)]; return {"type": "move_warship", "unitIds": list(c["ships"][:esc_n(param, len(c["ships"]))]), "tile": c["tile"]}
    if name == "CANCEL_ATTACK": return {"type": "cancel_attack", "attackID": st["outgoingAttacks"][at("myatt")]["id"]}
    if name == "CANCEL_BOAT": return {"type": "cancel_boat", "unitID": [x for x in me_units if x["type"] == "Transport"][at("myboat")]["id"]}
    if name == "DELETE_UNIT": return {"type": "delete_unit", "unitId": me_units[at("myunit")]["id"]}
    pid = lambda: st["players"][at("players")]["id"]
    if name == "ALLY_REQUEST": return {"type": "allianceRequest", "recipient": pid()}
    if name == "ALLY_REJECT": return {"type": "allianceReject", "requestor": pid()}
    if name == "ALLY_EXTEND": return {"type": "allianceExtension", "recipient": pid()}
    if name == "ALLY_BREAK": return {"type": "breakAlliance", "recipient": pid()}
    if name == "TARGET_PLAYER": return {"type": "targetPlayer", "target": pid()}
    if name == "DONATE_GOLD": return {"type": "donate_gold", "recipient": pid(), "gold": int(s["gold"] * fr)}
    if name == "DONATE_TROOPS": return {"type": "donate_troops", "recipient": pid(), "troops": int(s["troops"] * fr)}
    if name == "EMBARGO_ON": return {"type": "embargo", "targetID": pid(), "action": "start"}
    if name == "EMBARGO_OFF": return {"type": "embargo", "targetID": pid(), "action": "stop"}
    if name == "EMOJI": return {"type": "emoji", "recipient": pid(), "emoji": EMOJI_IDX[param if param is not None else 0]}
    if name == "EMBARGO_ALL_ON": return {"type": "embargo_all", "action": "start"}
    if name == "EMBARGO_ALL_OFF": return {"type": "embargo_all", "action": "stop"}
    return None
