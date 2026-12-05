"""Tests de l'escorte navale EXPRIMABLE (OFSI_OBS=v4 + OFSI_ESCORT=1) et du suivi des transports (issue « coule »). Script simple PASS/FAIL (pas de pytest).
Usage : OFSI_FRACS=fine python ofsi/rl2/test_escort.py [all|ident|ckpt|game|naval] [--map Britannia --bots 20 --n 80] [--ref-rev f4df795]
  (relance lui-meme des sous-processus OFSI_OBS=v3 / v4 / v4+escorte ; 1 fil torch par processus ; OFSI_FAST herite, defaut de l'adaptateur)
Verifie :
  ident : identite BIT A BIT avant/apres sur une partie reelle, 5 voies, memes actions : A3 = code courant v3 (le reseau v3 decide), B3 = code + adaptateur de REFERENCE (--ref-rev) v3,
          A4 / B4 = courant / reference en v4 sans escorte (checkpoint v4 demarre a chaud), E = courant v4 + escorte (checkpoint escorte demarre a chaud depuis le v4) :
          A3 == B3 et A4 == B4 : observations, masques, intents decodes, sorties du reseau ; E : parties v4 de l'observation == A4, sorties du reseau sur les anciens types == A4 ;
          empreinte du snapshot COMPLET du moteur identique dans les 5 voies a chaque decision (les requetes d'escorte sont en lecture seule).
  ckpt  : gardes d'architecture (v3 / v4 sans escorte / escorte refuses dans les mauvais processus), arch_from_state, demarrage a chaud v3 -> v4+escorte et v4 -> v4+escorte :
          sorties identiques au bit (type ajoute FERME) y compris quand MOVE_WARSHIPS_N est LEGAL ; type ouvert (biais 0) -> sorties changees ; pack/unpack.
  game  : partie reelle en v4+escorte (FourIslands compacte, overrides de TEST infiniteGold/instantBuild comme audit_actions.py), pilote aleatoire parmi les actions LEGALES (biais naval) :
          0 echec de decodage ; chaque MOVE_WARSHIPS_N verifie EXACTEMENT dans le moteur (tuile de patrouille des navires choisis = destination, autres inchanges) ;
          action_ledger et trace (eval_big._trace_record) journalisent MOVE_WARSHIPS_N.
  naval : Scenario Forge famille naval_instrumentation (ofsi/rl2/neural_lab/forge_naval.py) : bras seul -> « coule » par l'adversaire (destructeur verifie) ; sans_danger -> « arrive » ;
          escorte -> MOVE_WARSHIPS_N verifie, issue consignee (non presumee) ; coherence avec les compteurs du moteur ; fidelite du snapshot."""
import sys, os, pathlib, json, subprocess, tempfile, hashlib, time, argparse, pickle
ROOT = pathlib.Path(__file__).resolve().parents[2]
PY = sys.executable
SCR = pathlib.Path(os.environ.get("OFSI_TEST_TMP") or tempfile.mkdtemp(prefix="escort_")); SCR.mkdir(parents=True, exist_ok=True)
DEF_CKPT = "runs/bc_v5_dagger3/ckpt_latest.pt"
KEYS = ("types", "ptrs", "params", "logp", "value", "type_probs0", "param_logits", "ptr_scores", "entropy")


def _env(profile, escort=False, **kw):
    e = dict(os.environ); e.update({"OFSI_OBS": profile, "OFSI_FRACS": os.environ.get("OFSI_FRACS", "fine"), "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
    e.pop("OFSI_ESCORT", None); e.pop("OFSI_DAEMON", None)
    if escort: e["OFSI_ESCORT"] = "1"
    e.update({k: str(v) for k, v in kw.items()}); return e


def _path(p):
    for c in (pathlib.Path(p), ROOT / p, pathlib.Path(os.environ.get("OFSI_MAIN_ROOT", "/home/user/openfront-super-intelligence")) / p):
        if c.exists(): return str(c)
    raise SystemExit(f"introuvable : {p}")


def _ohash(o):
    import numpy as np
    h = hashlib.sha256()
    for k in sorted(o): h.update(k.encode()); h.update(np.ascontiguousarray(o[k]).tobytes())
    return h.hexdigest()


ok = []
def check(n, c, extra=""): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n + (("  " + extra) if extra else ""), flush=True)


def run(args, profile, escort=False, **kw):
    r = subprocess.run([PY, __file__] + args, cwd=ROOT, env=_env(profile, escort, **kw), capture_output=True, text=True)
    if r.returncode != 0: print(r.stdout[-3000:], r.stderr[-3000:], flush=True)
    return r


# ============================================================== sous-commandes (sous-processus)
def cmd_lane(a):
    """Une partie reelle avec le code de --code-root. Par decision : hash et contenu de l'observation, sorties du reseau (glouton), actions, intents decodes, snaphash."""
    sys.path.insert(0, a.code_root)
    import numpy as np, torch; torch.set_num_threads(1)
    from ofsi.rl2 import space as S, ckpt as C
    from ofsi.rl2.model import collate
    from ofsi.rl2.env2 import Session
    m = C.build_model(C.load(a.ckpt, "cpu")).eval(); acts_in = pickle.load(open(a.actions, "rb")) if a.actions else None
    sess = Session(20, a.n + 50); recs = []
    try:
        obs = sess.start({"map": a.map, "bots": a.bots, "difficulty": "Medium"}, a.seed)
        for d in range(a.n):
            if obs is None: break
            torch.manual_seed(0)
            with torch.no_grad(): out = m.act(collate([obs], "cpu"), greedy=True)
            mine = [(int(out["types"][0, k]), int(out["ptrs"][0, k]), int(out["params"][0, k])) for k in range(S.M_SUB)]
            mine = mine[:next((k for k, x in enumerate(mine) if x[0] == S.T["STOP"]), S.M_SUB)]
            acts = acts_in[d] if acts_in is not None else mine
            st, costs, cands = sess.cur; its = []
            for t, p, par in acts:
                try: its.append(S.decode(t, p, par, st, cands, st["units"]))
                except Exception as ex: its.append("ERR:" + type(ex).__name__)
            was = bool(st.get("spawnPhase")); r = sess.apply(acts)
            if was: sess.spawn_wait(); r = sess.last
            snap = sess.e.call("snaphash")["sha"]
            recs.append({"d": d, "hash": _ohash(obs), "obs": obs, "out": {k: v.numpy() for k, v in out.items()}, "acts": acts, "intents": its, "snap": snap, "esc": len(cands.get("warship_dst", [])) if isinstance(cands, dict) else 0})
            if r.get("winner") is not None or "self" not in r["state"]: break
            obs = sess.observe()
        pickle.dump({"recs": recs, "profile": S.OBS_PROFILE, "escort": bool(getattr(S, "ESCORT", False)), "NT": S.NT, "NB": S.NB}, open(a.out, "wb"))
    finally: sess.close()


def cmd_warm(a):
    """Demarrage a chaud (obs_v4.warm_start) de --ckpt vers --out dans le processus courant (profil v4, avec ou sans escorte)."""
    sys.path.insert(0, str(ROOT)); import torch; torch.manual_seed(0)
    from ofsi.rl2 import ckpt as C, obs_v4
    m = obs_v4.warm_start(C.load(a.ckpt, "cpu"), esc_bias=a.esc_bias); C.save(a.out, {"model": m.state_dict(), "arch": m.arch, "update": 0}, keep=0); print(json.dumps(m.arch))


def cmd_load(a):
    sys.path.insert(0, str(ROOT)); from ofsi.rl2 import ckpt as C
    try: C.build_model(C.load(a.ckpt)); print("CHARGE")
    except AssertionError as e: print("REFUS", str(e)[:240])


def cmd_ref_out(a):
    """Sorties d'un checkpoint (profil du processus) sur des etats sauvegardes, glouton et echantillonne (graine 0)."""
    sys.path.insert(0, str(ROOT))
    import numpy as np, torch; torch.set_num_threads(1)
    from ofsi.rl2 import ckpt as C
    m = C.build_model(C.load(a.ckpt, "cpu")).eval(); Z = np.load(a.states); o = {k: torch.from_numpy(Z[k]) for k in Z.files}
    res = {}
    for mode in ("greedy", "sample", "grad"):
        torch.manual_seed(0)
        if mode == "grad": r = m.act(o, greedy=False)
        else:
            with torch.no_grad(): r = m.act(o, greedy=(mode == "greedy"))
        res[mode] = {k: v.detach() for k, v in r.items()}
    torch.save(res, a.out)


# ============================================================== orchestration
def ref_root(a):
    d = SCR / f"ref_{a.ref_rev}"
    if not (d / "ofsi").exists():
        d.mkdir(parents=True, exist_ok=True); tar = subprocess.check_output(["git", "archive", a.ref_rev, "ofsi", "adapter"], cwd=ROOT); subprocess.run(["tar", "-x", "-C", str(d)], input=tar, check=True)
        for n in ("vendor", "tools"):
            src = (ROOT / n).resolve()
            if src.exists() and not (d / n).exists(): os.symlink(src, d / n)
    osi_ref = ROOT / "vendor/openfront-engine/osi_ref"          # adaptateur de REFERENCE (copie neuve a chaque appel), lance par OFSI_DAEMON=osi_ref/daemon.mts
    osi_ref.mkdir(parents=True, exist_ok=True)
    for f in (d / "adapter").glob("*.mts"): (osi_ref / f.name).write_bytes(f.read_bytes())
    return str(d)


def t_ident(a):
    import numpy as np
    sys.path.insert(0, str(ROOT))
    ck = _path(a.ckpt); rr = ref_root(a)
    w4, w4e = str(SCR / "w4.pt"), str(SCR / "w4e.pt")
    r = run(["warm", "--ckpt", ck, "--out", w4], "v4"); r2 = run(["warm", "--ckpt", w4, "--out", w4e], "v4", True)
    check("demarrages a chaud v3 -> v4 -> v4+escorte (sous-processus)", r.returncode == 0 and r2.returncode == 0 and '"escort"' in r2.stdout)
    lane = lambda prof, root, out, ck_, esc=False, acts=None, ref=False: run(["lane", "--code-root", root, "--ckpt", ck_, "--map", a.map, "--bots", str(a.bots), "--seed", a.seed, "--n", str(a.n), "--out", out] + (["--actions", acts] if acts else []), prof, esc, **({"OFSI_DAEMON": "osi_ref/daemon.mts", "TSX_TSCONFIG_PATH": str((ROOT / "vendor/openfront-engine/tsconfig.json").resolve())} if ref else {}))      # chemin REEL de la tsconfig (la racine de reference passe par un lien symbolique)
    F = {k: str(SCR / f"lane_{k}.pkl") for k in ("A3", "B3", "A4", "B4", "E")}
    t0 = time.time(); lane("v3", str(ROOT), F["A3"], ck); L = {"A3": pickle.load(open(F["A3"], "rb"))}; acts = str(SCR / "acts.pkl"); pickle.dump([x["acts"] for x in L["A3"]["recs"]], open(acts, "wb"))
    print(f"   voie A3 : {len(L['A3']['recs'])} decisions, {time.time() - t0:.0f} s", flush=True)
    lane("v3", rr, F["B3"], ck, acts=acts, ref=True); lane("v4", str(ROOT), F["A4"], w4, acts=acts); lane("v4", rr, F["B4"], w4, acts=acts, ref=True); lane("v4", str(ROOT), F["E"], w4e, True, acts)
    for k in ("B3", "A4", "B4", "E"): L[k] = pickle.load(open(F[k], "rb"))
    n = min(len(L[k]["recs"]) for k in L)
    check(f"5 voies : meme nombre de decisions ({[len(L[k]['recs']) for k in L]})", len({len(L[k]["recs"]) for k in L}) == 1 and n > 10)
    check("constantes : v3/v4 NT=32 et NB inchanges ; escorte NT=33, NB=+16", L["A3"]["NT"] == L["B3"]["NT"] == L["A4"]["NT"] == L["B4"]["NT"] == 32 and L["A3"]["NB"] == L["B3"]["NB"] and L["E"]["NT"] == 33 and L["E"]["NB"] == L["A4"]["NB"] + 16, str({k: (L[k]["NT"], L[k]["NB"]) for k in L}))
    for x, y in (("A3", "B3"), ("A4", "B4")):
        R, Q = L[x]["recs"], L[y]["recs"]
        check(f"{x} == {y} (code + adaptateur de reference {a.ref_rev}) : observations ET masques identiques au bit (hash de tous les tableaux)", all(R[i]["hash"] == Q[i]["hash"] for i in range(n)))
        check(f"{x} == {y} : intents decodes identiques", all(R[i]["intents"] == Q[i]["intents"] for i in range(n)))
        check(f"{x} == {y} : sorties du reseau identiques au bit", all(all(np.array_equal(R[i]["out"][k], Q[i]["out"][k]) for k in KEYS) for i in range(n)))
    check("A3 == B3 == A4 == B4 == E : empreinte du snapshot COMPLET du moteur identique a chaque decision", all(len({L[k]["recs"][i]["snap"] for k in L}) == 1 for i in range(n)))
    A, E = L["A4"]["recs"], L["E"]["recs"]; nb, nt = L["A4"]["NB"], 32
    def v4part(o):
        q = {k: v for k, v in o.items() if k not in ("bank", "bmask", "type_mask", "ptr_mask")}
        q.update(bank=o["bank"][:nb], bmask=o["bmask"][:nb], type_mask=o["type_mask"][:nt], ptr_mask=o["ptr_mask"][:nt, :nb]); return q
    eq = [set(E[i]["obs"]) == set(A[i]["obs"]) and all(np.array_equal(v4part(E[i]["obs"])[k], A[i]["obs"][k]) for k in A[i]["obs"]) for i in range(n)]
    check("E == A4 : toutes les entrees v4 de l'observation identiques (banque/masques : parties existantes)", all(eq), f"{sum(eq)}/{n}")
    check("E : intents decodes identiques a A4 (memes actions rejouees)", all(E[i]["intents"] == A[i]["intents"] for i in range(n)))
    def same_old(o4, oe):
        if not all(np.array_equal(o4[k], oe[k]) for k in ("types", "ptrs", "params", "logp", "value", "param_logits", "entropy")): return False
        return np.array_equal(o4["type_probs0"], oe["type_probs0"][:, :nt]) and float(oe["type_probs0"][:, nt:].max()) == 0.0 and np.array_equal(o4["ptr_scores"], oe["ptr_scores"][..., :nb])
    eo = [same_old(A[i]["out"], E[i]["out"]) for i in range(n)]
    check("E : sorties du checkpoint escorte (demarre a chaud, recharge) identiques au bit a A4 sur les anciens types ; probabilite du type ajoute = 0", all(eo), f"{sum(eo)}/{n}")
    esc_seen = sum(1 for x in E if x["esc"]); print(f"   NB : destinations d'escorte presentes dans {esc_seen}/{n} decisions de la voie E (le reseau v3 ne construit pas de navires de guerre)", flush=True)


def _states(n=64):
    import numpy as np, glob
    sys.path.insert(0, str(ROOT))
    os.environ["OFSI_OBS"] = "v4"; os.environ["OFSI_ESCORT"] = "1"
    from ofsi.rl2 import space as S
    shard = sorted(glob.glob(str(pathlib.Path(_path("data/val_common_v3")) / "shard_*.npz")))[0]; D = np.load(shard); idx = np.sort(np.random.default_rng(0).choice(len(D["self"]), n, replace=False))
    NT0, NB0 = S.NT_BASE, S.NB_BASE
    st = {k: D[k][idx].astype(np.float32) for k in ("self", "players", "units", "atts", "bank", "grid")}
    for k, m_ in (("pmask", S.N_PLAYERS), ("umask", S.N_UNITS), ("amask", S.N_ATT), ("bmask", NB0), ("type_mask", NT0)): st[k] = np.unpackbits(D[k][idx], axis=1)[:, :m_].astype(bool)
    st["ptr_mask"] = np.unpackbits(D["ptr_mask"][idx], axis=1)[:, :NT0 * NB0].reshape(len(idx), NT0, NB0).astype(bool)
    rng = np.random.default_rng(1); B = len(idx)
    v4 = {"grid": np.concatenate([st["grid"], np.zeros((B, S.NV, 32, 32), np.float32)], 1), "grid_reg": rng.random((B, S.NV, 32, 32), np.float32), "grid_loc": rng.random((B, S.NV, 32, 32), np.float32),
          "naval": rng.random((B, S.N_NAV, S.FN), np.float32), "nmask": rng.random((B, S.N_NAV)) < 0.5}
    s4 = {**st, **v4}
    ext = dict(s4); E_ = S.ESC_NDST                                           # etats ESCORTE : banque/masques allonges, type ajoute LEGAL avec des destinations aleatoires
    ext["bank"] = np.concatenate([st["bank"], rng.random((B, E_, st["bank"].shape[2]), np.float32)], 1); ext["bmask"] = np.concatenate([st["bmask"], np.ones((B, E_), bool)], 1)
    # type ajoute LEGAL dans chaque etat HORS phase d'apparition (comme dans le jeu : candidats d'escorte jamais calcules pendant l'apparition, ou STOP est interdit ;
    # avec STOP interdit et tous les autres types masques, l'argmax tomberait sur le type ferme (-1e4 > -1e9) : cas impossible en jeu, exclu ici et documente)
    legal_new = st["type_mask"][:, S.T["STOP"]].copy()
    ext["type_mask"] = np.concatenate([st["type_mask"], legal_new[:, None]], 1)
    pm = np.zeros((B, NT0 + 1, NB0 + E_), bool); pm[:, :NT0, :NB0] = st["ptr_mask"]; pm[:, NT0, NB0:] = rng.random((B, E_)) < 0.7; pm[:, NT0, NB0] = True; pm[~legal_new, NT0] = False; ext["ptr_mask"] = pm
    print(f"   etats : {B}, dont {int(legal_new.sum())} hors apparition avec MOVE_WARSHIPS_N LEGAL", flush=True)
    return st, s4, ext


def t_ckpt(a):
    import numpy as np, torch; torch.set_num_threads(1)
    st, s4, ext = _states()
    from ofsi.rl2 import space as S, ckpt as C, obs_v4
    from ofsi.rl2.model import PolicyV2
    assert S.ESCORT and S.NT == 33
    ck = _path(a.ckpt); pl3 = C.load(ck, "cpu")
    w4, w4e, w3e, wopen = (str(SCR / f) for f in ("c_w4.pt", "c_w4e.pt", "c_w3e.pt", "c_wopen.pt"))
    run(["warm", "--ckpt", ck, "--out", w4], "v4"); run(["warm", "--ckpt", w4, "--out", w4e], "v4", True); run(["warm", "--ckpt", ck, "--out", w3e], "v4", True); run(["warm", "--ckpt", w4, "--out", wopen, "--esc-bias", "0"], "v4", True)
    # ---- gardes
    for f, prof, esc, want, name in ((ck, "v4", True, "obs_v4.py warm", "v3 refuse en v4+escorte"), (w4, "v4", True, "SANS escorte", "v4 sans escorte refuse en v4+escorte (message -> warm)"),
                                     (w4e, "v4", False, "OFSI_ESCORT=1", "escorte refuse en v4 sans escorte"), (w4e, "v3", False, "OFSI_OBS=v4", "escorte refuse en v3"),
                                     (w4e, "v4", True, "CHARGE", "escorte recharge en v4+escorte"), (w4, "v4", False, "CHARGE", "v4 sans escorte recharge toujours en v4 (inchange)")):
        r = run(["load", "--ckpt", f], prof, esc); check(f"garde : {name}", want in r.stdout, r.stdout.strip()[-150:])
    pe = C.load(w4e); a2 = C.arch_from_state(pe["model"]); check("arch_from_state reconnait l'escorte sans `arch`", a2.get("escort") == S.esc_arch() and a2.get("obs") == "v4", str(a2.get("escort")))
    bad = dict(pe["arch"]); bad["escort"] = {**bad["escort"], "n_dst": 8}
    try: PolicyV2(**bad); check("arch escorte modifiee refusee", False)
    except AssertionError: check("arch escorte modifiee refusee", True)
    # ---- identite des sorties : v3 (processus v3) / v4 (processus v4) vs escorte (ce processus)
    f3, f4 = str(SCR / "st3.npz"), str(SCR / "st4.npz"); np.savez(f3, **st); np.savez(f4, **s4)
    r3, r4 = str(SCR / "out3.pt"), str(SCR / "out4.pt"); run(["refout", "--ckpt", ck, "--states", f3, "--out", r3], "v3"); run(["refout", "--ckpt", w4, "--states", f4, "--out", r4], "v4")
    R3, R4 = torch.load(r3, weights_only=False), torch.load(r4, weights_only=False)
    o_ext = {k: torch.from_numpy(v) for k, v in ext.items()}; NT0, NB0 = S.NT_BASE, S.NB_BASE
    def outs(m, mode):
        torch.manual_seed(0)
        if mode == "grad": return m.act(o_ext, greedy=False)
        with torch.no_grad(): return m.act(o_ext, greedy=(mode == "greedy"))
    def same(o, ref):
        bad_ = [k for k in ("types", "ptrs", "params", "logp", "value", "param_logits", "entropy") if not torch.equal(o[k].detach(), ref[k])]
        if not torch.equal(o["type_probs0"].detach()[:, :NT0], ref["type_probs0"]): bad_.append("type_probs0")
        if float(o["type_probs0"].detach()[:, NT0:].max()) != 0.0: bad_.append("p(type ajoute)>0")
        if not torch.equal(o["ptr_scores"].detach()[..., :NB0], ref["ptr_scores"]): bad_.append("ptr_scores")
        return bad_
    def forced(m, ref, grad):
        """Evaluation FORCEE (teacher forcing, chemin PPO/BC) sur les actions echantillonnees par la reference : log-probabilites, entropie, valeur, logits."""
        acts = {k: ref[k] for k in ("types", "ptrs", "params")}; torch.manual_seed(0)
        if grad: return m.act(o_ext, actions=acts)
        with torch.no_grad(): return m.act(o_ext, actions=acts)
    for name, f, ref in (("v3 -> v4+escorte", w3e, R3), ("v4 -> v4+escorte", w4e, R4)):
        m = C.build_model(C.load(f)).eval()
        b = same(outs(m, "greedy"), ref["greedy"]); check(f"demarrage a chaud {name} : decodage glouton IDENTIQUE AU BIT (actions, logp, entropie, valeur, logits) alors que MOVE_WARSHIPS_N est LEGAL (etats hors apparition)", not b, ",".join(b))
        for mode in ("sample", "grad"):
            b = same(forced(m, ref[mode], mode == "grad"), ref[mode]); check(f"demarrage a chaud {name} : evaluation forcee des actions echantillonnees par la reference ({mode}) IDENTIQUE AU BIT", not b, ",".join(b))
        b = same(outs(m, "sample"), ref["sample"])
        print(f"   NB {name} : echantillonnage libre {'identique' if not b else 'DIFFERENT (' + ','.join(b[:3]) + ')'} — attendu different : torch.multinomial consomme un tirage par categorie ; categories ajoutees (type, 16 destinations) => flux RNG decale ; distributions identiques (verifie ci-dessus)", flush=True)
    mo = C.build_model(C.load(wopen)).eval(); oo = outs(mo, "greedy"); p_new = oo["type_probs0"][:, S.T[S.ESC_TYPE]]; dv = same(oo, R4["greedy"])
    check("type ajoute OUVERT (biais 0) : probabilite du type > 0 la ou il est legal, sorties changees", bool(dv) and float(p_new[torch.from_numpy(ext["type_mask"][:, S.T[S.ESC_TYPE]])].min()) > 0, f"p(MOVE_WARSHIPS_N) moyenne {float(p_new.mean()):.3g}, differences : {dv[:3]}")
    from ofsi.rl2 import collect_v2 as CV
    one = {k: v[0] for k, v in ext.items()}; pk = CV.pack(one); up = CV.unpack({k: np.stack([pk[k]]) for k in pk}, 0)
    check("pack/unpack (collect_v2) conserve banque, type_mask et ptr_mask allonges", up["type_mask"].shape == (S.NT,) and up["ptr_mask"].shape == (S.NT, S.NB) and np.array_equal(up["ptr_mask"], one["ptr_mask"]) and np.array_equal(up["bmask"], one["bmask"]))


def t_game(a):
    """Partie reelle v4+escorte, pilote aleatoire LEGAL a biais naval ; verification exacte de chaque MOVE_WARSHIPS_N ; ledger + trace."""
    import numpy as np, random, collections
    sys.path.insert(0, str(ROOT)); os.environ["OFSI_OBS"] = "v4"; os.environ["OFSI_ESCORT"] = "1"
    from ofsi.rl2 import space as S
    from ofsi.rl2.env2 import Session
    from ofsi.rl2.action_ledger import Ledger
    from ofsi.rl2.eval_big import _trace_record
    assert S.ESCORT
    rng = random.Random(7); sess = Session(20, a.game_n + 50); led = Ledger(); avail = collections.Counter(); execd = collections.Counter(); moves = []; traces = []; mask_err = []
    NAVAL = [S.T[k] for k in ("BUILD_Port", "BUILD_Warship", S.ESC_TYPE, "BOAT", "MOVE_WARSHIPS")]
    try:
        obs = sess.start({"map": "FourIslands", "compact": True, "bots": 10, "difficulty": "Medium", "overtime": True, "overrides": {"infiniteGold": True, "instantBuild": True}}, a.game_seed)
        for d in range(a.game_n):
            if obs is None: break
            st, costs, cands = sess.cur; was = bool(st.get("spawnPhase"))
            if was:
                pl = np.flatnonzero(obs["ptr_mask"][S.T["SPAWN"]]); acts = [(S.T["SPAWN"], int(pl[0]), 0)]
            else:
                tm = obs["type_mask"]; legal = [t for t in np.flatnonzero(tm) if t != S.T["STOP"]]
                for t in legal: avail[S.TYPES[t]] += 1
                # contre-verification du masque d'escorte : candidat legal <=> au moins un de mes navires dans la meme composante d'eau (etat moteur, warships_info)
                if tm[S.T[S.ESC_TYPE]] or S.ESC_DOM in cands:
                    o0 = S.OFF[S.ESC_DOM][0]; ws = sess.e.warships_info()
                    for j, c in enumerate(cands.get(S.ESC_DOM, [])):
                        if bool(obs["ptr_mask"][S.T[S.ESC_TYPE], o0 + j]) != (c["nShips"] > 0) or not set(c["ships"]) <= {w["id"] for w in ws}: mask_err.append((d, j))
                acts, used = [], set()
                pri = [t for t in NAVAL if t in legal]
                for _ in range(S.M_SUB):
                    pool = [t for t in (pri if pri and rng.random() < 0.7 else legal) if t not in used]
                    if not pool: break
                    t = int(rng.choice(pool)); used.add(t); pl = np.flatnonzero(obs["ptr_mask"][t])
                    if t in (S.T["MOVE_WARSHIPS"], S.T[S.ESC_TYPE]): used |= {S.T["MOVE_WARSHIPS"], S.T[S.ESC_TYPE]}      # pas les deux ordres de deplacement dans la meme decision : le dernier ecraserait le premier (verification exacte impossible)
                    par = rng.randrange(5) if t == S.T["EMOJI"] else rng.randrange(len(S.FRACS))       # EMOJI : 5 emojis (contrat du decodeur, voir space.EMOJI_IDX)
                    acts.append((t, int(rng.choice(list(pl))) if len(pl) else 0, par))
            inv0 = sess.invalid_exec
            mv = [(sess.e.warships_info(), S.decode(t, p, par, st, cands, st["units"])) for t, p, par in acts if t == S.T[S.ESC_TYPE]]
            r = sess.apply(acts)
            if not was: traces.append(_trace_record(S, d, obs, st, cands, acts, inv0, sess.invalid_exec))
            for t, p, par in acts: execd[S.TYPES[t]] += 1
            for before, it in mv:
                b = {w["id"]: w["patrol"] for w in before}; aft = {w["id"]: w["patrol"] for w in sess.e.warships_info()}; sel = set(it["unitIds"])
                moves.append({"d": d, "n": len(sel), "k": None, "ok": all(aft.get(u) == it["tile"] for u in sel if u in aft) and all(aft[u] == b.get(u) for u in aft if u not in sel and u in b), "vivants": sum(1 for u in sel if u in aft)})
            if was: sess.spawn_wait(); r = sess.last
            elif "self" in st and "self" in r["state"]: led.step(st, costs, cands, acts, r["state"])
            if r.get("winner") is not None or "self" not in r["state"]: break
            obs = sess.observe()
    finally: sess.close()
    print(f"   types disponibles (decisions) : { {k: v for k, v in avail.items() if k in ('BUILD_Port', 'BUILD_Warship', 'MOVE_WARSHIPS', S.ESC_TYPE, 'BOAT')} } ; executes : {dict(execd)}", flush=True)
    check(f"partie v4+escorte ({d + 1} decisions) : 0 echec de decodage sur {sess.exec_n} actions", sess.invalid_exec == 0, f"invalid_exec={sess.invalid_exec}")
    check("masque d'escorte EXACT (legal <=> navires deplacables, navires = les miens, etat moteur)", not mask_err and avail[S.ESC_TYPE] > 0, f"{avail[S.ESC_TYPE]} decisions avec le type legal, erreurs {mask_err[:5]}")
    check(f"chaque MOVE_WARSHIPS_N ACCEPTE par le moteur (patrouille des N choisis = destination, autres inchanges) : {sum(m['ok'] for m in moves)}/{len(moves)}", moves and all(m["ok"] for m in moves), str(sorted({m['n'] for m in moves})))
    L = led.summary().get(S.ESC_TYPE, {}); check("action_ledger journalise MOVE_WARSHIPS_N (executees = nombre d'ordres)", L.get("executees") == len(moves), json.dumps(L))
    tr = [x for r_ in traces for x in r_["actions"] if x["type"] == S.ESC_TYPE]
    check("trace (eval_big._trace_record) : domaine warship_dst, fraction, intent move_warship, statut execute", tr and all(x["domaine"] == S.ESC_DOM and x["statut"] == "execute" and x["intent"]["type"] == "move_warship" and x["fraction"] is not None for x in tr), json.dumps(tr[0]) if tr else "aucune")
    print("   ledger (types navals) :", json.dumps({k: v for k, v in led.summary().items() if k in ("BUILD_Port", "BUILD_Warship", "MOVE_WARSHIPS", S.ESC_TYPE, "BOAT")}), flush=True)


def t_naval(a):
    sys.path.insert(0, str(ROOT)); os.environ["OFSI_OBS"] = "v4"; os.environ["OFSI_ESCORT"] = "1"; os.environ["OFSI_NAVAL_TRACK"] = "1"
    from ofsi.rl2.neural_lab import forge_naval as FN
    from ofsi.rl2.neural_lab.forge import spec_hash
    spec = json.load(open(ROOT / "ofsi/rl2/neural_lab/scenarios/naval_escorte_v1.json", encoding="utf-8")); check("spec naval_escorte_v1 valide", not FN.validate(spec), "; ".join(FN.validate(spec)))
    bad = dict(spec); bad["purpose"] = "mesure"; check("validateur : pilote scripte refuse hors purpose=test_instrumentation", bool(FN.validate(bad)))
    seeds = [f"{spec['seeds']['prefix']}{i:03d}" for i in range(int(a.naval_seeds or spec["seeds"]["n"]))]; out = {"spec": spec["id"], "spec_hash": spec_hash(spec), "instances": []}
    ex = FN.NavalExecutor(spec)
    try:
        for sd in seeds:
            rec = ex.setup(sd); inst = {"setup": rec, "bras": {}}; out["instances"].append(inst)
            if rec["status"] != "bifurcation": print("   ", sd, rec["status"], flush=True); continue
            ex._restore(ex.snap); inst["fidelite_snaphash"] = ex.ms.e.call("snaphash")["sha"] == ex.snap["sha"]
            for arm in spec["arms"]: inst["bras"][arm] = ex.run_arm(arm)
            print("   ", sd, {k: (v.get("issues"), [d and d[:8] for d in v.get("destructeurs", [])], v.get("moteur_trans")) for k, v in inst["bras"].items()}, flush=True)
    finally: ex.close()
    json.dump(out, open(SCR / "naval_escorte_v1.json", "w"), indent=1, default=str)
    I = [x for x in out["instances"] if x["setup"]["status"] == "bifurcation"]
    check(f"bifurcation atteinte ({len(I)}/{len(seeds)} graines) et snapshot fidele", len(I) == len(seeds) and all(x["fidelite_snaphash"] for x in I))
    def arm(name): return [x["bras"][name] for x in I if name in x["bras"]]
    s = arm("seul"); check("bras seul : chaque transport « coule », destructeur = l'adversaire pilote", s and all(r["issues"] == ["coule"] and r["destructeurs"] == [r["id_adversaire"]] for r in s), str([(r["issues"], r["destructeurs"]) for r in s]))
    z = arm("sans_danger"); check("bras sans_danger : transport « arrive », aucun destructeur", z and all(r["issues"] == ["arrive"] and r["destructeurs"] == [None] for r in z), str([r["issues"] for r in z]))
    e = arm("escorte"); check("bras escorte : MOVE_WARSHIPS_N (N = toute la flotte) accepte par le moteur", e and all(r.get("moves") and all(m["ok"] for m in r["moves"]) for r in e), str([[(m["n"], m["ok"]) for m in r.get("moves", [])] for r in e]))
    print("   issues du bras escorte (consignees, NON presumees) :", [(r["issues"], r["destructeurs"], r["navires_fin"]) for r in e], flush=True)
    b = arm("embuscade"); lost_unseen = lambda r: not r["departs"] and (r.get("moteur_trans") or [0])[0] == 1 and len(r["moteur_trans"]) > 4 and r["moteur_trans"][4] == 1
    check("bras embuscade : MOVE_WARSHIPS_N adverse accepte ; transport perdu (vu : « coule » + destructeur = l'adversaire ; NON VU : compteur moteur « perdus » = 1)",
          b and all(r["moves"] and all(m["ok"] for m in r["moves"]) and ((r["issues"] == ["coule"] and r["destructeurs"] == [r["id_adversaire"]]) or lost_unseen(r)) for r in b),
          str([(r["issues"], [d["vu"] for d in r["transports"]], r.get("moteur_trans")) for r in b]))
    print(f"   LIMITE DU SUIVI consignee : {sum(1 for r in b if lost_unseen(r))}/{len(b)} transports de l'embuscade coules AVANT la 1re observation (< 20 ticks) : jamais vus, issue non classee (seulement non_vus_estimes)", flush=True)
    ic = arm("interception")
    print("   bras interception (consignes) :", [(r["issues"], r["destructeurs"], [(d["hostile_ws_depart"], d["hostile_ws_cible"], d["vu"]) for d in r["transports"]]) for r in ic], flush=True)
    allc = [d for r in s + e + b + ic for d in r["transports"] if d["issue"] == "coule"]
    miss = [d for d in allc if d["hostile_ws_depart"] + d["hostile_ws_cible"] == 0]
    print(f"   LIMITE DU SUIVI consignee : {len(miss)}/{len(allc)} transports « coule » sans AUCUN navire adverse a portee du depart ni de la cible au depart (danger EN ROUTE non mesure : "
          f"naval_summary les range dans issues_sans_danger)", flush=True)
    unseen = [r for r in s + z + e + b + ic if (r.get("moteur_trans") or [0])[0] > len(r["departs"])]
    print(f"   transports lances mais jamais vus par le suivi (< 1 decision en mer) : {len(unseen)} bras", flush=True)
    def coh(r):
        et = r.get("moteur_trans") or [0]; c = lambda k: r["issues"].count(k); nv = et[0] - len(r["departs"])
        return nv >= 0 and c("arrive") <= (et[1] if len(et) > 1 else 0) and c("coule") <= (et[4] if len(et) > 4 else 0) and c("arrive") + c("coule") + nv == et[0]
    allr = s + z + e + b + ic; check("coherence suivi / compteurs du moteur (vus + non vus = envoyes ; arrive <= arrives ; coule <= perdus)", allr and all(coh(r) for r in allr), str([(r["issues"], r.get("moteur_trans")) for r in allr if not coh(r)]))
    check("aucune action hors masque ni echec de decodage dans le scenario", not ex.illegal, str(ex.illegal[:3]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", nargs="?", default="all", choices=["all", "ident", "ckpt", "game", "naval", "lane", "warm", "load", "refout"])
    ap.add_argument("--ckpt", default=DEF_CKPT); ap.add_argument("--states"); ap.add_argument("--out"); ap.add_argument("--code-root", default=str(ROOT)); ap.add_argument("--actions")
    ap.add_argument("--map", default="Britannia"); ap.add_argument("--bots", type=int, default=20); ap.add_argument("--seed", default="escident1"); ap.add_argument("--n", type=int, default=80)
    ap.add_argument("--ref-rev", default="f4df795"); ap.add_argument("--esc-bias", type=float, default=-1.0e4)
    ap.add_argument("--game-n", type=int, default=70); ap.add_argument("--game-seed", default="escgame1"); ap.add_argument("--naval-seeds", type=int, default=0)
    a = ap.parse_args()
    if a.cmd == "lane": cmd_lane(a); sys.exit(0)
    if a.cmd == "warm": cmd_warm(a); sys.exit(0)
    if a.cmd == "load": cmd_load(a); sys.exit(0)
    if a.cmd == "refout": cmd_ref_out(a); sys.exit(0)
    if a.cmd in ("all", "ckpt"): t_ckpt(a)
    if a.cmd in ("all", "game"): t_game(a)
    if a.cmd in ("all", "naval"): t_naval(a)
    if a.cmd in ("all", "ident"): t_ident(a)
    print(f"{sum(ok)}/{len(ok)} PASS  (fichiers : {SCR})"); sys.exit(0 if all(ok) else 1)
