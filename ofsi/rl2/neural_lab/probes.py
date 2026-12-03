"""Sondes lineaires (numpy seul) avec separation par GROUPES (episodes ou instances : jamais le meme episode en train et en test), regularisation choisie
par validation interne sur les groupes d'entrainement, IC bootstrap par groupes de test. Une representation decodable n'est PAS une preuve d'usage par la politique."""
import numpy as np

LAMS = (1e-2, 1e-1, 1.0, 10.0, 100.0)


def auc(y, s):
    """AUC (Mann-Whitney, rangs moyens en cas d'egalite)."""
    y = np.asarray(y).astype(bool); s = np.asarray(s, np.float64); n1 = int(y.sum()); n0 = len(y) - n1
    if n1 == 0 or n0 == 0: return float("nan")
    order = np.argsort(s, kind="mergesort"); r = np.empty(len(s)); ss = s[order]; i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and ss[j + 1] == ss[i]: j += 1
        r[order[i:j + 1]] = (i + j) / 2 + 1; i = j + 1
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _std(Xtr, Xte):
    mu = Xtr.mean(0); sd = Xtr.std(0) + 1e-6; return (Xtr - mu) / sd, (Xte - mu) / sd


def logreg(X, y, lam, iters=30):
    """Regression logistique L2 (Newton). X standardise ; biais non penalise."""
    X1 = np.concatenate([X, np.ones((len(X), 1))], 1); w = np.zeros(X1.shape[1]); R = lam * np.eye(X1.shape[1]); R[-1, -1] = 0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(X1 @ w, -30, 30))); g = X1.T @ (p - y) + R @ w; Hm = (X1 * (p * (1 - p))[:, None]).T @ X1 + R + 1e-8 * np.eye(len(w))
        step = np.linalg.solve(Hm, g); w -= step
        if np.abs(step).max() < 1e-7: break
    return w


def _pred_log(w, X): return np.concatenate([X, np.ones((len(X), 1))], 1) @ w


def ridge(X, y, lam):
    X1 = np.concatenate([X, np.ones((len(X), 1))], 1); R = lam * np.eye(X1.shape[1]); R[-1, -1] = 0
    return np.linalg.solve(X1.T @ X1 + R, X1.T @ y)


def r2(y, p): return float(1 - ((y - p) ** 2).sum() / max(1e-12, ((y - y.mean()) ** 2).sum()))


def group_split(groups, frac_test=0.3, seed=0):
    ug = np.unique(groups); rng = np.random.default_rng(seed); te = set(rng.choice(ug, max(1, int(round(len(ug) * frac_test))), replace=False).tolist())
    m = np.array([g in te for g in groups]); return np.flatnonzero(~m), np.flatnonzero(m)


def _inner_lam(X, y, groups, kind):
    best, bl = -np.inf, LAMS[0]
    tr, va = group_split(groups, 0.3, seed=123)
    if len(np.unique(y[va])) < 2 and kind == "bin": return 1.0
    A, Bv = _std(X[tr], X[va])
    for lam in LAMS:
        if kind == "bin": sc = auc(y[va], _pred_log(logreg(A, y[tr], lam), Bv))
        else: sc = r2(y[va], _pred_log(ridge(A, y[tr], lam), Bv))
        if np.isfinite(sc) and sc > best: best, bl = sc, lam
    return bl


def _boot(y, s, groups, metric, B=500, seed=0):
    rng = np.random.default_rng(seed); ug = np.unique(groups); by = {g: np.flatnonzero(groups == g) for g in ug}; vals = []
    for _ in range(B):
        idx = np.concatenate([by[g] for g in rng.choice(ug, len(ug), replace=True)]); v = metric(y[idx], s[idx])
        if np.isfinite(v): vals.append(v)
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))] if len(vals) > 50 else [None, None]


def probe_binary(X, y, groups, seed=0, test_idx=None):
    """Sonde logistique ; test_idx impose le jeu de test (ex. carte tenue a l'ecart), sinon split par groupes."""
    y = np.asarray(y).astype(np.float64); groups = np.asarray(groups)
    if test_idx is None: tr, te = group_split(groups, 0.3, seed)
    else: te = np.asarray(test_idx); tr = np.setdiff1d(np.arange(len(y)), te)
    if len(np.unique(y[tr])) < 2 or len(np.unique(y[te])) < 2: return {"auc": float("nan"), "ci95": [None, None], "n_train": int(len(tr)), "n_test": int(len(te)), "pos_test": int(y[te].sum()), "note": "classe absente"}
    lam = _inner_lam(X[tr], y[tr], groups[tr], "bin"); A, Bt = _std(X[tr], X[te]); s = _pred_log(logreg(A, y[tr], lam), Bt)
    return {"auc": auc(y[te], s), "ci95": _boot(y[te], s, groups[te], auc, seed=seed), "lam": lam, "n_train": int(len(tr)), "n_test": int(len(te)), "pos_test": int(y[te].sum()), "groups_test": int(len(np.unique(groups[te])))}


def probe_reg(X, y, groups, seed=0, test_idx=None):
    y = np.asarray(y, np.float64); groups = np.asarray(groups)
    if test_idx is None: tr, te = group_split(groups, 0.3, seed)
    else: te = np.asarray(test_idx); tr = np.setdiff1d(np.arange(len(y)), te)
    lam = _inner_lam(X[tr], y[tr], groups[tr], "reg"); A, Bt = _std(X[tr], X[te]); p = _pred_log(ridge(A, y[tr], lam), Bt)
    return {"r2": r2(y[te], p), "ci95": _boot(y[te], p, groups[te], r2, seed=seed), "lam": lam, "n_train": int(len(tr)), "n_test": int(len(te)), "groups_test": int(len(np.unique(groups[te])))}


def probe_scores(X, y, groups, kind="bin", seed=0, test_idx=None, X_test=None, y_test=None):
    """Scores de test d'une sonde (meme procedure que probe_binary / probe_reg). Si X_test est donne : entrainement sur TOUT (X, y) et test sur (X_test, y_test)
    (cas HORS DISTRIBUTION : jeu de test d'une autre source). Retourne (indices de test ou None, scores)."""
    y = np.asarray(y, np.float64); groups = np.asarray(groups)
    if X_test is not None: tr = np.arange(len(y)); te = None
    elif test_idx is None: tr, te = group_split(groups, 0.3, seed)
    else: te = np.asarray(test_idx); tr = np.setdiff1d(np.arange(len(y)), te)
    lam = _inner_lam(X[tr], y[tr], groups[tr], kind); A, Bt = _std(X[tr], X[te] if X_test is None else X_test)
    w = logreg(A, y[tr], lam) if kind == "bin" else ridge(A, y[tr], lam)
    return te, _pred_log(w, Bt)


def compare_probes(feats, y, groups, kind="bin", seed=0, test_idx=None, ref="brut_entrees", B=1000, feats_test=None, y_test=None, groups_test=None):
    """Compare des sondes sur le MEME jeu de test : metrique (AUC ou R2) de chaque jeu de caracteristiques et DIFFERENCE avec la reference `ref`,
    IC bootstrap APPARIE par groupes de test (memes tirages pour les deux sondes). feats_test / y_test / groups_test : test hors distribution
    (entrainement sur tout feats/y). Sert au critere « au-dela des entrees » (rerun.PREREG_RERUN)."""
    metric = auc if kind == "bin" else r2; sc = {}; te = None
    for name, X in feats.items():
        te, s = probe_scores(X, y, groups, kind, seed, test_idx, None if feats_test is None else feats_test[name], y_test); sc[name] = s
    yt = np.asarray(y_test if feats_test is not None else np.asarray(y)[te], np.float64); gt = np.asarray(groups_test if feats_test is not None else np.asarray(groups)[te])
    out = {"n_test": int(len(yt)), "groupes_test": int(len(np.unique(gt))), "par_jeu": {}}
    if kind == "bin" and len(np.unique(yt)) < 2: out["note"] = "classe absente du test"; return out
    rng = np.random.default_rng(seed); ug = np.unique(gt); by = {g: np.flatnonzero(gt == g) for g in ug}; boots = [np.concatenate([by[g] for g in rng.choice(ug, len(ug), replace=True)]) for _ in range(B)]
    for name in feats:
        v = metric(yt, sc[name]); d = {"metrique": v}
        if name != ref and ref in sc:
            diffs = [metric(yt[ii], sc[name][ii]) - metric(yt[ii], sc[ref][ii]) for ii in boots]; diffs = [x for x in diffs if np.isfinite(x)]
            d["diff_vs_ref"] = float(v - metric(yt, sc[ref])); d["diff_ic95"] = [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))] if len(diffs) > 50 else [None, None]
            d["diff_exclut_0"] = bool(d["diff_ic95"][0] is not None and (d["diff_ic95"][0] > 0 or d["diff_ic95"][1] < 0))
        out["par_jeu"][name] = d
    out["ref"] = ref; out["metrique"] = "auc" if kind == "bin" else "r2"
    return out


def probe_suite(feats, y, groups, kind="bin", seed=0, test_idx=None, n_perm=1):
    """Applique la meme sonde a plusieurs jeux de caracteristiques (dict nom -> X) + controle « labels permutes » (permutation DANS le train et le test, par etats)."""
    f = probe_binary if kind == "bin" else probe_reg; out = {}
    for name, X in feats.items(): out[name] = f(X, y, groups, seed, test_idx)
    rng = np.random.default_rng(seed + 99); first = next(iter(feats)); key = "auc" if kind == "bin" else "r2"
    perms = [f(feats[first], rng.permutation(y), groups, seed, test_idx) for _ in range(max(1, n_perm))]
    vals = [p[key] for p in perms if np.isfinite(p[key])]
    out[f"{first}__labels_permutes"] = {key: float(np.mean(vals)) if vals else float("nan"), f"{key}_max": float(np.max(vals)) if vals else None, "n_permutations": len(perms), "n_test": perms[0]["n_test"]}
    return out
