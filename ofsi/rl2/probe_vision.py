"""Sondage LECTURE SEULE de ce que le reseau PolicyV2 voit/utilise de la grille geographique.
Usage : OFSI_OBS=v3 OFSI_FRACS=fine nice -n 19 .venv/bin/python ofsi/rl2/probe_vision.py <repo_root> <ckpt> <shard_glob> <meta_json> <out_json> [max_states]"""
import sys, os, glob, json, time, hashlib
os.environ.setdefault("OFSI_OBS", "v3"); os.environ.setdefault("OFSI_FRACS", "fine")
root, ckpt, pattern, meta_path, out_path = sys.argv[1:6]; MAXN = int(sys.argv[6]) if len(sys.argv) > 6 else 1500
sys.path.insert(0, root)
import numpy as np, torch
torch.set_num_threads(1); torch.manual_seed(0)
from ofsi.rl2 import space as S
from ofsi.rl2.ckpt import build_model
from ofsi.rl2.model import PolicyV2

class ndimage:
    @staticmethod
    def binary_dilation(b, W=None):
        o = b.copy(); o[1:] |= b[:-1]; o[:-1] |= b[1:]; o[:, 1:] |= b[:, :-1]; o[:, :-1] |= b[:, 1:]; return o
    @staticmethod
    def label(b, W=None):
        lab = np.zeros(b.shape, np.int32); n = 0; H, Wd = b.shape
        for y0 in range(H):
            for x0 in range(Wd):
                if not b[y0, x0] or lab[y0, x0]: continue
                n += 1; st = [(y0, x0)]; lab[y0, x0] = n
                while st:
                    y, x = st.pop()
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        yy, xx = y + dy, x + dx
                        if 0 <= yy < H and 0 <= xx < Wd and b[yy, xx] and not lab[yy, xx]: lab[yy, xx] = n; st.append((yy, xx))
        return lab, n
    @staticmethod
    def sum(v, lab, idx): return np.array([float(np.asarray(v, np.float64)[lab == i].sum()) for i in idx])

t0 = time.time()
meta = json.load(open(meta_path)); ep_map = {e["ep"]: e["map"] for e in meta["episodes"]}
D = {}
for f in sorted(glob.glob(pattern)):
    z = np.load(f)
    for k in ("self", "players", "units", "atts", "bank", "grid", "pmask", "umask", "amask", "bmask", "type_mask", "ptr_mask", "ep", "step"):
        D.setdefault(k, []).append(z[k])
D = {k: np.concatenate(v) for k, v in D.items()}
N0 = len(D["ep"])
tm_all = np.unpackbits(D["type_mask"], axis=1)[:, :S.NT].astype(bool)
keep = np.flatnonzero(~tm_all[:, S.T["SPAWN"]])
rng = np.random.default_rng(0)
sel = np.sort(rng.choice(keep, size=min(MAXN, len(keep)), replace=False))
print(f"etats totaux {N0}, hors spawn {len(keep)}, echantillon {len(sel)}", flush=True)


def batch(idx, grid_override=None, perm=None):
    o = {}
    for k in ("self", "players", "units", "atts", "bank", "grid"): o[k] = torch.from_numpy(D[k][idx].astype(np.float32))
    for k, n in (("pmask", S.N_PLAYERS), ("umask", S.N_UNITS), ("amask", S.N_ATT), ("bmask", S.NB), ("type_mask", S.NT)):
        o[k] = torch.from_numpy(np.unpackbits(D[k][idx], axis=1)[:, :n].astype(bool))
    o["ptr_mask"] = torch.from_numpy(np.unpackbits(D["ptr_mask"][idx], axis=1)[:, :S.NT * S.NB].reshape(len(idx), S.NT, S.NB).astype(bool))
    if grid_override is not None: o["grid"] = grid_override
    return o


def forward(m, o):
    with torch.no_grad():
        ctx, bank, h = m.encode(o)
        q = m.q_in(ctx); tl = m.type_head(q).float()
        m0 = o["type_mask"].clone(); tl = tl.masked_fill(~m0, -1e9); lp_t = torch.log_softmax(tl, -1)
        bank_k = m.ptr_k(bank); ptr = {}
        for name in ("BOAT", "ATTACK_PLAYER", "BUILD_Port", "BUILD_Warship", "MOVE_WARSHIPS", "BUILD_City", "BUILD_Defense Post"):
            t = S.T[name]; temb = m.type_emb.weight[t]
            sc = ((m.ptr_q(q + temb).unsqueeze(1)) * bank_k).sum(-1).float() / (m.d ** 0.5)
            pm = o["ptr_mask"][:, t]; sc = sc.masked_fill(~pm, -1e9)
            ptr[name] = (torch.log_softmax(sc, -1), pm.any(-1))
        g = h[:, -64:].mean(1)
    return ctx, g, lp_t, ptr


m = build_model(torch.load(ckpt, map_location="cpu", weights_only=False)).eval()
mr = PolicyV2(d=128, layers=4, heads=4, ff=512).eval()          # reseau ALEATOIRE de meme architecture (reference « latent sans apprentissage »)
BS = 250
chunks = [sel[i:i + BS] for i in range(0, len(sel), BS)]


def kl(lp_a, lp_b, valid=None):
    p = lp_a.exp(); k = (p * (lp_a - lp_b)).masked_fill(p == 0, 0).sum(-1)
    return k if valid is None else k[valid]


abl_names = ["grid_zero", "grid_perm", "grid_perm_land", "grid_perm_mine", "grid_perm_ally", "grid_perm_foe", "players_perm", "self_perm"]
acc = {a: {"kl_type": [], "flip_type": [], **{f"kl_ptr_{n}": [] for n in ("BOAT", "ATTACK_PLAYER", "BUILD_Port", "BUILD_Warship", "MOVE_WARSHIPS", "BUILD_City", "BUILD_Defense Post")}} for a in abl_names}
CTX, GT, CTXR, GTR = [], [], [], []
for ch in chunks:
    o = batch(ch); ctx, g, lp, ptr = forward(m, o); CTX.append(ctx.numpy()); GT.append(g.numpy())
    ctxr, gr, _, _ = forward(mr, o); CTXR.append(ctxr.numpy()); GTR.append(gr.numpy())
    P = torch.from_numpy(rng.permutation(len(ch)))
    for a in abl_names:
        oa = batch(ch)
        if a == "grid_zero": oa["grid"] = torch.zeros_like(oa["grid"])
        elif a == "grid_perm": oa["grid"] = oa["grid"][P]
        elif a.startswith("grid_perm_"):
            c = {"land": 0, "mine": 1, "ally": 2, "foe": 3}[a.split("_")[-1]]; gg = oa["grid"].clone(); gg[:, c] = oa["grid"][P, c]; oa["grid"] = gg
        elif a == "players_perm":
            for k in ("players", "pmask"): oa[k] = oa[k][P]
        elif a == "self_perm": oa["self"] = oa["self"][P]
        _, _, lpa, ptra = forward(m, oa)
        acc[a]["kl_type"].append(kl(lp, lpa).numpy()); acc[a]["flip_type"].append((lp.argmax(-1) != lpa.argmax(-1)).numpy().astype(float))
        for n in ptr:
            v = ptr[n][1] & ptra[n][1]
            if a in ("players_perm",): v = v & False       # les candidats changent de sens : non interpretable
            acc[a][f"kl_ptr_{n}"].append(kl(ptr[n][0], ptra[n][0], v).numpy())
CTX, GT, CTXR, GTR = map(np.concatenate, (CTX, GT, CTXR, GTR)); np.savez(out_path + '.latents.npz', CTX=CTX, GT=GT, CTXR=CTXR, GTR=GTR, sel=sel)
abl = {}
for a in abl_names:
    abl[a] = {}
    for k, v in acc[a].items():
        x = np.concatenate(v); abl[a][k] = {"n": int(len(x)), "moy": float(x.mean()) if len(x) else None, "med": float(np.median(x)) if len(x) else None}
print("ablations ok", round(time.time() - t0, 1), "s", flush=True)

# ---------- cibles derivees de la grille (fonction de l'ENTREE : on teste si le latent les conserve) ----------
G = D["grid"][sel].astype(np.float32)
W4 = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)


def targets(g):
    land, mine, ally, foe = g
    valid = land.sum() > 0
    mineb, foeb, landb = mine > 0.15, foe > 0.15, land > 0.3
    water = (land < 0.5) & (np.arange(32)[:, None] < 32)
    used = np.zeros_like(landb); rows = np.flatnonzero(g.sum((0, 2)) > 0); cols = np.flatnonzero(g.sum((0, 1)) > 0)
    front = (mineb & ndimage.binary_dilation(foeb, W4)).sum()
    coast = (mineb & ndimage.binary_dilation((land < 0.5), W4)).sum()
    ncomp = ndimage.label(mineb, W4)[1]
    lab, nl = ndimage.label(landb, W4)
    if mineb.any() and nl:
        mass = ndimage.sum(mine, lab, range(1, nl + 1)); home = int(np.argmax(mass)) + 1
        foe_home = float((foe * (lab == home)).sum()); foe_all = float(foe.sum()); foe_share_home = foe_home / foe_all if foe_all > 0 else 1.0
        n_land_comp_mine = int((ndimage.sum(mineb, lab, range(1, nl + 1)) > 0).sum())
    else: foe_share_home, n_land_comp_mine = np.nan, np.nan
    yy, xx = np.nonzero(mineb)
    if len(yy) and foeb.any():
        fy, fx = np.nonzero(foeb); cy, cx = yy.mean(), xx.mean(); dist = float(np.sqrt(((fy - cy) ** 2 + (fx - cx) ** 2).min()))
    else: dist = np.nan
    cxn = xx.mean() / 32 if len(xx) else np.nan; cyn = yy.mean() / 32 if len(yy) else np.nan
    return [front, coast, ncomp, foe_share_home, n_land_comp_mine, dist, cxn, cyn, float(foe.sum()), float(mine.sum())]


TN = ["front_cellules", "cote_cellules", "n_composantes_miennes", "part_ennemi_sur_mon_continent", "n_continents_occupes", "dist_centroide_ennemi_proche", "centroide_x", "centroide_y", "masse_ennemie", "masse_mienne"]
Y = np.array([targets(g) for g in G], np.float64)
for j in (0, 1, 2, 8, 9): Y[:, j] = np.log1p(Y[:, j])          # cibles a queue lourde : log1p
eps = D["ep"][sel]; ueps = np.unique(eps); rng2 = np.random.default_rng(1); test_eps = set(rng2.choice(ueps, size=max(1, len(ueps) // 4), replace=False).tolist())
te = np.array([e in test_eps for e in eps]); tr = ~te


def _fit(Xtr, ytr, Xte, lam):
    mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-6; A_ = (Xtr - mu) / sd; B_ = (Xte - mu) / sd; ym = ytr.mean()
    w = np.linalg.solve(A_.T @ A_ + lam * np.eye(Xtr.shape[1]), A_.T @ (ytr - ym)); return B_ @ w + ym


def _r2(y, p): return float(1 - ((y - p) ** 2).sum() / max(1e-12, ((y - y.mean()) ** 2).sum()))


def ridge_r2(X, y):
    """Ridge, lambda choisi par validation INTERNE (split par episode dans l'entrainement), score R2 sur episodes de test jamais vus."""
    ok = np.isfinite(y); trm, tem = tr & ok, te & ok
    if tem.sum() < 20 or y[trm].std() == 0: return None
    tr_eps = np.unique(eps[trm]); r = np.random.default_rng(2); inner = set(r.choice(tr_eps, size=max(1, len(tr_eps) // 4), replace=False).tolist())
    iv = np.array([e in inner for e in eps]) & trm; it = trm & ~iv
    best = max([1e-1, 1, 10, 100, 1000, 10000], key=lambda l: _r2(y[iv], _fit(X[it], y[it], X[iv], l)))
    return round(_r2(y[tem], _fit(X[trm], y[trm], X[tem], best)), 3)


Xself = D["self"][sel].astype(np.float32)
Xpl = np.concatenate([D["players"][sel].astype(np.float32).mean(1), D["players"][sel].astype(np.float32).max(1)], 1)
Xnogrid = np.concatenate([Xself, Xpl], 1)
Xgridpool = np.concatenate([G.reshape(len(G), 4, 8, 4, 8, 4).mean((3, 5)).reshape(len(G), -1)], 1)     # grille brute moyennee 8x8x4 = 256 (borne « information presente a l'entree »)
probes = {}
for j, n in enumerate(TN):
    y = Y[:, j]
    probes[n] = {"n_valides": int(np.isfinite(y).sum()), "moy": float(np.nanmean(y)), "et": float(np.nanstd(y)),
                 "R2_ctx_entraine": ridge_r2(CTX, y), "R2_jetons_grille_entraine": ridge_r2(GT, y), "R2_ctx+grille_entraine": ridge_r2(np.concatenate([CTX, GT], 1), y),
                 "R2_ctx_aleatoire": ridge_r2(CTXR, y), "R2_jetons_grille_aleatoire": ridge_r2(GTR, y),
                 "R2_entree_sans_grille(self+joueurs)": ridge_r2(Xnogrid, y), "R2_grille_brute_8x8": ridge_r2(Xgridpool, y)}

# ---------- faits sur la grille elle-meme ----------
rows_used = (G.sum((1, 3)) > 0).sum(1); cols_used = (G.sum((1, 2)) > 0).sum(1)
maps = [ep_map.get(int(e), "?") for e in eps]
per_map = {}
for mp in sorted(set(maps)):
    ix = np.array([x == mp for x in maps])
    per_map[mp] = {"n": int(ix.sum()), "lignes_utilisees_med": float(np.median(rows_used[ix])), "colonnes_utilisees_med": float(np.median(cols_used[ix])),
                   "cellules_mienne>0_med": float(np.median((G[ix, 1] > 0).sum((1, 2)))), "masse_mienne_med_cellules": float(np.median(G[ix, 1].sum((1, 2))))}
out = {"ckpt": ckpt, "ckpt_sha256": hashlib.sha256(open(ckpt, "rb").read()).hexdigest(), "donnees": pattern, "etats_totaux": int(N0), "echantillon": int(len(sel)),
       "episodes": int(len(ueps)), "episodes_test_sonde": len(test_eps), "obs": S.OBS_PROFILE, "fracs": S.FRAC_PROFILE,
       "ablations_entree": abl, "sondes_lineaires": probes, "grille_par_carte": per_map, "duree_s": round(time.time() - t0, 1)}
json.dump(out, open(out_path, "w"), indent=1, ensure_ascii=False)
print(json.dumps(out, ensure_ascii=False)[:200]); print("duree", out["duree_s"])
