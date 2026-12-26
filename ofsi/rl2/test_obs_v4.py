"""Tests du profil d'observation v4 (OPT-IN) et du suivi des transports. Script simple PASS/FAIL (pas de pytest).
Usage : OFSI_FRACS=fine python ofsi/rl2/test_obs_v4.py [--ckpt runs/bc_v5_dagger3/ckpt_latest.pt] [--map Britannia --bots 20 --n 150] [--ref-root <arbre ofsi/ de reference>]
  (le script relance lui-meme des sous-processus OFSI_OBS=v3 / v4 ; OFSI_DAEMON est transmis tel quel ; 1 fil torch par processus)
Verifie :
  1. gardes d'architecture : checkpoint v3 refuse en v4 (message -> obs_v4.py warm), checkpoint v4 refuse en v3, arch v4 modifiee refusee, arch_from_state reconnait v4 ;
  2. demarrage a chaud v3 -> v4 : logits/valeur IDENTIQUES AU BIT a ceux du checkpoint v3 (sous-processus OFSI_OBS=v3) sur 64 etats de validation, entrees v4 aleatoires non nulles,
     inference ET chemin avec gradients ; vues g1x/boatx ouvertes (poids nuls) toujours identiques ; reg/loc/naval ouvertes -> sortie differente (la porte agit) ;
  3. stockage : pack/unpack (collect_v2) conserve les cles v4 ;
  4. partie reelle (moteur officiel), 3 voies : A = code courant v3 (le reseau decide, glouton) ; B = code de REFERENCE (--ref-root, defaut : archive git de la revision de base) en v3,
     actions rejouees ; C = code courant v4, checkpoint demarre a chaud depuis le meme v3 (fichier sauvegarde puis recharge), actions rejouees.
     A == B : observations (hash de tous les tableaux) et sorties du reseau identiques (identite v3 avant/apres) ; A == C : toutes les entrees v3 de l'observation identiques (grid[:4], banque hors
     colonnes enrichies), sorties identiques ; empreinte sha256 du snapshot COMPLET du moteur identique dans les 3 voies a chaque decision (views4 / boat_track ne changent pas le jeu) ;
  5. contenu v4 : formes, valeurs dans [0,1], canal onmap = zone de la grille v3, « moi » => « mon continent », jetons navals = unites reelles, candidats boat enrichis ;
  6. suivi des transports : issues dans {arrive, coule, annule, capture, autre}, coherence avec les compteurs du moteur (vus <= envoyes) ;
  7. micro-banc (indicatif, machine chargee) : cout de views4 + decodage + extension de l'observation, cout du reseau v3 vs v4."""
import sys, os, pathlib, json, subprocess, tempfile, hashlib, time, argparse
ROOT = pathlib.Path(__file__).resolve().parents[2]
PY = sys.executable
SCR = pathlib.Path(os.environ.get("OFSI_TEST_TMP") or tempfile.mkdtemp(prefix="obsv4_")); SCR.mkdir(parents=True, exist_ok=True)
DEF_CKPT = "runs/bc_v5_dagger3/ckpt_latest.pt"


def _env(profile, **kw):
    e = dict(os.environ); e.update({"OFSI_OBS": profile, "OFSI_FRACS": os.environ.get("OFSI_FRACS", "fine"), "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}); e.update({k: str(v) for k, v in kw.items()}); return e


def _ckpt_path(p):
    for c in (pathlib.Path(p), ROOT / p, pathlib.Path(os.environ.get("OFSI_MAIN_ROOT", "/nonexistent")) / p):
        if c.exists(): return str(c)
    raise SystemExit(f"checkpoint introuvable : {p}")


def _ohash(o):
    h = hashlib.sha256()
    for k in sorted(o): h.update(k.encode()); h.update(__import__("numpy").ascontiguousarray(o[k]).tobytes())
    return h.hexdigest()


# ============================================================== sous-commandes (executees dans des sous-processus)
def cmd_ref3(a):
    """v3 : sorties du checkpoint v3 sur les etats (inference et chemin avec gradients)."""
    import numpy as np, torch; torch.set_num_threads(1)
    from ofsi.rl2 import ckpt as C
    from ofsi.rl2.model import collate
    m = C.build_model(C.load(a.ckpt, "cpu")).eval(); Z = np.load(a.states, allow_pickle=True)
    o = {k: torch.from_numpy(Z[k]) for k in Z.files if not k.startswith("v4_")}
    torch.manual_seed(0)
    with torch.no_grad(): r1 = m.act(o, greedy=True)
    torch.manual_seed(0); r2 = m.act(o, greedy=True)
    torch.save({"inf": {k: v.detach() for k, v in r1.items()}, "grad": {k: v.detach() for k, v in r2.items()}}, a.out)


def cmd_lane(a):
    """Une partie reelle. --code-root : arbre dont on importe ofsi (reference ou courant). Enregistre par decision : hash d'observation, observation, sorties du reseau, actions, snaphash."""
    sys.path.insert(0, a.code_root)
    import numpy as np, torch, pickle; torch.set_num_threads(1)
    from ofsi.rl2 import space as S, ckpt as C
    from ofsi.rl2.model import collate
    from ofsi.rl2.env2 import Session
    m = C.build_model(C.load(a.ckpt, "cpu")).eval(); acts_in = pickle.load(open(a.actions, "rb")) if a.actions else None
    sess = Session(20, a.n + 50); recs = []; tobs = []
    try:
        obs = sess.start({"map": a.map, "bots": a.bots, "difficulty": "Medium"}, a.seed)
        for d in range(a.n):
            if obs is None: break
            with torch.no_grad(): out = m.act(collate([obs], "cpu"), greedy=True)
            mine = [(int(out["types"][0, k]), int(out["ptrs"][0, k]), int(out["params"][0, k])) for k in range(S.M_SUB)]
            mine = mine[:next((k for k, x in enumerate(mine) if x[0] == S.T["STOP"]), S.M_SUB)]
            acts = acts_in[d] if acts_in is not None else mine
            was = bool(sess.cur[0].get("spawnPhase")); r = sess.apply(acts)
            if was: sess.spawn_wait(); r = sess.last
            snap = sess.e.call("snaphash")["sha"]
            recs.append({"d": d, "hash": _ohash(obs), "obs": obs, "out": {k: v.numpy() for k, v in out.items()}, "acts": acts, "snap": snap, "tick": r.get("tick"), "cands": {k: (len(v) if isinstance(v, list) else None) for k, v in sess.cur[2].items()} if sess.cur else None,
                         "boat": sess.cur[2].get("boat") if sess.cur else None, "st_map": (sess.W, sess.H)})
            if r.get("winner") is not None or "self" not in r["state"]: break
            t0 = time.perf_counter(); obs = sess.observe(); tobs.append(time.perf_counter() - t0)
        nl = getattr(sess, "naval_log", None)
        pickle.dump({"recs": recs, "naval": nl, "obs_s": tobs, "v4": getattr(sess, "v4", None)}, open(a.out, "wb"))
    finally: sess.close()


def cmd_bench(a):
    """Micro-banc (indicatif) : views4 seul, decodage + extension d'observation, et reseau v3 (portes fermees) vs v4 (portes ouvertes), batch 1 et 64."""
    import numpy as np, torch; torch.set_num_threads(1)
    from ofsi.rl2 import space as S, env2 as E2
    from ofsi.rl2.env2 import Session
    from ofsi.rl2.teacher_v5 import TeacherV5
    from ofsi.rl2.model import PolicyV2, collate
    res = {}
    for mp, bots in (("World", 100), ("Britannia", 20)):
        sess = Session(20, 200); obs = sess.start({"map": mp, "bots": bots, "difficulty": "Medium"}, "v4bench" + mp); te = TeacherV5(seed=1)
        try:
            for d in range(a.n):
                if obs is None: break
                st, costs, cands = sess.cur; was = bool(st.get("spawnPhase")); sess.apply(te.act(obs, st, costs, cands))
                if was: sess.spawn_wait()
                obs = sess.observe()
            tv, td, tb, tg = [], [], [], []
            st, costs, cands = sess.cur
            for _ in range(15):
                t0 = time.perf_counter(); raw = sess.e.views4(loc=None); t1 = time.perf_counter(); v = E2.decode_views4(raw); t2 = time.perf_counter()
                ctx = {"land_total": sess.land_total, "n_start": sess.n_start, "grid": sess.grid, "v4": v}; S.build_obs(st, costs, cands, ctx); t3 = time.perf_counter()
                g = sess.e.grid2(); t4 = time.perf_counter(); tv.append(t1 - t0); td.append(t2 - t1); tb.append(t3 - t2); tg.append(t4 - t3)
            med = lambda x: round(1000 * float(np.median(x)), 2)
            res[mp] = {"ms_views4_aller_retour": med(tv), "ms_decodage": med(td), "ms_build_obs_v4": med(tb), "ms_grid2_v3_aller_retour": med(tg), "tuiles": st["self"]["tiles"], "naval_total": raw.get("navalTotal")}
        finally: sess.close()
    torch.manual_seed(0); m = PolicyV2().eval(); o = collate([obs] * 64, "cpu"); o1 = collate([obs], "cpu")
    for name, gates in (("portes_fermees(=v3)", dict(g1x=False, reg=False, loc=False, naval=False, boatx=False)), ("portes_ouvertes(v4)", dict(g1x=True, reg=True, loc=True, naval=True, boatx=True))):
        m.set_views(**gates)
        for bn, oo in (("b1", o1), ("b64", o)):
            with torch.no_grad():
                m.act(oo); t0 = time.perf_counter()
                for _ in range(5): m.act(oo)
            res[f"reseau_{name}_{bn}_ms"] = round(1000 * (time.perf_counter() - t0) / 5, 1)
    res["parametres_v4"] = sum(p.numel() for p in m.parameters())
    json.dump(res, open(a.out, "w"), indent=1)


# ============================================================== orchestration
ok = []
def check(n, c, extra=""): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (("  " + extra) if extra else ""), flush=True)


def run(args, profile, **kw):
    r = subprocess.run([PY, __file__] + args, cwd=ROOT, env=_env(profile, **kw), capture_output=True, text=True)
    if r.returncode != 0: print(r.stdout[-3000:], r.stderr[-3000:], flush=True)
    return r


def ref_root(a):
    if a.ref_root: return a.ref_root
    d = SCR / "ref_root"
    if not (d / "ofsi").exists():
        d.mkdir(parents=True, exist_ok=True); tar = subprocess.check_output(["git", "archive", a.ref_rev, "ofsi"], cwd=ROOT); subprocess.run(["tar", "-x", "-C", str(d)], input=tar, check=True)
        for n in ("vendor", "tools"):                       # le client localise le moteur et node relativement a la racine du code
            src = (ROOT / n).resolve()
            if src.exists() and not (d / n).exists(): os.symlink(src, d / n)
    return str(d)


def main_tests(a):
    import numpy as np, torch, glob, pickle; torch.set_num_threads(1)
    os.environ["OFSI_OBS"] = "v4"
    sys.path.insert(0, str(ROOT))
    from ofsi.rl2 import space as S, ckpt as C
    from ofsi.rl2.model import PolicyV2, collate, v4_arch
    from ofsi.rl2 import obs_v4
    assert S.V4
    ck = _ckpt_path(a.ckpt); pl3 = C.load(ck, "cpu"); print(f"checkpoint v3 : {ck} sha256 {C.sha(ck)[:12]} arch {pl3.get('arch')}", flush=True)
    # ---- 1. gardes d'architecture
    try: C.build_model(pl3); check("checkpoint v3 refuse en v4", False)
    except AssertionError as e: check("checkpoint v3 refuse en v4 (message explicite)", "obs_v4.py warm" in str(e), str(e)[:110])
    m4 = obs_v4.warm_start(pl3); warm = str(SCR / "warm_v4.pt"); C.save(warm, {"model": m4.state_dict(), "arch": m4.arch, "update": 0}, keep=0)
    r = run(["-c-load", warm], "v3")
    check("checkpoint v4 refuse en v3 (sous-processus OFSI_OBS=v3)", r.returncode == 0 and "REFUS" in r.stdout and "OFSI_OBS=v4" in r.stdout, r.stdout.strip()[-120:])
    bad = dict(m4.arch); bad["grid_ch"] = bad["grid_ch"] + 1
    try: PolicyV2(**bad); check("arch v4 modifiee (grid_ch) refusee", False)
    except AssertionError: check("arch v4 modifiee (grid_ch) refusee", True)
    a2 = C.arch_from_state(m4.state_dict()); check("arch_from_state reconnait un etat v4 sans `arch`", a2.get("obs") == "v4" and a2["grid_ch"] == S.G1C and a2["n_naval"] == S.N_NAV, str({k: a2[k] for k in ("obs", "grid_ch", "nv", "n_naval", "fn")}))
    m4b = C.build_model(C.load(warm)); check("checkpoint v4 recharge (build_model) avec portes et arch conservees", m4b.arch == m4.arch and torch.equal(m4b.v4_gate, m4.v4_gate), str(m4b.v4_open()))
    # ---- 2. identite du demarrage a chaud sur etats de validation
    shard = sorted(glob.glob(str(pathlib.Path(_ckpt_path("data/val_common_v3")) / "shard_*.npz")))[0]; D = np.load(shard); idx = np.sort(np.random.default_rng(0).choice(len(D["self"]), 64, replace=False))
    st = {k: D[k][idx].astype(np.float32) for k in ("self", "players", "units", "atts", "bank", "grid")}
    for k, n in (("pmask", S.N_PLAYERS), ("umask", S.N_UNITS), ("amask", S.N_ATT), ("bmask", S.NB), ("type_mask", S.NT)): st[k] = np.unpackbits(D[k][idx], axis=1)[:, :n].astype(bool)
    st["ptr_mask"] = np.unpackbits(D["ptr_mask"][idx], axis=1)[:, :S.NT * S.NB].reshape(len(idx), S.NT, S.NB).astype(bool)
    check("etats v3 : colonnes BOATX de la banque `boat` toujours nulles en v3", float(np.abs(st["bank"][:, S.OFF["boat"][0]:S.OFF["boat"][0] + 24, S.BOATX_OFF:S.BOATX_OFF + S.BOATX]).max()) == 0.0)
    rng = np.random.default_rng(1); B = len(idx)
    v4x = {"v4_g1x": rng.random((B, S.NV, 32, 32), np.float32), "grid_reg": rng.random((B, S.NV, 32, 32), np.float32), "grid_loc": rng.random((B, S.NV, 32, 32), np.float32), "naval": rng.random((B, S.N_NAV, S.FN), np.float32),
           "nmask": rng.random((B, S.N_NAV)) < 0.5, "v4_boatx": rng.random((B, 24, S.BOATX), np.float32)}
    sf = str(SCR / "states.npz"); np.savez(sf, **st, **{k: v for k, v in v4x.items() if k.startswith("v4_")}); rf = str(SCR / "ref3.pt")
    r = run(["ref3", "--ckpt", ck, "--states", sf, "--out", rf], "v3"); ref = torch.load(rf, weights_only=False)
    o4 = {k: torch.from_numpy(v) for k, v in st.items()}; o4["grid"] = torch.cat([o4["grid"], torch.from_numpy(v4x["v4_g1x"])], 1)
    for k in ("grid_reg", "grid_loc", "naval", "nmask"): o4[k] = torch.from_numpy(v4x[k])
    bk = o4["bank"].clone(); a0 = S.OFF["boat"][0]; bk[:, a0:a0 + 24, S.BOATX_OFF:S.BOATX_OFF + S.BOATX] = torch.from_numpy(v4x["v4_boatx"]); o4["bank"] = bk
    KEYS = ("types", "ptrs", "params", "logp", "value", "type_probs0", "param_logits", "ptr_scores", "entropy")
    def same(outs, refd): return all(torch.equal(outs[k].detach(), refd[k]) for k in KEYS)
    def outs(m, grad):
        torch.manual_seed(0)
        if grad: return m.act(o4, greedy=True)
        with torch.no_grad(): return m.act(o4, greedy=True)
    m4.eval(); print("   portes apres demarrage a chaud :", m4.v4_open(), flush=True)
    check("demarrage a chaud (g1x/boatx ouvertes a poids nuls, reg/loc/naval fermees) : sorties IDENTIQUES AU BIT a v3, inference", same(outs(m4, False), ref["inf"]))
    check("idem, chemin avec gradients (apprentissage)", same(outs(m4, True), ref["grad"]))
    m4.set_views(g1x=False, boatx=False); check("toutes portes fermees : identique au bit", same(outs(m4, False), ref["inf"]))
    m4.set_views(g1x=True, boatx=True, reg=True, loc=True, naval=True); r_open = outs(m4, False)
    dv = float((r_open["value"] - ref["inf"]["value"]).abs().max()); check("vues reg/loc/naval ouvertes : la sortie CHANGE (les portes agissent)", dv > 0, f"max |dvaleur| = {dv:.3g}")
    lg = r_open["logp"]; check("vues ouvertes : sorties finies", bool(torch.isfinite(lg).all() and torch.isfinite(r_open["value"]).all()))
    # ---- 3. stockage
    from ofsi.rl2 import collect_v2 as CV
    one = {k: (v[0].numpy() if hasattr(v, "numpy") else v[0]) for k, v in o4.items()}; one["type_mask"] = st["type_mask"][0]; one["ptr_mask"] = st["ptr_mask"][0]
    pk = CV.pack(one); shardd = {k: np.stack([pk[k]]) for k in pk}; up = CV.unpack(shardd, 0)
    check("pack/unpack (collect_v2) conserve grid elargie, vues, jetons navals, nmask", all(k in up for k in ("grid_reg", "grid_loc", "naval", "nmask")) and up["grid"].shape == (S.G1C, 32, 32) and np.array_equal(up["nmask"], one["nmask"]))
    # ---- 4. trois voies sur une partie reelle
    lane = lambda prof, root, out, ck_, acts=None, **kw: run(["lane", "--code-root", root, "--ckpt", ck_, "--map", a.map, "--bots", str(a.bots), "--seed", a.seed, "--n", str(a.n), "--out", out] + (["--actions", acts] if acts else []), prof, **kw)
    fa, fb, fc = (str(SCR / f"lane_{x}.pkl") for x in "abc")
    t0 = time.time(); r = lane("v3", str(ROOT), fa, ck); A = pickle.load(open(fa, "rb")); acts = str(SCR / "acts.pkl"); pickle.dump([x["acts"] for x in A["recs"]], open(acts, "wb"))
    print(f"   voie A : {len(A['recs'])} decisions, {time.time() - t0:.0f} s", flush=True)
    r = lane("v3", ref_root(a), fb, ck, acts); Bl = pickle.load(open(fb, "rb"))
    r = lane("v4", str(ROOT), fc, warm, acts); Cl = pickle.load(open(fc, "rb"))
    n = min(len(A["recs"]), len(Bl["recs"]), len(Cl["recs"]))
    check(f"voies A/B/C : meme nombre de decisions ({len(A['recs'])}, {len(Bl['recs'])}, {len(Cl['recs'])})", len(A["recs"]) == len(Bl["recs"]) == len(Cl["recs"]) and n > 10)
    check("A == B (code de reference) : observations v3 identiques au bit (hash de tous les tableaux)", all(A["recs"][i]["hash"] == Bl["recs"][i]["hash"] for i in range(n)))
    check("A == B : sorties du reseau identiques au bit", all(all(np.array_equal(A["recs"][i]["out"][k], Bl["recs"][i]["out"][k]) for k in KEYS) for i in range(n)))
    check("A == B == C : empreinte du snapshot COMPLET du moteur identique a chaque decision (views4/boat_track en lecture seule)", all(A["recs"][i]["snap"] == Bl["recs"][i]["snap"] == Cl["recs"][i]["snap"] for i in range(n)))
    def v3part(o):
        q = {k: o[k] for k in ("self", "players", "pmask", "units", "umask", "atts", "amask", "bmask", "type_mask", "ptr_mask")}; q["grid"] = o["grid"][:4]
        b = o["bank"].copy(); b[a0:a0 + 24, S.BOATX_OFF:S.BOATX_OFF + S.BOATX] = 0; q["bank"] = b; return q
    eq = [all(np.array_equal(v3part(Cl["recs"][i]["obs"])[k], A["recs"][i]["obs"][k]) for k in v3part(Cl["recs"][i]["obs"])) for i in range(n)]
    check("A == C : toutes les entrees v3 de l'observation v4 identiques (grid[:4], banque hors colonnes enrichies, masques...)", all(eq), f"{sum(eq)}/{n}")
    check("A == C : sorties du checkpoint demarre a chaud (recharge depuis le disque) identiques au bit sur observations v4 REELLES", all(all(np.array_equal(A["recs"][i]["out"][k], Cl["recs"][i]["out"][k]) for k in KEYS) for i in range(n)))
    # ---- 5. contenu v4
    O = [x["obs"] for x in Cl["recs"] if x["obs"]["naval"] is not None]; post = [o for o in O if o["grid"][4:].any()]
    check(f"formes v4 : grid {O[-1]['grid'].shape}, grid_reg {O[-1]['grid_reg'].shape}, grid_loc {O[-1]['grid_loc'].shape}, naval {O[-1]['naval'].shape}",
          O[-1]["grid"].shape == (S.G1C, 32, 32) and O[-1]["grid_reg"].shape == (S.NV, 32, 32) and O[-1]["grid_loc"].shape == (S.NV, 32, 32) and O[-1]["naval"].shape == (S.N_NAV, S.FN) and O[-1]["nmask"].shape == (S.N_NAV,))
    rngok = all(0 <= float(o[k].min()) and float(o[k].max()) <= 1.0 for o in post for k in ("grid_reg", "grid_loc")) and all(float(o["grid"][4:].max()) <= 1.0 for o in post)
    check(f"valeurs des vues dans [0, 1] ({len(post)} observations hors apparition)", len(post) > 5 and rngok)
    o = post[-1]; on = o["grid"][4]; W, H = Cl["recs"][-1]["st_map"]; blk = -(-max(W, H) // 32); gh, gw = -(-H // blk), -(-W // blk)
    region = np.zeros_like(on, bool); region[:gh, :gw] = True; inner = np.zeros_like(on, bool); inner[:H // blk, :W // blk] = True      # cellules de bord : partiellement hors carte (fraction < 1)
    check("canal onmap (V1) : 1 sur les cellules entierement dans la carte, > 0 sur la zone de la grille v3, 0 dans le remplissage",
          bool(np.all(on[inner] == 1.0) and np.all(on[region] > 0) and np.all(on[~region] == 0.0)), f"zone {gh}x{gw} cellules, carte {W}x{H}, blk {blk}, min bord {float(on[region].min()):.2f}")
    c = {n_: i for i, n_ in enumerate(S.V4_CH)}
    mm = all(np.all(v[c["my_landmass"]] + 1e-6 >= v[c["mine"]]) for o in post for v in (o["grid"][4:], o["grid_reg"], o["grid_loc"]))
    check("coherence : part « mon continent » >= part « a moi » dans chaque cellule (3 vues)", mm)
    check("V2 regionale : mon territoire present dans la vue", all(o["grid_reg"][c["mine"]].sum() > 0 for o in post))
    nv = [o for o in post if o["nmask"].any()]
    check(f"jetons navals : presents dans {len(nv)}/{len(post)} observations, type et relation one-hot, positions dans la carte",
          len(nv) > 0 and all(np.all(o["naval"][o["nmask"]][:, :4].sum(1) == 1) and np.all(o["naval"][o["nmask"]][:, 4:7].sum(1) == 1) and np.all((o["naval"][o["nmask"]][:, 7:9] >= 0) & (o["naval"][o["nmask"]][:, 7:9] <= 1)) for o in nv))
    bx = [(x["obs"]["bank"][a0:a0 + 24], x["obs"]["bmask"][a0:a0 + 24]) for x in Cl["recs"] if x["obs"]["bmask"][a0:a0 + 24].any()]
    check(f"candidats boat enrichis : colonne « present » = 1 pour chaque candidat ({len(bx)} observations avec candidats)", len(bx) > 0 and all(np.all(b[m_, S.BOATX_OFF + S.BOATX - 1] == 1.0) and np.all(b[~m_, S.BOATX_OFF:S.BOATX_OFF + S.BOATX] == 0) for b, m_ in bx))
    # ---- 6. suivi des transports (voie C : actif par defaut en v4)
    nl = Cl["naval"]; issues = {d["issue"] for d in nl["done"]}
    summ = obs_v4.naval_summary(nl)
    check("suivi des transports : issues dans {arrive, coule, annule, capture, autre}", issues <= {"arrive", "coule", "annule", "capture", "autre"}, json.dumps({k: summ[k] for k in ("vus", "termines", "actifs_fin", "issues", "moteur_trans", "non_vus_estimes", "departs_danger")}))
    et = nl.get("engine_trans")
    check("suivi des transports : vus <= envoyes selon le moteur, termines <= vus", (et is None and len(nl["started"]) == 0) or (et is not None and len(nl["started"]) <= et[0] and len(nl["done"]) <= len(nl["started"])))
    if not nl["started"]: print("   NB : aucun transport lance dans cette partie (suivi non exerce ; relancer avec --naval-game)", flush=True)
    # ---- 7. micro-banc
    if a.bench:
        bf = str(SCR / "bench.json"); r = run(["bench", "--n", str(a.bench), "--out", bf], "v4")
        if r.returncode == 0: print("   MICRO-BANC (indicatif, machine chargee par une collecte, nice 19) :", open(bf).read(), flush=True)
        check("micro-banc execute", r.returncode == 0)
    print(f"{sum(ok)}/{len(ok)} PASS  (fichiers : {SCR})"); return all(ok)


def naval_game(a):
    """Partie du professeur v5 en v4 sur une carte a iles : exerce le suivi des transports (issues), lecture seule."""
    sys.path.insert(0, str(ROOT))
    from ofsi.rl2.env2 import Session
    from ofsi.rl2.teacher_v5 import TeacherV5
    from ofsi.rl2.obs_v4 import naval_summary
    from ofsi.rl2 import space as S
    sess = Session(20, a.n + 50); obs = sess.start({"map": a.map, "bots": a.bots, "difficulty": "Medium"}, a.seed); te = TeacherV5(seed=1); cancelled = 0
    try:
        for d in range(a.n):
            if obs is None: break
            st, costs, cands = sess.cur; was = bool(st.get("spawnPhase")); acts = te.act(obs, st, costs, cands)
            o0 = S.OFF["myboat"][0]
            if cancelled < a.cancel and not was and obs["ptr_mask"][S.T["CANCEL_BOAT"], o0] and len(sess.naval_log["started"]) > cancelled:   # --cancel N : annule le 1er transport actif (ordre de jeu normal) pour exercer l'issue « annule »
                acts = [(S.T["CANCEL_BOAT"], o0, None)] + [x for x in acts if x[0] != S.T["CANCEL_BOAT"]]; cancelled += 1
            r = sess.apply(acts)
            if was: sess.spawn_wait(); r = sess.last
            if r.get("winner") is not None or "self" not in r["state"]: break
            obs = sess.observe()
        s = naval_summary(sess.naval_log); print(json.dumps({k: v for k, v in s.items() if k != "transports"}), flush=True); print(json.dumps(s["transports"][:6]), flush=True)
        ok_ = s["issues"] and set(s["issues"]) <= {"arrive", "coule", "annule", "capture", "autre"} and s["vus"] <= (s["moteur_trans"] or {}).get("envoyes", 0)
        print(("PASS" if ok_ else "FAIL") + " suivi des transports exerce sur une partie du professeur v5 (issues valides, vus <= envoyes)"); return bool(ok_)
    finally: sess.close()


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "-c-load":               # sous-processus : charger un checkpoint et dire s'il est refuse
        sys.path.insert(0, str(ROOT)); from ofsi.rl2 import ckpt as C
        try: C.build_model(C.load(sys.argv[2])); print("CHARGE")
        except AssertionError as e: print("REFUS", str(e)[:200])
        sys.exit(0)
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", nargs="?", default="all", choices=["all", "ref3", "lane", "bench", "naval"])
    ap.add_argument("--ckpt", default=DEF_CKPT); ap.add_argument("--states"); ap.add_argument("--out"); ap.add_argument("--code-root", default=str(ROOT)); ap.add_argument("--actions")
    ap.add_argument("--map", default="Britannia"); ap.add_argument("--bots", type=int, default=20); ap.add_argument("--seed", default="obsv4a"); ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--cancel", type=int, default=0, help="naval : nombre de transports a annuler (exerce l'issue « annule »)"); ap.add_argument("--ref-root", default=None); ap.add_argument("--ref-rev", default="1f4f004"); ap.add_argument("--bench", type=int, default=0, help="micro-banc : nombre de decisions du professeur avant mesure (0 = pas de banc)")
    a = ap.parse_args()
    if a.cmd == "ref3": sys.path.insert(0, str(ROOT)); cmd_ref3(a)
    elif a.cmd == "lane": cmd_lane(a)
    elif a.cmd == "bench": sys.path.insert(0, str(ROOT)); cmd_bench(a)
    elif a.cmd == "naval": sys.exit(0 if naval_game(a) else 1)
    else: sys.exit(0 if main_tests(a) else 1)
