"""Decodage de l'APPARITION (STR-088 §A, experiences E1/E3) — module NOUVEAU, OPT-IN ; le decodage legacy (league.NeuralAgent `spawngreedy:`) n'est PAS modifie.

Rappel du mecanisme (lu dans le code, verifie par ofsi/rl2/e1_spawn_offline.py et test_spawn_decode.py) :
  - candidats : env2.Session.start tire 64 tuiles parmi `spawn_candidates(stride=10, min_tiles=40)` avec random.Random(graine moteur), puis les TRIE par
    indice d'origine (ordre de balayage y puis x) ; caracteristiques par candidat = (x/W, y/H, part de la terre de sa masse continentale) ; memes candidats
    pour tous les agents d'une meme graine ;
  - v5 (TeacherV2.act) : max sur les candidats valides de la cle (masse, rng.random()) -> uniforme parmi les ex aequo de masse maximale, rng = Random(_id) ;
  - eleve `spawngreedy:` : pointeur ECHANTILLONNE par le reseau (flux torch), puis remplace APRES COUP par l'argmax des scores du pointeur (league.NeuralAgent).

Modes (choisis par une specification d'agent, jamais par une variable d'environnement : le mode fait partie de l'identite de l'agent, du manifeste de reprise et du
bloc `integrite` de chaque partie) :
  native       : AUCUN remplacement (pointeur de l'agent de base ; journal seulement : v5 natif, controle de transparence de l'enveloppe) ;
  argmax       : argmax des scores du pointeur (= legacy `spawngreedy`, bit a bit) ;
  tie_uniform  : uniforme parmi les candidats valides de masse MAXIMALE (regle de v5) = « position commune » P_c d'E3 ;
  sample       : echantillonnage du pointeur selon les probabilites MASQUEES du reseau (softmax des scores sur les candidats valides) ;
  geo_generic  : parmi les candidats de masse maximale, maximise `vor_terre` (part de la terre atteinte avant toute nation par voie terrestre ; terrain
                 + coordonnees publiques des nations du manifeste ; aucune branche sur le nom de carte, aucune information future) ; ex aequo departages par u ;
  forced       : tuile imposee lue dans un fichier JSON {graine moteur -> tuile} (echange symetrique d'E3) ; tuile absente des candidats = ERREUR (jamais silencieux).

Separation des generateurs : le tirage de l'apparition utilise UN uniforme u par graine moteur, u = SHA-256(sel | graine) (aucun etat global : ni torch, ni
random, ni numpy) ; l'agent de base est TOUJOURS appele normalement (meme consommation de son flux), seul le pointeur SPAWN est remplace : le flux des decisions
apres l'apparition est donc identique d'un mode a l'autre (teste). Sel SALT commun a tie_uniform / geo_generic pour TOUS les agents d'une graine (position
commune P_c d'E3 = meme tuile pour v5 et l'eleve) ; sel SALT_SAMPLE distinct pour sample (tirage independant de P_c, voir SALT_SAMPLE).
Les scores sont recalcules par une passe gloutonne (greedy=True : aucun tirage) ; l'etat RNG torch est verifie inchange."""
import hashlib, json, math, os, pathlib
import numpy as np

SALT = "ofsi-spawn-v1"
SALT_SAMPLE = "ofsi-spawn-sample-v1"      # flux PROPRE au mode sample : avec l'uniforme commun et une distribution apprise ~uniforme sur les ex aequo, sample choisirait presque
                                          # toujours la MEME tuile que tie_uniform (inversion de la repartition dans le meme ordre) et dupliquerait ce bras (constate hors ligne)
MODES = ("native", "argmax", "tie_uniform", "sample", "geo_generic", "forced")
NEURAL_ONLY = ("argmax", "sample")          # modes qui exigent les scores d'un reseau
PREFIX = "spawndec:"


def spawn_u(engine_seed, salt=SALT):
    """Uniforme [0, 1) deterministe, propre a la graine moteur, independant de tout generateur global (53 bits de SHA-256)."""
    h = hashlib.sha256((salt + "|" + str(engine_seed)).encode()).hexdigest()
    return int(h[:14], 16) / float(16 ** 14)


def parse_spec(spec):
    """'spawndec:<mode>:<base>' ou 'spawndec:forced:<fichier.json>:<base>' -> (mode, fichier|None, base). Toute autre forme -> ValueError."""
    if not spec.startswith(PREFIX): raise ValueError(f"specification sans prefixe {PREFIX!r} : {spec!r}")
    rest = spec[len(PREFIX):]; mode, _, tail = rest.partition(":")
    if mode not in MODES: raise ValueError(f"mode d'apparition inconnu {mode!r} (attendus {MODES})")
    f = None
    if mode == "forced":
        f, _, tail = tail.partition(":")
        if not f.endswith(".json"): raise ValueError("forced : fichier JSON {graine: tuile} attendu avant l'agent de base")
    if not tail: raise ValueError("agent de base manquant")
    if tail.startswith(PREFIX): raise ValueError("emboitement de spawndec interdit")
    if mode in NEURAL_ONLY and not tail.startswith("spawngreedy:"): raise ValueError(f"le mode {mode} exige une base neuronale 'spawngreedy:<ckpt>' (scores du pointeur)")
    return mode, f, tail


def load_forced(path):
    d = json.loads(pathlib.Path(path).read_text())
    if d.get("schema") != "ofsi-forced-spawn-1": raise ValueError(f"{path} : schema inattendu {d.get('schema')!r}")
    return {str(k): int(v) for k, v in d["tiles"].items()}


def softmax_valid(scores, valid):
    """Probabilites MASQUEES (float64) : softmax des scores sur les candidats valides, 0 ailleurs (identique a Categorical(logits) avec masque -1e9)."""
    s = np.asarray(scores, np.float64); v = np.asarray(valid, bool); p = np.zeros_like(s)
    if not v.any(): return p
    z = s[v] - s[v].max(); e = np.exp(z); p[v] = e / e.sum(); return p


def pick_cdf(p, u):
    """Indice tire par inversion de la fonction de repartition (ordre des candidats) avec l'uniforme u."""
    c = np.cumsum(p); tot = c[-1] if len(c) else 0.0
    if tot <= 0: raise ValueError("distribution vide")
    i = int(np.searchsorted(c, u * tot, side="right")); i = min(i, len(p) - 1)
    while p[i] <= 0: i -= 1          # garde numerique (jamais un candidat de probabilite nulle)
    return i


def tie_set(cands, valid):
    """Indices des candidats valides de masse (part de terre) MAXIMALE (egalite exacte des flottants : meme masse continentale = meme valeur)."""
    idx = [i for i in range(len(cands)) if valid[i]]
    if not idx: return []
    m = max(cands[i][2] for i in idx); return [i for i in idx if cands[i][2] == m]


def choose(mode, cands, valid, u, scores=None, geo=None, forced_tile=None):
    """Choix d'un candidat (indice dans cands). scores : float32 [>= len(cands)] (scores masques du pointeur) ; geo : {indice: score geographique}.
    Retourne (indice, info)."""
    n = len(cands); valid = np.asarray(valid[:n], bool)
    if mode == "native": raise ValueError("native : pas de choix (pointeur de la base conserve)")
    if mode == "argmax":
        if scores is None: raise ValueError("argmax : scores requis")
        i = int(np.argmax(np.asarray(scores)[:n] if len(scores) >= n else scores))       # meme operation que league.NeuralAgent (argmax float32 ; masques a -1e9)
        return i, {}
    if mode == "tie_uniform":
        T = tie_set(cands, valid); i = T[min(int(u * len(T)), len(T) - 1)]; return i, {"n_tie": len(T)}
    if mode == "sample":
        if scores is None: raise ValueError("sample : scores requis")
        p = softmax_valid(np.asarray(scores)[:n], valid); i = pick_cdf(p, u); return i, {"p_choisi": float(p[i])}
    if mode == "geo_generic":
        T = tie_set(cands, valid)
        if geo is None: raise ValueError("geo_generic : scores geographiques requis")
        g = [geo[i] for i in T]; gm = max(g); best = [i for i, x in zip(T, g) if x == gm]
        i = best[min(int(u * len(best)), len(best) - 1)]; return i, {"n_tie": len(T), "n_best_geo": len(best), "geo_max": gm}
    if mode == "forced":
        hit = [i for i in range(n) if len(cands[i]) > 3 and int(cands[i][3]) == int(forced_tile)]
        if not hit or not valid[hit[0]]: raise RuntimeError(f"tuile imposee {forced_tile} absente des candidats valides (aucun repli silencieux)")
        return hit[0], {}
    raise ValueError(mode)


def neural_spawn_scores(base, obs):
    """Scores masques du pointeur SPAWN (float32 numpy [64]) d'un league.NeuralAgent, par une passe GLOUTONNE (aucun tirage) ; verifie que l'etat RNG torch est inchange."""
    import torch
    from ofsi.rl2 import space as S
    st0 = torch.get_rng_state()
    with base.infer_ctx(): out = base.m.act(base.collate([obs], base.dev), greedy=True)
    if not torch.equal(st0, torch.get_rng_state()): raise RuntimeError("la passe de scores a consomme le RNG torch (interdit)")
    if int(out["types"][0, 0]) != S.T["SPAWN"]: raise RuntimeError("premier type != SPAWN en phase d'apparition")
    o0, sz = S.OFF["spawn"]; return out["ptr_scores"][0, 0, o0:o0 + sz].float().cpu().numpy()


_GEO = {}


def fast_geo(map_name):
    """diag_na_geo.Geo avec un cache par COMPOSANTE pour les tuiles sans nation accessible par voie terrestre (iles) : la cellule geodesique y est la composante
    entiere (voronoi_cell n'y elague jamais), on la calcule donc une seule fois. Resultats IDENTIQUES a Geo.features (teste)."""
    from ofsi.rl2 import diag_na_geo as G
    class FastGeo(G.Geo):
        def __init__(self, name):
            super().__init__(name); self._comp = {}
        def features(self, x, y):
            key = (int(x), int(y))
            if key in self._c: return self._c[key]
            m = self.m; s = G._snap(m["land"], int(x) // G.SCALE, int(y) // G.SCALE)
            if s is None or self.dnat[s[1], s[0]] >= 0: return super().features(x, y)
            lab = self._label(s)
            if lab not in self._comp:
                cell = self._lab == lab; n = int(cell.sum())
                self._comp[lab] = (n, float(self.cost[cell].mean()) if n else None, float(m["shore"][cell].mean()) if n else None)
            n, cm, rv = self._comp[lab]
            nat = np.array(m["nations"], float).reshape(-1, 2); de = np.hypot(nat[:, 0] - x, nat[:, 1] - y) if len(nat) else np.array([])
            out = {"vor_terre": n / max(1, self.land_n), "d_nation": None, "nat_r200": int((de < 200).sum()), "nat_r400": int((de < 400).sum()), "cout_moy": cm, "rivage": rv}
            self._c[key] = out; return out
        def _label(self, s):
            if not hasattr(self, "_lab"):
                import collections
                land = self.m["land"]; H, W = land.shape; lab = np.full((H, W), -1, np.int32); k = 0
                for y0, x0 in zip(*np.nonzero(land & (self.dnat < 0))):
                    if lab[y0, x0] >= 0: continue
                    q = collections.deque([(x0, y0)]); lab[y0, x0] = k
                    while q:
                        xx, yy = q.popleft()
                        for nx, ny in ((xx + 1, yy), (xx - 1, yy), (xx, yy + 1), (xx, yy - 1)):
                            if 0 <= nx < W and 0 <= ny < H and land[ny, nx] and lab[ny, nx] < 0: lab[ny, nx] = k; q.append((nx, ny))
                    k += 1
                self._lab = lab
            return int(self._lab[s[1], s[0]])
    if map_name not in _GEO: _GEO[map_name] = FastGeo(map_name)
    return _GEO[map_name]


def geo_scores(map_name, cands, idx):
    """Score geographique GENERIQUE (vor_terre) des candidats `idx` ; diag_na_geo lit le terrain et les nations du manifeste (fichiers de carte publics).
    Le nom de carte ne sert qu'a ouvrir ces fichiers : la fonction de score est la meme pour toutes les cartes."""
    g = fast_geo(map_name); return {i: float(g.features(cands[i][0], cands[i][1])["vor_terre"]) for i in idx}


class SpawnDecodeAgent:
    """Enveloppe : appelle TOUJOURS l'agent de base (meme consommation de ses generateurs), puis remplace le pointeur du premier ordre SPAWN selon `mode`.
    Journal `self.log` (additif, ecrit dans le resultat de la partie par eval_e1e3)."""
    def __init__(self, base, mode, engine_seed, map_name=None, forced=None, salt=None):
        if mode not in MODES: raise ValueError(mode)
        salt = salt or (SALT_SAMPLE if mode == "sample" else SALT)
        self.b, self.mode, self.seed, self.map, self.salt = base, mode, str(engine_seed), map_name, salt
        self.u = spawn_u(self.seed, salt); self.forced_tile = None
        if mode == "forced":
            if forced is None or self.seed not in forced: raise RuntimeError(f"forced : aucune tuile pour la graine {self.seed}")
            self.forced_tile = int(forced[self.seed])
        self.neural = hasattr(base, "m") and hasattr(base, "collate")
        if mode in NEURAL_ONLY and not self.neural: raise ValueError(f"mode {mode} : base non neuronale")
        self.log = None

    def act(self, obs, st, costs, cands):
        acts = self.b.act(obs, st, costs, cands)
        if self.log is not None or not st.get("spawnPhase"): return acts
        from ofsi.rl2 import space as S
        o0 = S.OFF["spawn"][0]; sp = cands.get("spawn") or []; k = next((j for j, a in enumerate(acts) if a[0] == S.T["SPAWN"]), None)
        if k is None: self.log = {"mode": self.mode, "statut": "aucun_ordre_spawn"}; return acts
        valid = np.asarray(obs["ptr_mask"][S.T["SPAWN"], o0:o0 + len(sp)], bool)
        sc = neural_spawn_scores(self.b, obs) if self.neural else None
        geo = geo_scores(self.map, sp, tie_set(sp, valid)) if self.mode == "geo_generic" else None
        native = int(acts[k][1]) - o0
        i, info = (native, {}) if self.mode == "native" else choose(self.mode, sp, valid, self.u, scores=sc, geo=geo, forced_tile=self.forced_tile)
        acts = list(acts); acts[k] = (acts[k][0], o0 + i, acts[k][2])
        log = {"schema": "ofsi-spawndec-1", "mode": self.mode, "salt": self.salt, "u": self.u, "indice_choisi": i, "tuile_choisie": int(sp[i][3]), "indice_natif_base": native,
               "tuile_native_base": int(sp[native][3]) if 0 <= native < len(sp) else None, "n_cand": len(sp), "n_valides": int(valid.sum()), "masse_choisie": sp[i][2],
               "masse_max": max(sp[j][2] for j in range(len(sp)) if valid[j]), **info}
        if self.forced_tile is not None: log["tuile_imposee"] = self.forced_tile
        if sc is not None:
            p = softmax_valid(sc[:len(sp)], valid); am = int(np.argmax(sc[:len(sp)])); T = tie_set(sp, valid)
            H = float(-(p[p > 0] * np.log(p[p > 0])).sum())
            log.update({"indice_argmax": am, "p_choisi": float(p[i]), "p_argmax": float(p[am]), "entropie_nats": H, "n_effectif": math.exp(H), "masse_proba_ex_aequo": float(p[T].sum())})
            if self.mode == "argmax": log["argmax_coherent_base"] = (am == native)      # base spawngreedy : doit valoir True
        self.log = log; return acts

    def __getattr__(self, k):
        if k == "b": raise AttributeError(k)                 # evite une recursion infinie avant __init__ (copie, pickle)
        return getattr(self.b, k)
