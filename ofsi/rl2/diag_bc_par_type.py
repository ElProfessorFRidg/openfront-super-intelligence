"""Diagnostic HORS LIGNE : perte / precision de l'imitation (BC) PAR TYPE d'action du professeur, sur les decisions de VALIDATION de pretrain.py.

Question : la sous-emission de UPGRADE / BUILD_City / NUKE / ATTACK_PLAYER observee en jeu par l'eleve (sel75_*, ledger) est-elle DEJA visible hors ligne (teacher forcing sur les
etats de validation), ou n'apparait-elle qu'en jeu (derive de distribution / decodage) ?

Lecture seule : aucun code existant modifie ; aucune partie jouee (pas de moteur) ; 3 fils CPU. Le decoupage train/validation est celui de `pretrain.Data` (seed 0, val_frac 0,15, par episode) :
on importe la MEME classe, on verifie l'empreinte `val_eps_sha256` contre runs/*/pretrain_report.json quand il existe.

Pour chaque checkpoint (modele charge avec ckpt.load + ckpt.build_model, defauts OFSI_PARAMMASK=1 et OFSI_MASKSTOP=1 conserves) :
  A. TEACHER FORCING (model.act(o, actions=...)) : au sous-pas k (0..2) le type est evalue avec les memes masques que PolicyV2.act (recalcules ici et verifies bit a bit sur le 1er pas contre
     `type_probs0`, et la somme type + pointeur + parametre contre `logp`). Par type du PROFESSEUR : n, NLL du type, top-1, probabilite moyenne du type correct, ligne de confusion reduite.
  B. FREQUENCES PREDITES : masse de probabilite moyenne (= frequence d'echantillonnage ATTENDUE, sous prefixe force par le professeur), frequence argmax, frequence du professeur.
  C. LIBRE (sans teacher forcing, memes etats) : echantillonnage (comme NeuralAgent : type, pointeur, parametre tires) sur 2 graines et glouton : nombre de decisions contenant chaque type
     pour 1000 decisions, rapporte a celui du professeur (marqueur direct de la sous-emission hors derive d'etats).
  D. Intervalles de confiance : bootstrap par EPISODE (les decisions d'un episode ne sont pas independantes).
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share OMP_NUM_THREADS=3 PYTHONPATH=. python ofsi/rl2/diag_bc_par_type.py [--max-val N] [--only it2,it2b,e08]"""
import sys, os, json, time, glob, hashlib, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
import torch

ROOT = pathlib.Path(__file__).resolve().parents[2]
KEY = ["UPGRADE", "BUILD_City", "NUKE_Atom Bomb", "ATTACK_PLAYER", "ATTACK_NEUTRAL", "BOAT", "BUILD_Port", "BUILD_Factory", "STOP"]
PRIO = ["UPGRADE", "BUILD_City", "NUKE_Atom Bomb", "ATTACK_PLAYER"]
STEP_EDGES = [0, 1, 100, 250, 500, 750, 1000, 10 ** 6]       # indice de decision dans l'episode (`step`) ; les collectes s'arretent a max-steps 1000 (indices <= 999)
# nom -> (checkpoint, motif de donnees de pretrain, rapport de pretrain pour l'empreinte de validation (None = absent), recette)
CONFIGS = {
    "it2": ("runs/_snap/spawn_it2_last.pt", "data/agg_v5_it5/*.npz", "runs/bc_v5_spawn_it2/pretrain_report.json", "bc_v5_spawn_it2 ckpt_e11 (agrege it5 : demos_v5+spawn x5 liens+dagger_v5_it1/it2+dagger_spawn_it1(it3)+dagger_spawn_it2)"),
    "it2b": ("runs/_snap/spawn_it2b_last.pt", "data/agg_v5_it5b/*.npz", "runs/bc_v5_spawn_it2b/pretrain_report.json", "bc_v5_spawn_it2b ckpt_e11 (demos_v5+spawn_v5 x1+dagger_spawn_it2)"),
    "e08": ("runs/_snap/spawn_it1_e08.pt", "data/agg_v5_it4/*.npz", None, "bc_v5_spawn_it1 ckpt_e08 (agrege it4, 9 epoques sur 12 prevues, interrompu)"),
}


# ----------------------------------------------------------------------------------------------------------------------------------------------------------------
# fonctions pures (testees dans test_diag_bc_par_type.py)
def alive_from_labels(types, stop):
    """types [N,M] -> alive [N,M] : le sous-pas k est 'vivant' ssi aucun STOP aux sous-pas precedents (meme regle que PolicyV2.act)."""
    alive = np.ones(types.shape, bool)
    for k in range(1, types.shape[1]): alive[:, k] = alive[:, k - 1] & (types[:, k - 1] != stop)
    return alive


def light_split(paths_ep, seed=0, val_frac=0.15):
    """Meme decoupage que pretrain.Data (ordre des fichiers = glob trie ; np.unique ; shuffle default_rng(seed) ; nv = max(1, int(n * val_frac))) a partir des seuls identifiants `ep` (leger)."""
    ep = np.concatenate(paths_ep); eps = np.unique(ep); rng = np.random.default_rng(seed); rng.shuffle(eps); nv = max(1, int(len(eps) * val_frac))
    val = set(eps[:nv].tolist()); sha = hashlib.sha256(np.sort(np.array(sorted(val), np.int64)).tobytes()).hexdigest()
    return val, sha


def cluster_ratio(ep, num, den, B=400, seed=0):
    """Rapport sum(num)/sum(den) et IC95 % par bootstrap d'EPISODES (reechantillonnage des episodes avec remise)."""
    ep = np.asarray(ep); u, inv = np.unique(ep, return_inverse=True); n_e = len(u)
    sn = np.bincount(inv, weights=np.asarray(num, np.float64), minlength=n_e); sd = np.bincount(inv, weights=np.asarray(den, np.float64), minlength=n_e)
    tot = sd.sum(); val = float(sn.sum() / tot) if tot > 0 else None
    if tot <= 0 or n_e < 2: return val, None, None
    rng = np.random.default_rng(seed); ids = rng.integers(0, n_e, size=(B, n_e)); a, b = sn[ids].sum(1), sd[ids].sum(1); ok = b > 0
    r = a[ok] / b[ok]
    return val, float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))


def type_masks(type_mask, labels, alive_k, used, stop, maskstop):
    """Masque de types au sous-pas k, copie EXACTE de PolicyV2.act : m = type_mask & ~used ; STOP |= type_mask[STOP] ; (MASKSTOP) STOP |= ~m.any(-1)."""
    m = type_mask & ~used
    m[:, stop] = m[:, stop] | type_mask[:, stop]
    if maskstop: m[:, stop] = m[:, stop] | ~m.any(-1)
    return m


def agg_by_type(lab, probs, lt, legal, nt, stop, names):
    """Table par type du PROFESSEUR sur les lignes (decision, sous-pas) fournies (deja filtrees 'vivantes') :
    lab [n] int, probs [n,nt] (softmax masque), lt [n] logp du type correct (<=0), legal [n,nt] bool. Retourne dict nom -> metriques + vecteurs globaux."""
    am = probs.argmax(1); n = len(lab); out = {}
    cnt_t = np.bincount(lab, minlength=nt); cnt_a = np.bincount(am, minlength=nt); mass = probs.sum(0)
    for c in range(nt):
        sel = lab == c
        n_c = int(sel.sum())
        pm = float(cnt_a[c])
        row = {"n_prof": n_c, "freq_prof": n_c / max(n, 1), "freq_argmax": pm / max(n, 1), "freq_echant_attendue": float(mass[c] / max(n, 1)), "n_argmax": int(cnt_a[c])}
        if n_c:
            hit = int((am[sel] == c).sum())
            row.update({"nll_type": float(-lt[sel].mean()), "top1": hit / n_c, "p_moy_correct": float(probs[sel, c].mean()), "legal": float(legal[sel, c].mean()),
                        "precision_argmax": (hit / pm) if pm else None, "argmax_dist": {names[j]: int(v) for j, v in enumerate(np.bincount(am[sel], minlength=nt)) if v}})
        out[names[c]] = row
    return out


# ----------------------------------------------------------------------------------------------------------------------------------------------------------------
def group_of(path):
    r = os.path.realpath(path); d = os.path.basename(os.path.dirname(r))
    return d if d else os.path.basename(r)


def data_stats(data, S, names):
    """Composition des shards de train/val : par type du professeur (sous-pas 0 et decisions contenant le type), par groupe de shards ; poids de classes : AUCUN (voir rapport)."""
    D = data.D; stop = S.T["STOP"]; types = D["types"]; grp = np.array([group_of(p) for p in data.info["paths"]])[data.info["row_shard"]]
    out = {"n_rows": int(data.n), "n_train": int(len(data.tr)), "n_val": int(len(data.va)), "eps_train": int(data.eps_tr), "eps_val": int(data.eps_va), "val_eps_sha256": data.val_eps_sha256,
           "oversample_max": float(data.row_os.max()), "oversample_min": float(data.row_os.min()), "n_fichiers": len(data.info["paths"]), "fichiers_dupliques": [os.path.basename(p) for p, _ in data.info["duplicates"]]}
    for nm, idx in (("train", data.tr), ("val", data.va)):
        t = types[idx]; al = alive_from_labels(t, stop); n = len(idx); d = {}
        for c, name in enumerate(names):
            d[name] = {"step0": int((t[:, 0] == c).sum()), "pct_step0": float((t[:, 0] == c).mean()), "decisions_contenant": int(((t == c) & al).any(1).sum()), "pour_1000_decisions": 1000.0 * float(((t == c) & al).any(1).mean())}
        out[nm] = d
        stp = D["step"][idx]; sbn = {}
        for bi in range(len(STEP_EDGES) - 1):
            s = (stp >= STEP_EDGES[bi]) & (stp < STEP_EDGES[bi + 1])
            if s.any(): sbn[f"[{STEP_EDGES[bi]},{STEP_EDGES[bi + 1]})"] = {"n": int(s.sum()), **{n_: float(1000.0 * ((t[s] == S.T[n_]) & al[s]).any(1).mean()) for n_ in KEY if n_ != "STOP"}}
        out[nm + "_par_tranche_de_pas"] = sbn; out[nm + "_step_max"] = int(stp.max())
        out[nm + "_groups"] = {}
        for g in sorted(set(grp[idx].tolist())):
            sel = grp[idx] == g; tg = t[sel]; alg = al[sel]; ng = int(sel.sum())
            out[nm + "_groups"][g] = {"n": ng, **{name: float(1000.0 * ((tg == S.T[name]) & alg).any(1).mean()) for name in KEY}}
    return out


def run_ckpt(name, cfg, a, S, M, ckpt, pre):
    t0 = time.time(); path, pattern, rep, recipe = cfg; torch.set_num_threads(3); torch.manual_seed(0); np.random.seed(0)
    info = {"nom": name, "checkpoint": path, "recette": recipe, "donnees": pattern}
    c = ckpt.load(str(ROOT / path)); model = ckpt.build_model(c); model.eval(); info["pretrain_meta"] = c.get("pretrain"); info["arch"] = c.get("arch")
    info["sha256_checkpoint"] = open(str(ROOT / path) + ".sha256").read().strip()
    data = pre.Data(str(ROOT / pattern), seed=0); stop = S.T["STOP"]; NT = S.NT; names = S.TYPES
    info["val_eps_sha256"] = data.val_eps_sha256; info["n_val_decisions"] = int(len(data.va)); info["n_train_decisions"] = int(len(data.tr))
    if rep and os.path.exists(str(ROOT / rep)):
        r = json.load(open(str(ROOT / rep))); info["val_eps_sha256_rapport"] = r.get("val_eps_sha256"); info["hash_val_identique"] = (r.get("val_eps_sha256") == data.val_eps_sha256)
        info["n_val_decisions_rapport"] = r.get("n_val_decisions"); info["n_train_decisions_rapport"] = r.get("n_train_decisions"); info["val_bc_global_derniere_epoque_rapport"] = r["hist"][-1]["val_bc_global"] if r.get("hist") else None
    else: info["val_eps_sha256_rapport"] = None; info["hash_val_identique"] = None
    stats = data_stats(data, S, names)
    va = data.va if not a.max_val else np.sort(np.random.default_rng(0).choice(data.va, size=min(a.max_val, len(data.va)), replace=False))
    rs = np.random.default_rng(1); trs = data.tr if not a.train_sub else np.sort(rs.choice(data.tr, size=min(a.train_sub, len(data.tr)), replace=False))
    grp_rows = np.array([group_of(p) for p in data.info["paths"]])[data.info["row_shard"]]

    def tf_pass(rows, tag):
        """Teacher forcing sur `rows` ; renvoie dict de tableaux numpy (par ligne x sous-pas)."""
        N = len(rows); Mn = S.M_SUB; lt = np.zeros((N, Mn), np.float64); lp_ = np.zeros((N, Mn), np.float64); lq = np.zeros((N, Mn), np.float64)
        probs = np.zeros((N, Mn, NT), np.float32); legal = np.zeros((N, Mn, NT), bool); alive = np.zeros((N, Mn), bool); lab = np.zeros((N, Mn), np.int64); tot = np.zeros(N); chk = 0.0; chk0 = 0.0
        cap = []; hk = model.type_head.register_forward_hook(lambda m_, i_, o_: cap.append(o_.detach().float()))
        try:
            with torch.no_grad():
                for i in range(0, N, a.bs):
                    idx = rows[i:i + a.bs]; o, act, _ = data.batch(idx, "cpu"); cap.clear(); B = len(idx)
                    r = model.act(o, actions=act)
                    used = torch.zeros(B, NT, dtype=torch.bool); al = torch.ones(B, dtype=torch.bool); ar = torch.arange(B)
                    for k in range(Mn):
                        m = type_masks(o["type_mask"], act["types"][:, k], al, used, stop, M.MASKSTOP); tl = cap[k].masked_fill(~m, M.NEG); ls = torch.log_softmax(tl, -1)
                        t = torch.where(al, act["types"][:, k], torch.full_like(act["types"][:, k], stop))
                        lt_k = ls[ar, t]; pr_k = ls.exp()
                        has_ptr = al & ~model.no_ptr[t]; p = torch.where(has_ptr, act["ptrs"][:, k], torch.zeros_like(act["ptrs"][:, k]))
                        lpp = torch.log_softmax(r["ptr_scores"][:, k], -1)[ar, p]
                        has_par = al & model.uses_param[t]; lpr = torch.log_softmax(r["param_logits"][:, k], -1)[ar, act["params"][:, k]]
                        sl = slice(i, i + B)
                        lt[sl, k] = torch.where(al, lt_k, torch.zeros_like(lt_k)).numpy(); lp_[sl, k] = torch.where(has_ptr, lpp, torch.zeros_like(lpp)).numpy(); lq[sl, k] = torch.where(has_par, lpr, torch.zeros_like(lpr)).numpy()
                        probs[sl, k] = pr_k.numpy(); legal[sl, k] = m.numpy(); alive[sl, k] = al.numpy(); lab[sl, k] = t.numpy()
                        if k == 0: chk0 = max(chk0, float((pr_k - r["type_probs0"]).abs().max()))
                        used = used | torch.nn.functional.one_hot(t, NT).bool(); used[:, stop] = False; al = al & (t != stop)
                    tot[i:i + B] = r["logp"].numpy()
                    chk = max(chk, float((torch.from_numpy(lt[i:i + B] + lp_[i:i + B] + lq[i:i + B]).sum(1) - r["logp"]).abs().max()))
        finally: hk.remove()
        return {"lt": lt, "lp": lp_, "lq": lq, "probs": probs, "legal": legal, "alive": alive, "lab": lab, "tot": tot, "chk_logp_maxabs": chk, "chk_tp0_maxabs": chk0, "rows": rows}

    def free_pass(rows, greedy, seed):
        N = len(rows); out = np.zeros((N, S.M_SUB), np.int64)
        torch.manual_seed(seed)
        with M.infer_ctx():
            for i in range(0, N, a.bs):
                idx = rows[i:i + a.bs]; o, _, _ = data.batch(idx, "cpu"); r = model.act(o, greedy=greedy); out[i:i + len(idx)] = r["types"].numpy()
        return out

    V = tf_pass(va, "val"); info["controle_tp0_max_ecart"] = V["chk_tp0_maxabs"]; info["controle_logp_max_ecart"] = V["chk_logp_maxabs"]
    nll_row = -V["tot"]; info["val_nll_totale_moy"] = float(nll_row.mean()); info["val_nll_composantes"] = {"type": float(-V["lt"].sum(1).mean()), "pointeur": float(-V["lp"].sum(1).mean()), "param": float(-V["lq"].sum(1).mean())}
    info["temps_tf_val_s"] = round(time.time() - t0)
    ep = data.D["ep"][va]; lab0 = V["lab"][:, 0]
    # ---- tables par type, par sous-pas et groupees
    out = {"info": info, "stats_donnees": stats, "par_type": {}}
    for k in range(S.M_SUB):
        sel = V["alive"][:, k]; out["par_type"][f"sous_pas_{k}"] = {"n_lignes": int(sel.sum()), "types": agg_by_type(V["lab"][sel, k], V["probs"][sel, k], V["lt"][sel, k], V["legal"][sel, k], NT, stop, names)}
    sel = V["alive"]; labp = V["lab"][sel]; probs_p = V["probs"][sel]; ltp = V["lt"][sel]; legp = V["legal"][sel]
    out["par_type"]["groupes_pooles"] = {"n_lignes": int(sel.sum()), "types": agg_by_type(labp, probs_p, ltp, legp, NT, stop, names)}
    # decomposition de la perte par type du professeur (lignes (decision, sous-pas) vivantes)
    lq_p, lp_p = V["lq"][sel], V["lp"][sel]; tot_nll = float(-(ltp.sum() + lp_p.sum() + lq_p.sum())); dec = {}
    for c, nm in enumerate(names):
        s = labp == c
        if s.any(): dec[nm] = {"n": int(s.sum()), "nll_type_moy": float(-ltp[s].mean()), "nll_ptr_moy": float(-lp_p[s].mean()), "nll_param_moy": float(-lq_p[s].mean()), "nll_ligne_moy": float(-(ltp[s] + lp_p[s] + lq_p[s]).mean()), "part_de_la_perte_totale": float(-(ltp[s].sum() + lp_p[s].sum() + lq_p[s].sum()) / tot_nll)}
    out["decomposition_perte"] = {"types": dec, "nll_totale_lignes": tot_nll}
    # ---- decisions : le professeur, l'attendu (teacher forcing), libre (echantillonnage 2 graines, glouton)
    teach = {c: ((V["lab"] == c) & V["alive"]).any(1) for c in range(NT) if c != stop}
    fr_s = [free_pass(va, False, s) for s in (0, 1)]; fr_g = free_pass(va, True, 0)
    emit = lambda arr: {c: (arr == c).any(1) for c in range(NT) if c != stop}
    es = [emit(x) for x in fr_s]; eg = emit(fr_g); dec_out = {}
    for c in range(NT):
        if c == stop: continue
        nm = names[c]; tp = teach[c]
        if tp.sum() == 0 and all(e[c].sum() == 0 for e in es) and eg[c].sum() == 0: continue
        d = {"prof_pour_1000": 1000.0 * float(tp.mean()), "n_prof": int(tp.sum()), "echant_pour_1000": [1000.0 * float(e[c].mean()) for e in es], "glouton_pour_1000": 1000.0 * float(eg[c].mean())}
        if tp.sum() > 0:
            d["ratio_echant_sur_prof"] = [float(e[c].sum() / tp.sum()) for e in es]; d["ratio_glouton_sur_prof"] = float(eg[c].sum() / tp.sum())
            if nm in KEY:
                r0 = cluster_ratio(ep, es[0][c], tp, B=a.boot); r1 = cluster_ratio(ep, es[1][c], tp, B=a.boot); rg = cluster_ratio(ep, eg[c], tp, B=a.boot)
                d["ratio_echant_g0_ic95"] = [r0[0], r0[1], r0[2]]; d["ratio_echant_g1_ic95"] = [r1[0], r1[1], r1[2]]; d["ratio_glouton_ic95"] = [rg[0], rg[1], rg[2]]
        dec_out[nm] = d
    out["decisions_libre"] = {"n_decisions": int(len(va)), "types": dec_out, "n_emis_moy_echant": [float((x != stop).sum(1).mean()) for x in fr_s], "n_emis_moy_glouton": float((fr_g != stop).sum(1).mean())}
    out["decisions_libre"]["n_emis_moy_prof"] = float(((V["lab"] != stop) & V["alive"]).sum(1).mean())
    out["decisions_libre"]["stop_au_pas0"] = {"prof": float((V["lab"][:, 0] == stop).mean()), "echant": [float((x[:, 0] == stop).mean()) for x in fr_s], "glouton": float((fr_g[:, 0] == stop).mean()), "prob_moy_attendue": float(V["probs"][:, 0, stop].mean())}
    # ---- IC bootstrap par episode (sous-pas 0) pour les types prioritaires/cles
    ci = {}; am0 = V["probs"][:, 0].argmax(1)
    for nm in KEY:
        c = S.T[nm]; s = (lab0 == c).astype(np.float64)
        if s.sum() == 0: continue
        ci[nm] = {"top1": list(cluster_ratio(ep, s * (am0 == c), s, B=a.boot)), "p_moy_correct": list(cluster_ratio(ep, s * V["probs"][:, 0, c], s, B=a.boot)), "nll_type": list(cluster_ratio(ep, -s * V["lt"][:, 0], s, B=a.boot)),
                  "rappel_STOP_quand_prof_emet": list(cluster_ratio(ep, s * (am0 == stop), s, B=a.boot))}
        # rapport (masse de probabilite sur le type) / (frequence du professeur), sous-pas 0 : 1 = calibre en moyenne
        ci[nm]["calibration_masse_sur_freq_prof"] = list(cluster_ratio(ep, V["probs"][:, 0, c], (lab0 == c).astype(np.float64), B=a.boot))
    out["ic95_sous_pas0"] = ci
    # ---- par tranche d'indice de decision dans l'episode (`step`) : le professeur, l'attendu (sous-pas 0), le libre (echantillonnage moyen des 2 graines, glouton)
    stp = data.D["step"][va]; edges = STEP_EDGES; sb = {}
    for bi in range(len(edges) - 1):
        s = (stp >= edges[bi]) & (stp < edges[bi + 1])
        if not s.any(): continue
        d = {"n": int(s.sum())}
        for nm in KEY[:-1]:
            c = S.T[nm]
            d[nm] = {"prof_pour_1000": 1000.0 * float(teach[c][s].mean()), "echant_pour_1000": 1000.0 * float(np.mean([e[c][s].mean() for e in es])), "glouton_pour_1000": 1000.0 * float(eg[c][s].mean()), "masse_pas0_pour_1000": 1000.0 * float(V["probs"][s, 0, c].mean())}
        sb[f"[{edges[bi]},{edges[bi + 1]})"] = d
    out["par_tranche_de_pas"] = sb
    # ---- conditionnement sur la LEGALITE du type au sous-pas 0 (masque du moteur) : le professeur emet-il / l'eleve donne-t-il de la masse quand le type est possible ?
    lg = {}
    for nm in KEY[:-1]:
        c = S.T[nm]; l0 = V["legal"][:, 0, c]
        lg[nm] = {"frac_decisions_legal": float(l0.mean()), "n_legal": int(l0.sum()), "prof_emet_pas0_sachant_legal": float((lab0[l0] == c).mean()) if l0.any() else None, "masse_moy_sachant_legal": float(V["probs"][l0, 0, c].mean()) if l0.any() else None,
                  "argmax_sachant_legal": float((am0[l0] == c).mean()) if l0.any() else None, "n_prof_pas0_illegal": int(((lab0 == c) & ~l0).sum())}
    out["sachant_legal_pas0"] = lg
    info["n_episodes_val"] = int(len(np.unique(ep))); info["n_episodes_val_de_jeu"] = int(len(np.unique(ep[data.D["step"][va] > 0])))      # episodes de JEU (un etat d'apparition = episode d'une ligne a step 0)
    # ---- confusion reduite (sous-pas 0) en FRACTIONS de lignes du professeur
    cols = KEY + ["autre"]; conf = {}
    for nm in KEY:
        c = S.T[nm]; s = lab0 == c
        if not s.any(): continue
        row = {}; pred = am0[s]; used_ = 0
        for cn in KEY: v = float((pred == S.T[cn]).mean()); row[cn] = v; used_ += v
        row["autre"] = max(0.0, 1.0 - used_); row["n"] = int(s.sum()); conf[nm] = row
    out["confusion_reduite_sous_pas0"] = conf
    # ---- par groupe de shards (val, sous-pas 0) : p_moy_correct / top1 des types cles
    g_rows = grp_rows[va]; gb = {}
    for g in sorted(set(g_rows.tolist())):
        sg = g_rows == g; d = {"n": int(sg.sum())}
        for nm in KEY:
            c = S.T[nm]; s = sg & (lab0 == c)
            if s.sum() >= 1: d[nm] = {"n": int(s.sum()), "top1": float((am0[s] == c).mean()), "p_moy_correct": float(V["probs"][s, 0, c].mean())}
        gb[g] = d
    out["par_groupe_val_sous_pas0"] = gb
    # ---- train (sous-echantillon) : meme metrique pour comparer ecart train/val
    if len(trs):
        Tr = tf_pass(trs, "train"); sel_t = Tr["alive"]; out["train_sous_echantillon"] = {"n_decisions": int(len(trs)), "nll_totale_moy": float((-Tr["tot"]).mean()), "types_pooles": agg_by_type(Tr["lab"][sel_t], Tr["probs"][sel_t], Tr["lt"][sel_t], Tr["legal"][sel_t], NT, stop, names),
                                                                           "sous_pas_0": agg_by_type(Tr["lab"][:, 0], Tr["probs"][:, 0], Tr["lt"][:, 0], Tr["legal"][:, 0], NT, stop, names)}
    info["temps_total_s"] = round(time.time() - t0)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--only", default="it2,it2b,e08"); ap.add_argument("--max-val", type=int, default=0, help="sous-echantillon de validation (essais rapides) ; 0 = TOUTE la validation")
    ap.add_argument("--train-sub", type=int, default=20000); ap.add_argument("--bs", type=int, default=256); ap.add_argument("--boot", type=int, default=400); ap.add_argument("--out", default="reports/diag_bc_par_type")
    a = ap.parse_args(); torch.set_num_threads(3)
    from ofsi.rl2 import space as S, ckpt, pretrain as pre
    from ofsi.rl2 import model as M
    assert os.environ.get("OFSI_OBS") == "v3" and os.environ.get("OFSI_FRACS") == "fine" and os.environ.get("OFSI_SPAWNFEAT") == "share", "profil v3/fine/share requis"
    outd = ROOT / a.out; outd.mkdir(parents=True, exist_ok=True)
    print(f"PARAMMASK={M.PARAMMASK} MASKSTOP={M.MASKSTOP} PACKENC={M.PACKENC} FASTINF={M.FASTINF}", flush=True)
    for name in a.only.split(","):
        res = run_ckpt(name, CONFIGS[name], a, S, M, ckpt, pre); res["info"]["flags"] = {"PARAMMASK": M.PARAMMASK, "MASKSTOP": M.MASKSTOP, "PACKENC": M.PACKENC, "FASTINF": M.FASTINF, "max_val": a.max_val, "train_sub": a.train_sub, "boot": a.boot}
        json.dump(res, open(outd / f"{name}.json", "w"), indent=1, default=float)
        i = res["info"]; print(name, {k: i[k] for k in ("val_eps_sha256", "hash_val_identique", "n_val_decisions", "val_nll_totale_moy", "controle_tp0_max_ecart", "controle_logp_max_ecart", "temps_total_s")}, flush=True)


if __name__ == "__main__":
    main()
