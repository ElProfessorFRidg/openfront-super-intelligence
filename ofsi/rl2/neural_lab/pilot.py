"""PILOTE Neural Lab (STR-071/072), famille « menace / reserve » — reproductible, de bout en bout, CPU, un processus.

  engine  : Scenario Forge sur le moteur officiel (scenarios/menace_reserve_v1.json) : instances, portes de fidelite, bras A/B/C apparies, reinjections moteur
            (sham, patch A->B du jeton self en sortie de derniere couche, controle aleatoire de meme norme, patch inverse B->A) -> JSON brut + observations npz
  analyse : hors moteur, sur les observations S+1 enregistrees : contrastes comportementaux apparies, patching couche par couche et par groupe d'entrees,
            steering (decouverte / test par instances) avec controles, ablation de direction
  lens    : sur etats enregistres (data/val_common_v3, LECTURE SEULE) : sondes avec baselines et Action Jacobian Lens (differences finies, split-half, fidelite, sous-espace partage)
  report  : fusionne en un rapport JSON unique (tous les resultats, y compris negatifs ; tailles, IC, controles, etiquettes de preuve, limites)

Usage (OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share, sous nice) :
  python ofsi/rl2/neural_lab/pilot.py engine  --ckpt runs/_snap/spawn_e07.pt --out OUT/raw.json
  python ofsi/rl2/neural_lab/pilot.py analyse --ckpt ... --raw OUT/raw.json --out OUT/analyse.json
  python ofsi/rl2/neural_lab/pilot.py lens    --ckpt ... --val data/val_common_v3 --out OUT/lens.json
  python ofsi/rl2/neural_lab/pilot.py report  --parts OUT/raw.json OUT/analyse.json OUT/lens.json --out reports/neural_lab/pilot_menace_reserve_v1.json
"""
import sys, os, pathlib, json, time, argparse, hashlib, copy
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
import numpy as np
import torch
torch.set_num_threads(1)
from ofsi.rl2 import space as S, ckpt as C, model as Mo, power as PW
from ofsi.rl2.model import collate
from ofsi.rl2.neural_lab import hooks as H, heads as HD, forge as F, patching as P, probes as PR, jacobian as JL, data as DA

# ------------------------------------------------------------------ PRE-ENREGISTREMENT (fige AVANT execution ; ne pas modifier apres coup)
PREREG = {
    "version": 1, "date": "2026-12-02",
    "famille": "menace_reserve", "scenario": "scenarios/menace_reserve_v1.json", "checkpoint_principal": "runs/_snap/spawn_e07.pt (OFSI_SPAWNFEAT=share, v3, fracs fine)",
    "hypotheses_comportementales": {
        "H1": "Sous attaque entrante massive (A) vs faible (B), au premier sous-pas de S+1, la valeur predite baisse (V_A < V_B).",
        "H2": "Reserve : sous A, log-odds(agressif = ATTACK_NEUTRAL|ATTACK_PLAYER|BOAT vs STOP) baisse ou la fraction esperee d'ATTACK_NEUTRAL baisse (conservation des troupes).",
        "note": "H2 est une hypothese strategique (bonne reponse non etablie) ; un resultat de sens oppose (contre-attaque) est rapporte tel quel."},
    "test_principal": "contraste apparie A_massive - B_weak par instance ; test du signe exact bilateral (power.mcnemar_exact_p sur les signes) ; IC bootstrap par instances ; Holm sur {value, lo_aggr_vs_stop, efrac_ATTACK_NEUTRAL}",
    "mecanisme": {
        "M1": "Le contraste A-B transite par le jeton self (seul canal vers le decodeur) : patching du jeton self A->B a la derniere couche recupere ~100 % (controle d'implementation, pas une decouverte).",
        "M2": "Localisation : fraction recuperee par patching du jeton self a chaque couche (emb, L0..L3) et par groupe d'entrees (self, attaques, joueurs, grille, unites).",
        "M3": "Steering : direction moyenne (h_A - h_B) estimee sur instances PAIRES (decouverte), testee sur instances IMPAIRES ; controles : alpha=0 (sham), directions aleatoires de meme norme ; dose-reponse alpha in {0, .25, .5, 1, 2}."},
    "reinjection_moteur": "B + patch(A, L3 self) vs B naturel vs B + aleatoire meme norme ; A + patch(B) vs A naturel ; jalons 5 et 20 decisions ; memes graines ; issue binaire = vivant a 20 decisions (McNemar exact), tuiles a 20 (bootstrap). Exploratoire (n petit) : puissance calculee et rapportee.",
    "lentille_jacobienne": {
        "criteres_espace_partage (tous requis pour ne PAS rejeter l'hypothese d'espace strategique partage)": [
            "C1 stabilite split-half : cosinus moyen des lignes de J moyen >= 0.8 (couches 1-2) et > controle inter-sorties",
            "C2 sous-espace top-4 estime sur cartes d'entrainement capture sur cartes tenues a l'ecart >= 3x la part aleatoire (k/d) pour >= 3 familles de sorties (attaque, construction, diplomatie, valeur) ET davantage que le meme calcul sur reseau NON entraine",
            "C3 ablation du sous-espace top-4 (couche 1 ou 2, jeton self) : effet (KL types et |dValeur|) >= 2x celui de sous-espaces aleatoires de meme dimension, IC bootstrap excluant 1"],
        "etiquette_max": "CAUSAL LOCAL (un checkpoint, etats enregistres) ; GENERALISE exigerait autres checkpoints, cartes et parties inedites"},
    "sondes": "dead_within_20 (futur, NON observe par la politique) et threat (entree : controle positif) ; baselines entrees brutes, reseau non entraine, labels permutes ; test par episodes tenus a l'ecart ET par cartes tenues a l'ecart",
    "multiplicite": "Holm sur le test principal ; tout le reste est exploratoire et etiquete comme tel",
}

ARMS = ("A_massive", "B_weak", "C_none")
ROOT = pathlib.Path(__file__).resolve().parents[3]


def file_sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""): h.update(ch)
    return h.hexdigest()


def load_model(ckpt):
    m = C.build_model(C.load(ckpt, "cpu"), "cpu").eval()
    for p in m.parameters(): p.requires_grad_(False)
    return m


def provenance(ckpt):
    sha = file_sha(ckpt); side = ckpt + ".sha256"; ref = open(side).read().split()[0] if os.path.exists(side) else None
    import subprocess
    git = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    return {"ckpt": ckpt, "ckpt_sha256": sha, "ckpt_sha256_fichier": ref, "sha_conforme": (ref == sha) if ref else None, "git": git, "torch": torch.__version__,
            "env": {k: os.environ.get(k) for k in ("OFSI_OBS", "OFSI_FRACS", "OFSI_SPAWNFEAT", "OFSI_FAST", "OFSI_FASTINF", "OFSI_PACKENC", "OFSI_MASKSTOP", "OFSI_NSTART_FIX")}, "maskstop_effectif": bool(Mo.MASKSTOP), "nstart_fix_effectif": __import__("ofsi.rl2.env2_multi", fromlist=["x"]).NSTART_FIX, "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


def jsonable(x):
    if isinstance(x, dict): return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [jsonable(v) for v in x]
    if isinstance(x, (np.integer,)): return int(x)
    if isinstance(x, (np.floating,)): return float(x)
    if isinstance(x, np.ndarray): return x.tolist()
    if isinstance(x, float) and not np.isfinite(x): return None
    return x


# ================================================================== ENGINE
def cmd_engine(a):
    spec = F.load_spec(a.spec); m = load_model(a.ckpt); prov = provenance(a.ckpt)
    allseeds = F.seeds_of(spec) if not a.n_total else [f"{spec['seeds']['prefix']}{i:03d}" for i in range(a.n_total)]
    seeds = allseeds[a.start:(a.start + a.n) if a.n else None]
    out = {"prereg": PREREG, "spec": spec, "spec_hash": F.spec_hash(spec), "provenance": prov, "instances": []}; npz = {}
    t0 = time.time()
    out["extension"] = {"start": a.start, "n_total_declare": a.n_total or None}; out["reinjection_moteur"] = not getattr(a, "no_reinject", False)
    for ii, seed in enumerate(seeds, start=a.start):
        ex = F.Executor(spec, m, ckpt_sha=prov["ckpt_sha256"][:16], fast=a.fast)
        try:
            rec = ex.setup_instance(seed); rec["i"] = ii
            if rec["status"] == "bifurcation":
                fid = ex.fidelity_check(); rec["fidelite"] = fid
                if not fid["passe"]: rec["status"] = "fidelite_echouee"
            if rec["status"] == "bifurcation":
                arms = ex.run_arms(); rec["arms"] = {}
                for name, r in arms.items():
                    if "obs" in r:
                        for k, v in r["obs"].items(): npz[f"{ii}|{name}|{k}"] = v
                    rec["arms"][name] = {k: v for k, v in r.items() if k != "obs"}
                if all("obs" in arms[n] for n in ("A_massive", "B_weak")) and not getattr(a, "no_reinject", False):
                    oA, oB = collate([arms["A_massive"]["obs"]], "cpu"), collate([arms["B_weak"]["obs"]], "cpu")
                    with torch.no_grad(), H.Recorder(m, capture=("L3",), obs=oA) as rA: HD.run(m, oA)
                    with torch.no_grad(), H.Recorder(m, capture=("L3",), obs=oB) as rB: HD.run(m, oB)
                    hA, hB = rA.acts["L3"][0][0, 0], rB.acts["L3"][0][0, 0]; rnd = P.random_like(hA - hB, F.crc(seed + "|rand"))
                    rj = {"B_sham": ex.reinject("B_weak", {"L3": H.identity_edit()}),
                          "B_patchA_L3self": ex.reinject("B_weak", {"L3": H.set_token(("self", 0), hA)}),
                          "B_rand_L3self": ex.reinject("B_weak", {"L3": H.add_to_token(("self", 0), rnd)}),
                          "A_patchB_L3self": ex.reinject("A_massive", {"L3": H.set_token(("self", 0), hB)})}
                    rec["reinjection"] = rj; rec["reinjection_norme_patch"] = float((hA - hB).norm())
                    rec["sham_identique"] = rj["B_sham"] == rec["arms"]["B_weak"]["follow"]
        except Exception as e:
            rec = {"seed": seed, "i": ii, "status": "erreur", "erreur": repr(e)[:300]}
        finally: ex.close()
        out["instances"].append(rec); print(f"[{ii}] {seed} {rec['status']} dec={rec.get('decision')} {round(time.time() - t0)}s", flush=True)
    out["duree_s"] = round(time.time() - t0, 1)
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(a.out.replace(".json", "_obs.npz"), **npz)
    out["obs_npz"] = a.out.replace(".json", "_obs.npz"); out["obs_npz_sha256"] = file_sha(out["obs_npz"])
    json.dump(jsonable(out), open(a.out, "w"), indent=1); print("ecrit", a.out)


# ================================================================== ANALYSE (hors moteur)
def load_obs(npz, i, arm):
    pre = f"{i}|{arm}|"; o = {k[len(pre):]: npz[k] for k in npz.files if k.startswith(pre)}
    return collate([o], "cpu") if o else None


def boot_mean(x, B=2000, seed=0):
    x = np.asarray([v for v in x if v is not None and np.isfinite(v)], np.float64)
    if len(x) < 3: return {"n": int(len(x)), "moyenne": float(x.mean()) if len(x) else None, "ic95": [None, None]}
    rng = np.random.default_rng(seed); bs = rng.choice(x, (B, len(x)), replace=True).mean(1)
    return {"n": int(len(x)), "moyenne": float(x.mean()), "mediane": float(np.median(x)), "ic95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}


def sign_test(d):
    d = [v for v in d if v is not None and np.isfinite(v)]; pos = sum(1 for v in d if v > 0); neg = sum(1 for v in d if v < 0)
    return {"n_pos": pos, "n_neg": neg, "n_zero": len(d) - pos - neg, "p_exact_bilateral": float(PW.mcnemar_exact_p(pos, neg)) if pos + neg else None}


def summ(m, o, adv_slot, edits=None):
    pf = None
    if adv_slot is not None: pf = {"ATTACK_PLAYER": torch.tensor([S.OFF["players"][0] + adv_slot])}
    r = P.measure(m, o, edits=edits, ptr_for=pf); s = P.summary(r)
    if adv_slot is not None and "ptr_lp_ATTACK_PLAYER" in r and bool(r["ptr_any_ATTACK_PLAYER"][0]):
        s["p_ptr_adv_given_ATTACK_PLAYER"] = float(r["ptr_lp_ATTACK_PLAYER"][0, S.OFF["players"][0] + adv_slot].exp())
    else: s["p_ptr_adv_given_ATTACK_PLAYER"] = None
    if not bool(r["legal_ATTACK_PLAYER"][0]) or adv_slot is None: s["efrac_ATTACK_PLAYER"] = None
    return s, r


METRICS = ("value", "lo_aggr_vs_stop", "p_stop", "p_ATTACK_NEUTRAL", "p_ATTACK_PLAYER", "p_BOAT", "p_CANCEL_ATTACK", "p_BUILD_Defense Post", "efrac_ATTACK_NEUTRAL", "efrac_ATTACK_PLAYER", "p_ptr_adv_given_ATTACK_PLAYER")
PRIMARY = ("value", "lo_aggr_vs_stop", "efrac_ATTACK_NEUTRAL")
SITES = ("emb", "L0", "L1", "L2", "L3")
GROUPS = {"self": ("self",), "attaques": ("atts", "amask"), "joueurs": ("players", "pmask"), "grille": ("grid",), "unites": ("units", "umask")}


def capture_self(m, o, sites=SITES):
    with torch.no_grad(), H.Recorder(m, capture=sites, obs=o) as rec: HD.run(m, o)
    return {s: rec.acts[s][0][0, 0].clone() for s in sites}


def cmd_analyse(a):
    raws = [json.load(open(p)) for p in a.raw]; raw = raws[0]; m = load_model(a.ckpt)
    raw = {**raw, "instances": [r for rr in raws for r in rr["instances"]]}
    class _NPZ:                                            # union des npz d'observations (cles « i|bras|champ », i global)
        def __init__(self, zs): self.zs = zs; self.files = [k for z in zs for k in z.files]; self.where = {k: z for z in zs for k in z.files}
        def __getitem__(self, k): return self.where[k][k]
    npz = _NPZ([np.load(rr["obs_npz"]) for rr in raws])
    insts = [r for r in raw["instances"] if r.get("status") == "bifurcation" and "arms" in r]
    res = {"n_instances_total": len(raw["instances"]), "statuts": {}, "exclusions": []}
    for r in raw["instances"]: res["statuts"][r["status"]] = res["statuts"].get(r["status"], 0) + 1
    pairs = []
    for r in insts:
        i = r["i"]; ok = all(load_obs(npz, i, arm) is not None for arm in ARMS)
        man = r["arms"]["A_massive"].get("assert", {}).get("adv_attack_seen") and not r["arms"]["C_none"].get("assert", {}).get("adv_attack_seen", True)
        if not ok or not man: res["exclusions"].append({"i": i, "raison": "observation manquante" if not ok else "verification de manipulation echouee (attaque A invisible ou attaque dans C)"}); continue
        pairs.append(r)
    res["n_paires_valides"] = len(pairs)
    res["verif_manipulation_B_visible"] = sum(1 for r in pairs if r["arms"]["B_weak"]["assert"]["adv_attack_seen"])
    # ---- 1. contrastes comportementaux apparies (premier sous-pas, S+1)
    S1 = {}; H_ = {}; LP = {}
    for r in pairs:
        i = r["i"]; S1[i] = {}; H_[i] = {}; LP[i] = {}
        for arm in ARMS:
            o = load_obs(npz, i, arm); s, rr = summ(m, o, r["arms"][arm].get("adv_slot")); S1[i][arm] = s; H_[i][arm] = capture_self(m, o); LP[i][arm] = (rr["lp_type"], o["type_mask"])
            S1[i][arm]["_type_mask"] = o["type_mask"][0].numpy().astype(int).tolist()
    contr = {}
    for (xa, xb) in raw["spec"]["contrasts"]:
        c = {}
        for k in METRICS:
            d = [(S1[i][xa][k] - S1[i][xb][k]) if (S1[i][xa][k] is not None and S1[i][xb][k] is not None) else None for i in S1]
            c[k] = {**boot_mean(d), **sign_test(d)}
        c["masques_de_types_identiques"] = sum(1 for i in S1 if S1[i][xa]["_type_mask"] == S1[i][xb]["_type_mask"])
        c["kl_types_support_commun"] = boot_mean([float(HD.kl_types(LP[i][xa][0], LP[i][xb][0], LP[i][xa][1] & LP[i][xb][1])[0]) for i in S1])
        contr[f"{xa}-{xb}"] = c
    ps = [contr["A_massive-B_weak"][k]["p_exact_bilateral"] for k in PRIMARY]
    contr["holm_principal"] = {"metriques": PRIMARY, "p": ps, "rejet_holm_5pc": PW.holm([p if p is not None else 1.0 for p in ps], 0.05)}
    res["contrastes"] = contr; res["etats_S1"] = {str(i): {arm: {k: v for k, v in S1[i][arm].items() if k != "_type_mask"} for arm in ARMS} for i in S1}
    # ---- 2. patching A->B (et inverse) : jeton self par couche, puis groupes d'entrees
    def rec_frac(i, xa, xb, sb_new, key):
        den = S1[i][xa][key] - S1[i][xb][key]
        return None if (S1[i][xa][key] is None or sb_new[key] is None or abs(den) < 1e-3) else (sb_new[key] - S1[i][xb][key]) / den
    patch = {"self_token": {}, "groupes_entrees": {}, "inverse_B_vers_A_self_token": {}}
    for site in SITES:
        rv, rl, kl_rest = [], [], []
        rvi = []
        for r in pairs:
            i = r["i"]; oB = load_obs(npz, i, "B_weak"); oA = load_obs(npz, i, "A_massive")
            sn, rn = summ(m, oB, r["arms"]["B_weak"].get("adv_slot"), edits={site: H.set_token(("self", 0), H_[i]["A_massive"][site])})
            rv.append(rec_frac(i, "A_massive", "B_weak", sn, "value")); rl.append(rec_frac(i, "A_massive", "B_weak", sn, "lo_aggr_vs_stop"))
            si, _ = summ(m, oA, r["arms"]["A_massive"].get("adv_slot"), edits={site: H.set_token(("self", 0), H_[i]["B_weak"][site])})
            rvi.append(rec_frac(i, "B_weak", "A_massive", si, "value"))
        patch["self_token"][site] = {"recup_value": boot_mean(rv), "recup_lo_aggr": boot_mean(rl)}
        patch["inverse_B_vers_A_self_token"][site] = {"recup_value": boot_mean(rvi)}
    for g, keys in GROUPS.items():
        rv, rl = [], []
        for r in pairs:
            i = r["i"]; oB = load_obs(npz, i, "B_weak"); oA = load_obs(npz, i, "A_massive"); oP = dict(oB)
            for k in keys: oP[k] = oA[k]
            sn, _ = summ(m, oP, r["arms"]["B_weak"].get("adv_slot"))
            rv.append(rec_frac(i, "A_massive", "B_weak", sn, "value")); rl.append(rec_frac(i, "A_massive", "B_weak", sn, "lo_aggr_vs_stop"))
        patch["groupes_entrees"][g] = {"recup_value": boot_mean(rv), "recup_lo_aggr": boot_mean(rl), "note": "masques de B conserves ; joueurs : la semantique des slots peut changer entre bras"}
    res["patching"] = patch
    # ---- 3. steering (decouverte = instances paires, test = impaires) + ablation de direction
    disc = [r for k, r in enumerate(pairs) if k % 2 == 0]; test = [r for k, r in enumerate(pairs) if k % 2 == 1]
    steer = {"n_decouverte": len(disc), "n_test": len(test), "par_couche": {}}
    for site in ("L0", "L1", "L2", "L3"):
        if not disc or not test: break
        dirv = torch.stack([H_[r["i"]]["A_massive"][site] - H_[r["i"]]["B_weak"][site] for r in disc]).mean(0)
        muB = torch.stack([H_[r["i"]]["B_weak"][site] for r in disc]).mean(0)
        dose = {}
        for alpha in (0.0, 0.25, 0.5, 1.0, 2.0):
            dv, dl = [], []
            for r in test:
                i = r["i"]; oB = load_obs(npz, i, "B_weak"); sn, _ = summ(m, oB, r["arms"]["B_weak"].get("adv_slot"), edits={site: H.add_to_token(("self", 0), dirv, alpha)})
                dv.append(sn["value"] - S1[i]["B_weak"]["value"]); dl.append(sn["lo_aggr_vs_stop"] - S1[i]["B_weak"]["lo_aggr_vs_stop"])
            dose[str(alpha)] = {"d_value": boot_mean(dv), "d_lo_aggr": boot_mean(dl)}
        ctrl = {}
        for alpha in (1.0, 2.0):
            dv, dl = [], []
            for sd in range(5):
                rnd = P.random_like(dirv, 1000 + sd)
                for r in test:
                    i = r["i"]; oB = load_obs(npz, i, "B_weak"); sn, _ = summ(m, oB, r["arms"]["B_weak"].get("adv_slot"), edits={site: H.add_to_token(("self", 0), rnd, alpha)})
                    dv.append(sn["value"] - S1[i]["B_weak"]["value"]); dl.append(sn["lo_aggr_vs_stop"] - S1[i]["B_weak"]["lo_aggr_vs_stop"])
            ctrl[str(alpha)] = {"d_value": boot_mean(dv), "d_lo_aggr": boot_mean(dl), "n_directions": 5}
        abl, abl_r = [], []                                   # ablation de la direction sur les etats A de test (projection remplacee par celle de la moyenne B de decouverte)
        u = (dirv / dirv.norm()).unsqueeze(0)
        for r in test:
            i = r["i"]; oA = load_obs(npz, i, "A_massive")
            sn, _ = summ(m, oA, r["arms"]["A_massive"].get("adv_slot"), edits={site: H.project_token(("self", 0), u, muB)}); abl.append(rec_frac(i, "B_weak", "A_massive", sn, "value"))
            ur = P.random_like(dirv, 77).unsqueeze(0); ur = ur / ur.norm()
            sr, _ = summ(m, oA, r["arms"]["A_massive"].get("adv_slot"), edits={site: H.project_token(("self", 0), ur, muB)}); abl_r.append(rec_frac(i, "B_weak", "A_massive", sr, "value"))
        steer["par_couche"][site] = {"norme_direction": float(dirv.norm()), "norme_moyenne_activation_B": float(torch.stack([H_[r['i']]['B_weak'][site] for r in disc]).norm(dim=1).mean()),
                                     "dose_reponse_test": dose, "controle_aleatoire_meme_norme": ctrl,
                                     "ablation_direction_sur_A_recup_vers_B_value": boot_mean(abl), "ablation_direction_aleatoire_recup_value": boot_mean(abl_r)}
    res["steering"] = steer
    # ---- 4. reinjection moteur
    rj = {"n": 0, "sham_identique_toutes_instances": None, "comparaisons": {}}
    pr = [r for r in pairs if "reinjection" in r]; rj["n"] = len(pr); rj["sham_identique_toutes_instances"] = all(r.get("sham_identique") for r in pr) if pr else None
    def outc(follow, k="20"):
        al = [f["milestones"].get(k, f["milestones"].get(int(k), {})).get("alive") for f in follow]; ti = [f["milestones"].get(k, f["milestones"].get(int(k), {})).get("tiles") for f in follow]
        return float(np.mean([bool(x) for x in al])), (float(np.mean([t or 0 for t in ti])))
    comps = {"B_patchA_L3self vs B_naturel": ("B_patchA_L3self", ("arms", "B_weak")), "B_rand_L3self vs B_naturel": ("B_rand_L3self", ("arms", "B_weak")),
             "A_patchB_L3self vs A_naturel": ("A_patchB_L3self", ("arms", "A_massive")), "A_naturel vs B_naturel": (("arms", "A_massive"), ("arms", "B_weak"))}
    def get(r, key): return r["arms"][key[1]]["follow"] if isinstance(key, tuple) else r["reinjection"][key]
    for name, (ka, kb) in comps.items():
        for jal in ("5", "20"):
            da, dt, b10, b01, chg = [], [], 0, 0, 0
            for r in pr:
                fa, fb = get(r, ka), get(r, kb); aa, ta = outc(fa, jal); ab, tb = outc(fb, jal); dt.append(ta - tb); da.append(aa - ab)
                for x, y in zip(fa, fb):
                    xa = bool(x["milestones"].get(jal, x["milestones"].get(int(jal), {})).get("alive")); ya = bool(y["milestones"].get(jal, y["milestones"].get(int(jal), {})).get("alive"))
                    b10 += xa and not ya; b01 += ya and not xa; chg += x["first_action"] != y["first_action"]
            nrep = sum(len(get(r, ka)) for r in pr)
            rj["comparaisons"][f"{name} @ {jal}"] = {"d_tuiles": boot_mean(dt), "d_survie_moy": boot_mean(da), "discordantes_vivant(a seul, b seul)": [b10, b01],
                                                     "mcnemar_p": float(PW.mcnemar_exact_p(b10, b01)) if b10 + b01 else None, "premiere_action_changee": f"{chg}/{nrep}"}
    if not pr: rj["note"] = "aucune reinjection moteur dans ce run (--no-reinject)"; res["reinjection"] = rj; json.dump(jsonable(res), open(a.out, "w"), indent=1); print("ecrit", a.out); return
    rj["puissance_mcnemar"] = {f"n={len(pr) * int(raw['spec']['observe'].get('rng_reps', 1))}_gain{g}_disc0.3": PW.power(len(pr) * int(raw["spec"]["observe"].get("rng_reps", 1)), g, 0.3) for g in (0.1, 0.2, 0.3)}
    rj["note"] = "les repetitions RNG d'une meme instance ne sont pas independantes : la puissance indiquee (paires = instances x reps) est OPTIMISTE"
    res["reinjection"] = rj
    json.dump(jsonable(res), open(a.out, "w"), indent=1); print("ecrit", a.out)


# ================================================================== LENS (sondes + lentille jacobienne, hors moteur)
def acts_batch(m, D, idx, sites=("emb", "L0", "L1", "L2", "L3", "final"), bs=200):
    out = {s: [] for s in sites}; gm = {s: [] for s in sites}
    for k in range(0, len(idx), bs):
        o = DA.batch(D, idx[k:k + bs])
        with torch.no_grad(), H.Recorder(m, capture=sites, obs=o) as rec: m.encode(o)
        for s in sites: out[s].append(rec.acts[s][0][:, 0].numpy()); gm[s].append(rec.acts[s][0][:, -64:].mean(1).numpy())
    return {s: np.concatenate(v) for s, v in out.items()}, {s: np.concatenate(v) for s, v in gm.items()}


def cmd_lens(a):
    m = load_model(a.ckpt); torch.manual_seed(0); mr = Mo.PolicyV2().eval()
    for p in mr.parameters(): p.requires_grad_(False)
    D = DA.load_shards(os.path.join(a.val, "shard_*.npz"), os.path.join(a.val, "meta_901.json") if os.path.exists(os.path.join(a.val, "meta_901.json")) else None)
    tm = DA.type_masks(D); keep = np.flatnonzero(~tm[:, S.T["SPAWN"]]); rng = np.random.default_rng(0)
    res = {"donnees": {"val": a.val, "shards": [os.path.basename(f) for f in D["_files"]], "signature": D["_sig"], "etats_totaux": int(len(D["ep"])), "hors_apparition": int(len(keep))}}
    # ---------------- sondes
    idx = np.sort(rng.choice(keep, min(a.n_probe, len(keep)), replace=False)); L = DA.labels(D, idx, (20,)); groups = L["ep"]
    maps = sorted(set(L["map"].tolist())); held = maps[1::3]; test_map = np.flatnonzero(np.isin(L["map"], held))
    res["sondes"] = {"n": int(len(idx)), "cartes": {mp: int((L["map"] == mp).sum()) for mp in maps}, "cartes_tenues_a_l_ecart": held, "positifs_dead_within_20": int(L["dead_within_20"].sum()), "resultats": {}}
    A, G = acts_batch(m, D, idx); Ar, Gr = acts_batch(mr, D, idx, sites=("L1", "final"))
    feats = {"brut_entrees": DA.raw_features(D, idx)}
    for s in A: feats[f"self_{s}"] = A[s]
    feats["grille_moy_L1"] = G["L1"]; feats["non_entraine_self_final"] = Ar["final"]; feats["non_entraine_self_L1"] = Ar["L1"]
    for lab, kind in (("dead_within_20", "bin"), ("threat", "reg")):
        y = L[lab]; first = {"brut_entrees": feats["brut_entrees"]}; rest = {k: v for k, v in feats.items() if k != "brut_entrees"}
        res["sondes"]["resultats"][lab] = {"split_episodes": PR.probe_suite({**first, **rest}, y, groups, kind, seed=0, n_perm=10),
                                           "split_cartes": PR.probe_suite({**first, **rest}, y, groups, kind, seed=0, test_idx=test_map, n_perm=10)}
    res["sondes"]["note"] = "decodable != utilise par la politique ; dead_within_20 est une issue FUTURE (cible de sonde seulement) ; threat est une ENTREE (controle positif : l'entree brute doit la decoder)"
    # ---------------- lentille jacobienne
    eps = np.unique(D["ep"][keep]); jidx = []
    for e in rng.permutation(eps):
        cand = keep[D["ep"][keep] == e]; jidx += rng.choice(cand, min(len(cand), a.per_ep), replace=False).tolist()
        if len(jidx) >= a.n_lens: break
    jidx = np.sort(np.array(jidx[: a.n_lens])); Lj = DA.labels(D, jidx); oj = DA.batch(D, jidx)
    t0 = time.time(); col = JL.collect(m, oj, layers=(-1, 0, 1, 2, 3), roles=("self", "grid_shift")); res_t = round(time.time() - t0, 1)
    nr = min(a.n_lens_random, len(jidx)); colr = JL.collect(mr, {k: v[:nr] for k, v in oj.items()}, layers=(1, 2), roles=("self",))
    fd = JL.finite_difference_check(m, {k: v[:4] for k, v in oj.items()}, layers=(-1, 1, 3), n_dirs=3)
    lens = {"n_etats": int(len(jidx)), "n_episodes": int(len(np.unique(Lj["ep"]))), "duree_calcul_s": res_t, "differences_finies": fd, "sorties": JL.OUT_NAMES, "par_couche": {}}
    leg = col["legal"]; z = col["z"]; trm = np.isin(Lj["map"], maps[0::3] + maps[2::3]); tem = ~trm
    lens["split_cartes"] = {"train": sorted(set(Lj["map"][trm].tolist())), "test": sorted(set(Lj["map"][tem].tolist())), "n_train": int(trm.sum()), "n_test": int(tem.sum())}
    fam = {"attaque": [f"lo_{n}" for n in ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT")], "construction": [f"lo_BUILD_{k}" for k in S.BUILD_KINDS] + ["lo_UPGRADE"],
           "diplomatie": [f"lo_{n}" for n in ("ALLY_REQUEST", "ALLY_EXTEND", "TARGET_PLAYER", "EMBARGO_ON", "DONATE_TROOPS", "EMOJI")], "valeur": ["value"]}
    oi = {n: k for k, n in enumerate(JL.OUT_NAMES)}
    for l in (-1, 0, 1, 2, 3):
        e = {}
        for role in ("self", "grid_shift"):
            J = col["J"][(l, role)]; Jm, n = JL.mean_jac(J, leg); sh, cross = JL.split_half(J, leg)
            ok = n >= 10
            e[role] = {"split_half_cos_moy": float(np.nanmean(sh[ok])) if ok.any() else None, "split_half_cos_par_sortie": {JL.OUT_NAMES[k]: (float(sh[k]) if np.isfinite(sh[k]) else None) for k in np.flatnonzero(ok)},
                       "controle_cos_entre_sorties_differentes": cross, "support_par_sortie": {JL.OUT_NAMES[k]: int(n[k]) for k in range(JL.NO)}}
        # fidelite de la lentille (role self) : J moyen estime sur cartes train, evalue sur cartes test
        J = col["J"][(l, "self")]; Jm_tr, ntr = JL.mean_jac(J[trm], leg[trm]); hs = col["hself"][l]; mu = hs[trm].mean(0); zbar = np.array([z[trm][leg[trm][:, k], k].mean() if leg[trm][:, k].any() else 0 for k in range(JL.NO)])
        pred = (hs[tem] - mu) @ Jm_tr.T; act = z[tem] - zbar; loc = np.einsum("nod,nd->no", J[tem], hs[tem] - mu)
        rr = np.random.default_rng(1); Jrand = rr.normal(size=Jm_tr.shape); Jrand *= (np.linalg.norm(Jm_tr, axis=1) / np.maximum(1e-12, np.linalg.norm(Jrand, axis=1)))[:, None]; prand = (hs[tem] - mu) @ Jrand.T
        with torch.no_grad(): zdir = JL.z_from_ctx(m, m.out_norm(torch.from_numpy(hs[tem]))).numpy()
        fid = {}
        for name in ["value", "lo_ATTACK_NEUTRAL", "lo_ATTACK_PLAYER", "lo_BOAT", "lo_BUILD_City", "lo_BUILD_Port", "lo_ALLY_REQUEST"]:
            k = oi[name]; msk = leg[tem][:, k]
            if msk.sum() < 15: fid[name] = {"n": int(msk.sum()), "note": "support insuffisant"}; continue
            fid[name] = {"n": int(msk.sum()), "r_lentille_J_moyen": JL.pearson(pred[msk, k], act[msk, k]), "r_J_local": JL.pearson(loc[msk, k], act[msk, k]),
                         "r_J_aleatoire_meme_norme": JL.pearson(prand[msk, k], act[msk, k]), "r_lentille_directe_tetes": JL.pearson(zdir[msk, k], z[tem][msk, k])}
        e["fidelite_cartes_test"] = fid
        # sous-espace partage (lignes normalisees, top-4 sur cartes train, capture sur cartes test)
        Jm_te, nte = JL.mean_jac(J[tem], leg[tem]); rows = (ntr >= 10) & (nte >= 10)
        U = Jm_tr[rows] / np.maximum(1e-12, np.linalg.norm(Jm_tr[rows], axis=1, keepdims=True)); sv = np.linalg.svd(U, full_matrices=False); Vk = sv[2][:4]
        Ut = Jm_te[rows] / np.maximum(1e-12, np.linalg.norm(Jm_te[rows], axis=1, keepdims=True)); capt = ((Ut @ Vk.T) ** 2).sum(1)
        names = [JL.OUT_NAMES[k] for k in np.flatnonzero(rows)]; s2 = sv[1] ** 2
        e["sous_espace"] = {"k": 4, "part_aleatoire_k_sur_d": 4 / J.shape[-1], "rang_effectif_participation": float(s2.sum() ** 2 / (s2 ** 2).sum()), "n_lignes": int(rows.sum()),
                            "capture_test_par_famille": {f: (float(np.mean([capt[names.index(x)] for x in xs if x in names])) if any(x in names for x in xs) else None) for f, xs in fam.items()},
                            "capture_test_moyenne": float(capt.mean())}
        if l in (1, 2):                                    # reseau NON entraine : meme calcul (pas de split de cartes : etats de la tete du corpus)
            Jr = colr["J"][(l, "self")]; Jrm, nrn = JL.mean_jac(Jr, colr["legal"]); rws = nrn >= 5
            Ur = Jrm[rws] / np.maximum(1e-12, np.linalg.norm(Jrm[rws], axis=1, keepdims=True)); svr = np.linalg.svd(Ur, full_matrices=False); s2r = svr[1] ** 2
            hr = nr // 2; Ja, na = JL.mean_jac(Jr[:hr], colr["legal"][:hr]); Jb, nb = JL.mean_jac(Jr[hr:], colr["legal"][hr:]); rw2 = (na >= 3) & (nb >= 3)
            Vr = np.linalg.svd(Ja[rw2] / np.maximum(1e-12, np.linalg.norm(Ja[rw2], axis=1, keepdims=True)), full_matrices=False)[2][:4]
            cr = ((Jb[rw2] / np.maximum(1e-12, np.linalg.norm(Jb[rw2], axis=1, keepdims=True)) @ Vr.T) ** 2).sum(1)
            e["sous_espace"]["reseau_non_entraine"] = {"n_etats": nr, "rang_effectif_participation": float(s2r.sum() ** 2 / (s2r ** 2).sum()), "capture_moitie2_par_top4_moitie1": float(cr.mean()), "note": "split par moitie d'etats, pas par cartes"}
            # ablation causale du sous-espace top-4 (jeton self, couche l) sur etats de cartes test, vs sous-espaces aleatoires
            Bk = torch.from_numpy(Vk).float(); mu_t = torch.from_numpy(mu).float(); te_idx = np.flatnonzero(tem)[:60]; site = f"L{l}"
            def effs(basis, model=m, idxs=te_idx, mu_=mu_t):
                kl, dv = [], []
                for j in idxs:
                    o1 = {kk: vv[j:j + 1] for kk, vv in oj.items()}
                    with torch.no_grad(): r0 = HD.run(model, o1)
                    r1 = P.measure(model, o1, edits={site: H.project_token(("self", 0), basis, mu_)})
                    kl.append(float(HD.kl_types(r0["lp_type"], r1["lp_type"])[0])); dv.append(abs(float(r1["value"][0] - r0["value"][0])))
                return np.array(kl), np.array(dv)
            def ratio_ci(x, y):
                rr2 = np.random.default_rng(0); bs = []
                for _ in range(1000):
                    ii = rr2.integers(0, len(x), len(x)); bs.append(x[ii].mean() / max(1e-12, y[ii].mean()))
                return {"ratio": float(x.mean() / max(1e-12, y.mean())), "ic95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}
            def abl_block(basis, model=m, idxs=te_idx, mu_=mu_t):
                klJ, dvJ = effs(basis, model, idxs, mu_); klR, dvR = [], []
                for sd in range(5):
                    a1, b1 = effs(P.random_basis(4, basis.shape[1], 500 + sd), model, idxs, mu_); klR.append(a1); dvR.append(b1)
                klR = np.mean(klR, 0); dvR = np.mean(dvR, 0)
                return {"n_etats": int(len(idxs)), "kl_types_J": float(klJ.mean()), "kl_types_aleatoire": float(klR.mean()), "ratio_kl": ratio_ci(klJ, klR),
                        "abs_dvaleur_J": float(dvJ.mean()), "abs_dvaleur_aleatoire": float(dvR.mean()), "ratio_valeur": ratio_ci(dvJ, dvR),
                        "note": "IC bootstrap par etats (plusieurs etats par episode : IC optimiste)"}
            e["ablation_sous_espace"] = abl_block(Bk)
            # ---- ANALYSES COMPLEMENTAIRES POST-HOC (NON pre-enregistrees ; ajoutees apres lecture de C1-C3 parce que ces criteres se sont reveles peu discriminants)
            # (a) toutes les sorties lo_t = logit_t - logit_STOP partagent -dlogit_STOP/dh : composante commune ARTEFACTUELLE. Lignes centrees par type (logit_t - moyenne des logits) : la retire.
            lo_rows = np.array([k for k in np.flatnonzero(rows) if JL.OUT_NAMES[k] != "value"])
            Ctr = Jm_tr[lo_rows] - Jm_tr[lo_rows].mean(0, keepdims=True); Cte = Jm_te[lo_rows] - Jm_te[lo_rows].mean(0, keepdims=True)
            nrm = lambda X: X / np.maximum(1e-12, np.linalg.norm(X, axis=1, keepdims=True))
            svc = np.linalg.svd(nrm(Ctr), full_matrices=False); Vc = svc[2][:4]; capc = ((nrm(Cte) @ Vc.T) ** 2).sum(1); s2c = svc[1] ** 2; namesc = [JL.OUT_NAMES[k] for k in lo_rows]
            e["post_hoc_logits_centres"] = {"rang_effectif_participation": float(s2c.sum() ** 2 / (s2c ** 2).sum()), "n_lignes": int(len(lo_rows)),
                                            "capture_test_par_famille": {f: (float(np.mean([capc[namesc.index(x)] for x in xs if x in namesc])) if any(x in namesc for x in xs) else None) for f, xs in fam.items() if f != "valeur"},
                                            "capture_test_moyenne": float(capc.mean()), "ablation_top4_centre": abl_block(torch.from_numpy(Vc).float())}
            # (b) meme ablation top-4 sur le reseau NON entraine (son propre J moyen) : si le ratio est comparable, C3 reflete l'architecture (goulot ctx -> tetes), pas l'apprentissage
            Vr_all = torch.from_numpy(np.linalg.svd(Ur, full_matrices=False)[2][:4]).float(); mu_r = torch.from_numpy(colr["hself"][l].mean(0)).float()
            e["post_hoc_ablation_non_entraine"] = abl_block(Vr_all, model=mr, idxs=np.arange(nr), mu_=mu_r)
        lens["par_couche"][str(l)] = e
    res["lentille"] = lens
    json.dump(jsonable(res), open(a.out, "w"), indent=1); print("ecrit", a.out)


# ================================================================== REPORT
def verdicts(raw, an, le):
    V = []
    c = an["contrastes"]["A_massive-B_weak"]; holm = an["contrastes"]["holm_principal"]
    for k, rej in zip(holm["metriques"], holm["rejet_holm_5pc"]):
        x = c[k]; V.append({"affirmation": f"Contraste A_massive - B_weak sur {k} (1er sous-pas S+1)", "moyenne": x.get("moyenne"), "ic95": x.get("ic95"), "signes(+,-)": [x["n_pos"], x["n_neg"]], "p": x["p_exact_bilateral"],
                          "rejet_H0_holm": bool(rej["rejet"]), "p_ajuste_holm": rej["p_ajuste"], "etiquette": "CAUSAL LOCAL (manipulation de l'etat de jeu, bras apparies ; effet sur la politique, pas sur la force)" if rej["rejet"] else "OBSERVE (non significatif : non concluant, pas une preuve d'absence)"})
    return V


def cmd_report(a):
    raws = [json.load(open(p)) for p in a.raw]; an, le = json.load(open(a.analyse)), json.load(open(a.lens)); raw = raws[0]
    rep = {"titre": "Pilote Neural Lab STR-071/072 — famille menace/reserve", "prereg": raw["prereg"], "provenance": raw["provenance"], "spec": raw["spec"], "spec_hash": raw["spec_hash"],
           "engine": {"lots": [{"extension": rr.get("extension"), "duree_s": rr["duree_s"], "obs_npz_sha256": rr["obs_npz_sha256"], "provenance": rr["provenance"]} for rr in raws],
                      "instances": [{k: v for k, v in r.items() if k not in ("arms", "reinjection")} for rr in raws for r in rr["instances"]]},
           "analyse": an, "lens_et_sondes": le, "verdicts_principaux": verdicts(raw, an, le)}
    json.dump(jsonable(rep), open(a.out, "w"), indent=1, ensure_ascii=False); print("ecrit", a.out)


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("engine"); e.add_argument("--ckpt", required=True); e.add_argument("--spec", default=F.DEFAULT_SPEC); e.add_argument("--out", required=True); e.add_argument("--n", type=int, default=0); e.add_argument("--fast", default=None)
    e.add_argument("--no-reinject", action="store_true", help="sans reinjection moteur (exploratoire en v1) : divise le cout par ~2 ; a declarer dans le rapport")
    e.add_argument("--start", type=int, default=0); e.add_argument("--n-total", type=int, default=0, help="extension de l'echantillon au-dela de spec.seeds.n (meme prefixe de graines), a declarer dans le rapport")
    n = sub.add_parser("analyse"); n.add_argument("--ckpt", required=True); n.add_argument("--raw", required=True, nargs="+"); n.add_argument("--out", required=True)
    l = sub.add_parser("lens"); l.add_argument("--ckpt", required=True); l.add_argument("--val", required=True); l.add_argument("--out", required=True)
    l.add_argument("--n-probe", type=int, default=3000); l.add_argument("--n-lens", type=int, default=240); l.add_argument("--per-ep", type=int, default=6); l.add_argument("--n-lens-random", type=int, default=60)
    r = sub.add_parser("report"); r.add_argument("--raw", nargs="+", required=True); r.add_argument("--analyse", required=True); r.add_argument("--lens", required=True); r.add_argument("--out", required=True)
    a = ap.parse_args(); {"engine": cmd_engine, "analyse": cmd_analyse, "lens": cmd_lens, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
