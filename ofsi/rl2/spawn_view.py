"""Perception PRE-APPARITION, profil « sv5 » (OPT-IN : OFSI_SPAWNVIEW=v5 ; v2/v3/v4 STRICTEMENT inchanges, aucune requete moteur ajoutee sans ce drapeau).

Source : adapter/spawnview.mts (lecture seule). Contrat d'information (docs/PROGRAMME_PERCEPTION_MULTICOMPETENCES.md §4) : carte statique + territoires DEJA
apparus et type de leur proprietaire (BOT / NATION / HUMAN) + effectifs annonces par la configuration publique ; jamais de positions futures, de RNG ni de
cellules du manifeste (sauf opt-in OFSI_SPAWNVIEW_PRIOR=1, canal separe et documente comme decision du proprietaire).

Sorties ajoutees a l'observation de la phase d'apparition (cles NOUVELLES ; aucune cle existante modifiee) :
  sv5_cand  [N_SPAWN, FV] : une ligne par candidat d'apparition, MEME ordre que le domaine `spawn` de la banque (space.OFF['spawn']) ; ligne = f(tuile, etat visible)
  sv5_cmask [N_SPAWN]     : candidat present (et, si OFSI_SPAWNVIEW_WAIT > 0, non deja occupe)
  sv5_map   [NCH, 32, 32] : trame statique + territoires visibles par type + candidats (+ prior opt-in), fractions de tuiles par cellule (reseau de cellules de grid2/views4)
  sv5_glob  [NG]          : tick, effectifs visibles / annonces, part INCONNUE (annonces non encore apparus) par type, echelle de la carte
Le modele (ofsi/rl2/model.py) n'est PAS modifie : ces cles sont ignorees par PolicyV2 ; leur exploitation est le lot suivant (docs/PROGRAMME_PERCEPTION_MULTICOMPETENCES.md §6).

Option OFSI_SPAWNVIEW_WAIT=k (defaut 0 = decision au tick 1, comme aujourd'hui) : laisser s'ecouler k ticks de la phase d'apparition AVANT la decision (un humain
peut attendre ; les bots apparaissent au tick 2, les nations aux ticks 3-5 sur NorthAmerica-100, mesure docs/PROGRAMME §4.1). CHANGE LA PARTIE (autre bras de protocole) :
les candidats deja occupes sont retires de la liste. Jamais active implicitement.
"""
import math, os
import numpy as np

PROFILE = os.environ.get("OFSI_SPAWNVIEW", "off")
if PROFILE not in ("off", "v5"): raise RuntimeError(f"OFSI_SPAWNVIEW={PROFILE!r} inconnu (off | v5)")
ON = PROFILE == "v5"
WAIT = int(os.environ.get("OFSI_SPAWNVIEW_WAIT", "0"))
PRIOR = os.environ.get("OFSI_SPAWNVIEW_PRIOR", "0") == "1"
if (WAIT or PRIOR) and not ON: raise RuntimeError("OFSI_SPAWNVIEW_WAIT / _PRIOR exigent OFSI_SPAWNVIEW=v5")

VERSION = "sv5.1"                                     # = adapter/spawnview.mts SV5_VERSION (verifie a chaque appel)
R_WIN = (25, 50, 100, 200, 400); G_DEPTH = (25, 50, 100, 200); COAST_MAX = 128; GEO_MAX = 400
RCH = ("onmap", "land", "shore", "highland", "mountain", "ocean", "lake", "nation", "bot", "human", "cand", "prior")
N_SPAWN, G = 64, 32
BIG = 2147483647                                       # « aucun joueur visible de ce type » (distance au carre)
NONE_TYPES = ("nation", "bot", "human")

# disposition des lignes brutes de l'adaptateur (entiers) : voir spawnview.mts spawnView()
_RS = 6 + 2 * len(R_WIN) + 4                          # statique
_RD = 3 * len(R_WIN) + 3 * len(R_WIN) + 3 + 2          # dynamique (fenetres, joueurs par fenetre, plus proche, occupe, distance terrestre)
_RB = 2 * len(G_DEPTH) + 4                             # chemins
RAW_LEN = _RS + _RD + _RB

FEATS = (["land", "plains", "highland", "mountain", "shore", "ocean_shore", "lm_share", "lm_log", "coast_d"] + [f"landfrac_r{r}" for r in R_WIN]
         + ["sea_n_lm", "sea_lm_share", "sea_water_log", "sea_ocean"]
         + [f"own_{t}_r{r}" for r in R_WIN for t in NONE_TYPES] + [f"nplay_{t}_r{r}" for r in R_WIN for t in NONE_TYPES]
         + [f"near_{t}" for t in NONE_TYPES] + [f"none_{t}" for t in NONE_TYPES] + ["occupied", "geo_d", "geo_unreach"]
         + [f"acc_g{g}" for g in G_DEPTH] + [f"unc_g{g}" for g in G_DEPTH] + ["unc_E", "unc_N", "unc_W", "unc_S"]
         + ["unk_nation", "unk_bot", "unk_human"])
FV = len(FEATS)
GLOB = ("tick", "in_spawn", "vis_nation", "vis_bot", "vis_human", "exp_nation", "exp_bot", "unk_nation", "unk_bot", "unk_human", "nothing_visible", "map_scale", "land_share", "wait")
NG = len(GLOB); NCH = len(RCH)


def _lc(n, s=9.0): return min(1.0, math.log1p(max(0.0, float(n))) / math.log1p(s))


def _diamond(g): return 2 * g * g + 2 * g + 1          # nombre de tuiles a distance de Manhattan <= g (borne de l'aire accessible par chemin 4-voisinage)


def unknown_frac(v):
    """Part des joueurs ANNONCES mais pas encore visibles, par type (nation, bot) ; humains : effectif non annonce -> 1 (inconnu). 0 = tout est visible."""
    exp, vis = v["expected"], v["visible"]
    u = [max(0, (exp[k] or 0) - vis[k]) / max(1, exp[k] or 0) if exp[k] is not None else 1.0 for k in range(2)]
    return u + [1.0]


def cand_features(row, v):
    """Ligne brute (entiers de l'adaptateur) -> vecteur normalise [FV]. Ne depend que de la ligne et des scalaires globaux de la vue (aucune autre ligne)."""
    assert len(row) == RAW_LEN, f"ligne sv5 de {len(row)} valeurs != {RAW_LEN} (adaptateur et Python desynchronises)"
    W, H, LT = v["W"], v["H"], max(1, v["landTotal"]); mx = float(max(W, H)); k = 0
    land, terr, shore, osh, lsize, coast = row[0:6]; k = 6
    f = [float(land), float(land and terr == 0), float(terr == 1), float(terr == 2), float(shore), float(osh), lsize / LT, math.log1p(lsize) / math.log1p(LT), min(1.0, coast / COAST_MAX)]
    for _ in R_WIN: f.append(row[k] / max(1, row[k + 1])); k += 2
    sn, st, sw, so = row[k:k + 4]; k += 4
    f += [_lc(sn, 64), st / LT, math.log1p(sw) / math.log1p(W * H), float(so)]
    for ri, r in enumerate(R_WIN):
        area = max(1, row[6 + 2 * ri + 1])
        for t in range(3): f.append(row[k] / area); k += 1
    for _ in R_WIN:
        for t in range(3): f.append(_lc(row[k], 64)); k += 1
    near = row[k:k + 3]; k += 3
    f += [min(1.0, math.sqrt(d) / mx) if d != BIG else 1.0 for d in near] + [float(d == BIG) for d in near]
    occ, geo = row[k:k + 2]; k += 2
    f += [float(occ), min(1.0, geo / GEO_MAX), float(geo > GEO_MAX)]
    acc = row[k:k + len(G_DEPTH)]; k += len(G_DEPTH); unc = row[k:k + len(G_DEPTH)]; k += len(G_DEPTH); quad = row[k:k + 4]; k += 4
    f += [a / _diamond(g) for a, g in zip(acc, G_DEPTH)] + [u / _diamond(g) for u, g in zip(unc, G_DEPTH)] + [q / _diamond(G_DEPTH[-1]) for q in quad]
    f += unknown_frac(v)
    assert k == RAW_LEN and len(f) == FV
    return np.asarray(f, np.float32)


def glob_features(v, wait=0):
    vis, exp = v["visible"], v["expected"]; u = unknown_frac(v)
    g = [min(1.0, v["tick"] / 300.0), float(v["spawnPhase"]), _lc(vis[0], 400), _lc(vis[1], 400), _lc(vis[2], 400), _lc(exp[0] or 0, 400), _lc(exp[1] or 0, 400)] + u
    g += [float(sum(vis) == 0), math.log1p(max(v["W"], v["H"])) / math.log1p(8192), v["landTotal"] / max(1, v["W"] * v["H"]), min(1.0, wait / 300.0)]
    return np.asarray(g, np.float32)


def map_features(v):
    r = v["raster"]; gw, gh, blk = r["gw"], r["gh"], r["blk"]
    a = np.asarray(r["data"], np.float32).reshape(gh, gw, NCH).transpose(2, 0, 1)
    out = np.zeros((NCH, G, G), np.float32); h, w = min(G, gh), min(G, gw)
    sc = a[:, :h, :w] / float(blk * blk)
    sc[RCH.index("cand")] = np.minimum(1.0, np.log1p(a[RCH.index("cand"), :h, :w]) / math.log1p(9.0))
    sc[RCH.index("prior")] = np.minimum(1.0, a[RCH.index("prior"), :h, :w])
    out[:, :h, :w] = sc
    return out


def check(v):
    assert v["version"] == VERSION, f"version sv5 adaptateur {v['version']} != Python {VERSION}"
    assert tuple(v["R_WIN"]) == R_WIN and tuple(v["G_DEPTH"]) == G_DEPTH and tuple(v["rch"]) == RCH, "contrat sv5 adaptateur/Python desynchronise"


def build(v, n_cands, keep=None, wait=0):
    """Vue brute (reponse `spawn_view` pour les n_cands premieres tuiles candidates, dans l'ordre) -> cles d'observation sv5. keep = masque optionnel (candidats retenus)."""
    check(v)
    cand = np.zeros((N_SPAWN, FV), np.float32); cm = np.zeros(N_SPAWN, bool)
    for i, row in enumerate(v["rows"][:min(n_cands, N_SPAWN)]):
        cand[i] = cand_features(row, v); cm[i] = True if keep is None else bool(keep[i])
    return {"sv5_cand": cand, "sv5_cmask": cm, "sv5_map": map_features(v), "sv5_glob": glob_features(v, wait)}


def fetch(e, tiles, **kw):
    """Requete moteur (lecture seule)."""
    return e.call("spawn_view", tiles=[int(t) for t in tiles], prior=PRIOR, **kw)["v"]


def occupied(v):
    """Candidats deja occupes par un territoire visible (colonne `occupied`)."""
    k = _RS + 3 * len(R_WIN) * 2 + 3
    return [bool(r[k]) for r in v["rows"]]
