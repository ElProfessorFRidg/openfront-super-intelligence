"""STR-048 / STR-045 / STR-051 (partie code) : perte de GROUPE pour l'apparition, validation fixe non dupliquee (--oversample), masque outcome_unknown, ids d'episodes globaux.
Fixtures SYNTHETIQUES (aucune donnee de data/, aucun moteur). Lancement : PYTHONPATH=. OFSI_OBS=v3 OFSI_FRACS=fine python ofsi/rl2/test_str048_spawn.py"""
import sys, os, json, pathlib, tempfile, subprocess, types
os.environ.setdefault("OFSI_SPAWNFEAT", "share")                       # la perte de groupe exige 'share' ; le refus 'legacy' est teste en sous-processus
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import numpy as np, torch
from ofsi.rl2 import space as S
from ofsi.rl2 import pretrain as P

O0, SZ = S.OFF["spawn"]; SP = S.T["SPAWN"]


def _blank(n):
    rng = np.random.default_rng(n)
    d = {"self": rng.normal(size=(n, S.S_DIM)).astype(np.float16), "players": np.zeros((n, S.N_PLAYERS, S.FP), np.float16), "units": np.zeros((n, S.N_UNITS, S.FU), np.float16),
         "atts": np.zeros((n, S.N_ATT, S.FA), np.float16), "bank": np.zeros((n, S.NB, S.FC), np.float16), "grid": np.zeros((n, 4, S.G, S.G), np.float16)}
    d["pmask"] = np.packbits(np.zeros((n, S.N_PLAYERS), np.uint8), axis=1); d["umask"] = np.packbits(np.zeros((n, S.N_UNITS), np.uint8), axis=1); d["amask"] = np.packbits(np.zeros((n, S.N_ATT), np.uint8), axis=1)
    return d


def spawn_shard(path, ep, masses, labels, with_field=True, win=0, ret=0.0):
    """Etats d'apparition : masses [n, c] (parts de masse des c candidats legaux), labels [n] (indice de candidat)."""
    masses = np.asarray(masses, np.float32); n, c = masses.shape; d = _blank(n); bm = np.zeros((n, S.NB), np.uint8); bm[:, O0:O0 + c] = 1
    d["bank"][:, O0:O0 + c, 0] = np.linspace(0, 1, c); d["bank"][:, O0:O0 + c, 1] = np.linspace(1, 0, c); d["bank"][:, O0:O0 + c, 2] = masses
    tm = np.zeros((n, S.NT), np.uint8); tm[:, SP] = 1; pm = np.zeros((n, S.NT, S.NB), np.uint8); pm[:, SP] = bm
    d.update(bmask=np.packbits(bm, axis=1), type_mask=np.packbits(tm, axis=1), ptr_mask=np.packbits(pm.reshape(n, -1), axis=1))
    d.update(types=np.stack([np.full(n, SP), np.zeros(n, int), np.zeros(n, int)], 1), ptrs=np.stack([O0 + np.asarray(labels), np.zeros(n, int), np.zeros(n, int)], 1), params=np.zeros((n, 3), int), frac=np.zeros((n, 3), np.float32),
             reward=np.zeros(n, np.float32), ret=np.full(n, ret, np.float32), ep=np.asarray(ep, np.int32), step=np.zeros(n, np.int32), win=np.full(n, win, np.int8), last=np.ones(n, np.int8))
    if with_field: d["outcome_unknown"] = np.ones(n, np.int8)
    np.savez(path, **d); return path


def game_shard(path, ep0, n_eps=6, steps=5, src=True):
    """Trajectoires 'collect_v2' : episodes de `steps` decisions STOP, issue connue."""
    n = n_eps * steps; d = _blank(n); tm = np.zeros((n, S.NT), np.uint8); tm[:, S.T["STOP"]] = 1
    d.update(bmask=np.packbits(np.zeros((n, S.NB), np.uint8), axis=1), type_mask=np.packbits(tm, axis=1), ptr_mask=np.packbits(np.zeros((n, S.NT * S.NB), np.uint8), axis=1))
    ep = np.repeat(np.arange(n_eps) + ep0, steps).astype(np.int32); st = np.tile(np.arange(steps), n_eps).astype(np.int32); win = np.repeat(np.arange(n_eps) % 2, steps).astype(np.int8)
    d.update(types=np.zeros((n, 3), int), ptrs=np.zeros((n, 3), int), params=np.zeros((n, 3), int), frac=np.zeros((n, 3), np.float32), reward=np.zeros(n, np.float32), ret=np.where(win == 1, 2.0, -1.0).astype(np.float32),
             ep=ep, step=st, win=win, last=(st == steps - 1).astype(np.int8))
    if src: d.update(src=np.zeros((n, 3), np.int8), x_types=d["types"].copy(), x_ptrs=d["ptrs"].copy(), x_params=d["params"].copy(), x_frac=d["frac"].copy())
    np.savez(path, **d); return path


def _group_loss(scores, bank, lab):
    lp_lab = torch.log_softmax(scores, -1)[0, O0 + lab]
    delta, ok, size = P.spawn_group_delta(scores, bank, torch.tensor([SP]), torch.tensor([O0 + lab]))
    return float(-(lp_lab + delta[0])), bool(ok[0]), int(size[0]), float(-lp_lab)


def _fixture_scores(masses, seed=0):
    g = torch.Generator().manual_seed(seed); c = len(masses); sc = torch.full((1, S.NB), -1e9); sc[0, O0:O0 + c] = torch.randn(c, generator=g)
    bank = torch.zeros(1, S.NB, S.FC); bank[0, O0:O0 + c, 2] = torch.tensor(np.float16(masses).astype(np.float32)); return sc, bank


def test_group_loss_invariant_to_arbitrary_label_and_permutation():
    masses = [0.5, 0.2, 0.5, 0.1, 0.5, 0.05, 0.5, 0.15]; eq = [0, 2, 4, 6]; sc, bank = _fixture_scores(masses)
    ref = -float(torch.logsumexp(torch.log_softmax(sc, -1)[0, [O0 + i for i in eq]], 0))
    G = [_group_loss(sc, bank, l) for l in eq]
    assert all(ok and size == 4 for _, ok, size, _ in G)
    assert max(abs(g - ref) for g, *_ in G) < 1e-5, ("perte de groupe dependante de la tuile arbitraire", G, ref)
    assert max(s for *_, s in G) - min(s for *_, s in G) > 1e-3, "la perte STANDARD, elle, depend de la tuile arbitraire (sinon la fixture ne teste rien)"
    perm = np.random.default_rng(3).permutation(len(masses)); sc2 = sc.clone(); bank2 = bank.clone()
    sc2[0, O0:O0 + len(masses)] = sc[0, O0 + perm]; bank2[0, O0:O0 + len(masses), 2] = bank[0, O0 + perm, 2]; inv = np.argsort(perm)
    G2 = [_group_loss(sc2, bank2, int(inv[l]))[0] for l in eq]
    assert max(abs(g - ref) for g in G2) < 1e-5, "perte de groupe non invariante a la permutation des indices de candidats"


def test_group_loss_reacts_to_really_better_or_worse_candidate():
    assert _group_loss(*_fixture_scores([0.5, 0.5001, 0.2]), 0)[2] == 2, "LIMITE connue : 0.5001 et 0.5 sont IDENTIQUES en float16 (pas ~4,9e-4) -> fusionnes"
    masses = [0.5, 0.2, 0.5, 0.1, 0.502, 0.05]; sc, bank = _fixture_scores(masses, seed=1)
    base, ok, size, _ = _group_loss(sc, bank, 0)
    assert ok and size == 2, f"0.502 (float16 distinct de 0.5) n'est PAS equivalent avec tol=0 : taille {size}"
    up = sc.clone(); up[0, O0 + 2] += 2.0; assert _group_loss(up, bank, 0)[0] < base - 1e-3, "monter un candidat EQUIVALENT doit baisser la perte"
    worse = sc.clone(); worse[0, O0 + 3] += 2.0; assert _group_loss(worse, bank, 0)[0] > base + 1e-3, "monter un candidat de masse plus FAIBLE doit augmenter la perte"
    better = sc.clone(); better[0, O0 + 4] += 2.0; assert _group_loss(better, bank, 0)[0] > base + 1e-3, "un candidat d'une AUTRE masse (meme superieure) n'est pas recompense : la cible reste le groupe du professeur"
    assert _group_loss(sc, bank, 4)[2] == 1, "etiquette sur la masse unique la plus grande : groupe = elle seule (perte standard)"


def test_group_delta_zero_on_legacy_and_non_spawn():
    sc, bank = _fixture_scores([1e-7, 2e-7, 1e-7]); d, ok, _ = P.spawn_group_delta(sc, bank, torch.tensor([SP]), torch.tensor([O0]))
    assert not bool(ok[0]) and float(d[0]) == 0.0, "etat legacy (masses ~0 en float16) : perte standard"
    sc, bank = _fixture_scores([0.5, 0.5]); d, ok, _ = P.spawn_group_delta(sc, bank, torch.tensor([S.T["STOP"]]), torch.tensor([0]))
    assert not bool(ok[0]) and float(d[0]) == 0.0


def test_group_loss_with_model_teacher_forcing():
    """Integration : logp du reseau (teacher forcing) + delta = meme perte quel que soit le representant du groupe ; la NLL standard differe."""
    T = pathlib.Path(tempfile.mkdtemp()); n = 4; masses = np.tile([0.3, 0.6, 0.6, 0.1, 0.6], (n, 1))
    from ofsi.rl2.model import PolicyV2
    torch.manual_seed(0); m = PolicyV2(d=32, layers=1, heads=2, ff=64).eval(); res = []
    for lab in (1, 2, 4):
        spawn_shard(T / f"s{lab}.npz", np.arange(n) - 100, masses, np.full(n, lab)); d = P.Data(str(T / f"s{lab}.npz"), val_frac=0.5); idx = np.arange(n); o, act, _ = d.batch(idx, "cpu")
        with torch.no_grad(): r = m.act(o, actions=act); g = r["logp"] + P.spawn_group_delta(r["ptr_scores"][:, 0], o["bank"], act["types"][:, 0], act["ptrs"][:, 0])[0]
        res.append((g.numpy(), r["logp"].numpy()))
    assert all(np.allclose(res[0][0], x[0], atol=1e-4) for x in res), [x[0] for x in res]
    assert not all(np.allclose(res[0][1], x[1], atol=1e-4) for x in res), "la NLL standard devrait dependre du representant"


def test_spawn_group_stats():
    T = pathlib.Path(tempfile.mkdtemp()); spawn_shard(T / "a.npz", [-1, -2], [[0.5, 0.5, 0.2], [1e-7, 1e-7, 1e-7]], [0, 1])
    st = P.spawn_group_stats(P.load_shards(str(T / "a.npz"), verbose=False)[0])
    assert st["n_spawn"] == 2 and st["n_legacy"] == 1 and st["taille_groupe_moy"] == 2.0 and st["etiquette_sur_masse_max"] == 1.0, st


def _corpus(T, spawn_name="spawn_v5.npz", n_spawn=40):
    T.mkdir(parents=True, exist_ok=True); game_shard(T / "shard_611_0000.npz", 61100001, src=False); game_shard(T / "shard_612_0000.npz", 61200001, src=False)
    rng = np.random.default_rng(0); ms = np.round(rng.uniform(0.05, 0.9, (n_spawn, 6)), 2); ms[:, 1] = ms.max(1); lab = np.ones(n_spawn, int)
    spawn_shard(T / spawn_name, -(5000000 + np.arange(n_spawn) + 1), ms, lab, with_field=False); return T


def test_oversample_train_only_validation_fixed():
    T = _corpus(pathlib.Path(tempfile.mkdtemp()) / "c"); pat = str(T / "*.npz")
    base = P.Data(pat, seed=0); os5 = P.Data(pat, seed=0, oversample=P.parse_oversample(["spawn_*=5"]))
    assert base.val_eps_sha256 == os5.val_eps_sha256 and np.array_equal(base.va, os5.va) and np.array_equal(base.tr, os5.tr), "la validation doit etre IDENTIQUE avec ou sans --oversample"
    assert len(np.unique(os5.va)) == len(os5.va), "validation sans doublon"
    is_sp = os5.D["types"][:, 0] == SP; trs, trn = int(is_sp[os5.tr].sum()), int((~is_sp[os5.tr]).sum())
    np.random.seed(1); perm = P.train_epoch_indices(os5.tr, os5.row_os)
    assert len(perm) == trn + 5 * trs and int(is_sp[perm].sum()) == 5 * trs, "x5 applique a l'entrainement"
    np.random.seed(1); a = P.train_epoch_indices(base.tr, base.row_os); np.random.seed(1); b = np.random.permutation(base.tr)
    assert np.array_equal(a, b), "sans --oversample : exactement l'ancienne permutation (defaut inchange)"
    np.random.seed(2); h = P.Data(pat, seed=0, oversample=P.parse_oversample(["spawn_*=2.5"])); L = [int(is_sp[P.train_epoch_indices(h.tr, h.row_os)].sum()) for _ in range(200)]
    assert abs(np.mean(L) / max(trs, 1) - 2.5) < 0.05, f"facteur fractionnaire : esperance 2,5 ({np.mean(L) / trs:.3f})"
    # ancienne recette : 5 liens symboliques -> MEME split par episode, mais validation x5 (gonflee) ; signale comme doublon
    L5 = pathlib.Path(tempfile.mkdtemp()) / "l"; L5.mkdir()
    for f in T.glob("shard_*.npz"): (L5 / f.name).symlink_to(f)
    for i in range(1, 6): (L5 / f"spawn_x{i}.npz").symlink_to(T / "spawn_v5.npz")
    old = P.Data(str(L5 / "*.npz"), seed=0)
    assert old.val_eps_sha256 == base.val_eps_sha256 and len(old.info["duplicates"]) == 4
    assert int(is_sp[base.va].sum()) * 5 == int((old.D["types"][old.va, 0] == SP).sum()), "l'ancienne recette quintuple les etats d'apparition en VALIDATION"
    for bad in (["spawn"], ["x=0"], ["x=abc"]):
        try: P.parse_oversample(bad); raise AssertionError(bad)
        except SystemExit: pass


def test_outcome_unknown_detection_and_mask():
    T = _corpus(pathlib.Path(tempfile.mkdtemp()) / "c"); D, info = P.load_shards(str(T / "*.npz"), verbose=False)
    sp = D["types"][:, 0] == SP
    assert (D["outcome_unknown"][sp] == 1).all() and (D["outcome_unknown"][~sp] == 0).all(), "shard collect_spawn sans champ : detecte ; trajectoires : connues"
    U = pathlib.Path(tempfile.mkdtemp()); game_shard(U / "shard_1_0000.npz", 100, src=False); game_shard(U / "odd_2_0000.npz", 200, src=False)
    D2, _ = P.load_shards(str(U / "*.npz"), outcome_unknown=["odd_*"], verbose=False); assert D2["outcome_unknown"].sum() == 30 and (D2["outcome_unknown"][D2["ep"] < 200] == 0).all(), "motif --outcome-unknown-shards"
    V = pathlib.Path(tempfile.mkdtemp()); game_shard(V / "shard_1_0000.npz", 100, src=True); spawn_shard(V / "spawn.npz", [-1, -2], [[0.5, 0.2], [0.4, 0.4]], [0, 1], with_field=True)
    D3, _ = P.load_shards(str(V / "*.npz"), verbose=False); assert "src" not in D3 and D3["outcome_unknown"].sum() == 2, "champs heterogenes : intersection + champ outcome_unknown du shard"
    d = P.Data(str(T / "*.npz"), seed=0); assert not d.fmask[sp].any(), "aucune cible future SSL sur les lignes a issue inconnue"
    # pertes du modele du monde : une ligne inconnue avec win=1/ret enorme ne doit RIEN changer
    B = 6; g = torch.Generator().manual_seed(0); fut = torch.randn(B, len(P.HORIZONS), len(P.SELF_IDX), generator=g); wl = torch.randn(B, generator=g); rt = torch.randn(B, generator=g)
    ex = {"fut": torch.randn(B, len(P.HORIZONS), len(P.SELF_IDX), generator=g), "fmask": torch.ones(B, len(P.HORIZONS), dtype=torch.bool), "win": (torch.arange(B) % 2).float(), "ret": torch.randn(B, generator=g)}
    known = {k: v[:4] for k, v in ex.items()}; ref = P.world_losses(fut[:4], wl[:4], rt[:4], known)
    ex2 = dict(ex); ex2["win"] = ex["win"].clone(); ex2["win"][4:] = 1.0; ex2["ret"] = ex["ret"].clone(); ex2["ret"][4:] = 1e6; ex2["known"] = torch.tensor([1, 1, 1, 1, 0, 0.0])
    got = P.world_losses(fut, wl, rt, ex2)
    assert all(abs(float(got[k]) - float(ref[k])) < 1e-5 for k in ref), (got, ref)
    hist = P.world_losses(fut, wl, rt, {**ex, "known": torch.ones(B)}); old = P.world_losses(fut, wl, rt, ex)
    assert all(float(hist[k]) == float(old[k]) for k in old), "toutes connues : formules historiques a l'identique"


def test_episode_id_collisions():
    T = pathlib.Path(tempfile.mkdtemp()); game_shard(T / "shard_90_0000.npz", 9000001, src=False)
    spawn_shard(T / "spawn_old.npz", np.arange(40) + 9000000, np.tile([0.5, 0.2], (40, 1)), np.zeros(40, int))      # ANCIENNE formule de collect_spawn (seed0=5000000) vs collect_v2 seed 90
    try: P.load_shards(str(T / "*.npz"), verbose=False); raise AssertionError("collision non detectee")
    except SystemExit as e: assert "COLLISION" in str(e), str(e)
    U = pathlib.Path(tempfile.mkdtemp()); game_shard(U / "shard_1_0000.npz", 100, src=False); (U / "shard_1_0000_bis.npz").symlink_to(U / "shard_1_0000.npz")
    D, info = P.load_shards(str(U / "*.npz"), verbose=False); assert len(info["duplicates"]) == 1, "meme fichier (lien) : tolere, signale"
    import shutil; shutil.copy(U / "shard_1_0000.npz", U / "shard_1_copy.npz")
    try: P.load_shards(str(U / "*.npz"), verbose=False); raise AssertionError("copie physique non detectee")
    except SystemExit as e: assert "COLLISION" in str(e)
    from ofsi.rl2.collect_spawn import spawn_ep_ids
    a = spawn_ep_ids(5000000, np.arange(3000)); b = spawn_ep_ids(5003000, np.arange(3000)); old_a = np.arange(3000) + 9000000; old_b = np.arange(3000) + 9000000 + 1 * 1000
    assert len(np.intersect1d(a, b)) == 0 and (a < 0).all() and len(np.unique(a)) == 3000, "nouvelle formule : disjointe, negative (jamais collect_v2 >= 0)"
    assert len(np.intersect1d(old_a, old_b)) > 0, "l'ancienne formule collisionnait (seed0 5000000 vs 5000001, n=3000)"
    assert len(np.intersect1d(spawn_ep_ids(5000000, [0, 1]), spawn_ep_ids(4999999, [1, 2]))) == 2, "meme graine moteur => meme id (vrai doublon, detecte au chargement)"


def _run(args, env_extra=None, timeout=900):
    env = dict(os.environ, PYTHONPATH=str(ROOT), OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", **(env_extra or {}))
    return subprocess.run([sys.executable, "ofsi/rl2/pretrain.py", "--d-model", "32", "--layers", "1", "--heads", "2", "--ff", "64", "--bs", "64", *args], cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout)


def test_cli_end_to_end():
    T = _corpus(pathlib.Path(tempfile.mkdtemp()) / "c"); O = pathlib.Path(tempfile.mkdtemp())
    r = _run(["--method", "bc", "--data", str(T / "*.npz"), "--out", str(O / "l"), "--epochs", "1", "--spawn-group-loss"], {"OFSI_SPAWNFEAT": "legacy"})
    assert r.returncode != 0 and "--spawn-group-loss REFUSE" in (r.stdout + r.stderr), r.stdout[-800:] + r.stderr[-800:]
    r = _run(["--method", "bc", "--data", str(T / "*.npz"), "--out", str(O / "g"), "--epochs", "1", "--loser-weight", "1", "--spawn-group-loss", "--oversample", "spawn_*=5"], {"OFSI_SPAWNFEAT": "share"})
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]
    rep = json.load(open(O / "g" / "pretrain_report.json")); base = P.Data(str(T / "*.npz"), seed=0)
    assert rep["spawn_group_loss"] and rep["oversample"] == [["spawn_*", 5.0]] and rep["n_val_decisions"] == len(base.va) and rep["val_eps_sha256"] == base.val_eps_sha256 and rep["n_outcome_unknown"] == 40, rep
    assert "x5.0" in r.stdout and "validation NON dupliquee" in r.stdout and "perte de GROUPE spawn" in r.stdout
    r = _run(["--method", "both", "--allow-unknown-provenance", "--data", str(T / "*.npz"), "--out", str(O / "b"), "--epochs", "1", "--loser-weight", "1"], {"OFSI_SPAWNFEAT": "share"})
    assert r.returncode == 0 and "issue INCONNUE" in r.stdout, r.stdout[-1500:] + r.stderr[-1500:]
    h = json.load(open(O / "b" / "pretrain_report.json"))["hist"][0]; assert all(np.isfinite(h[k]) for k in ("train_wm_win", "train_wm_ret", "val_wm_fut")), h


def test_run_bc_spawn_v2_script_static():
    sh = ROOT / "perf/run_bc_spawn_v2.sh"; txt = sh.read_text()
    assert subprocess.run(["bash", "-n", str(sh)]).returncode == 0
    assert "--oversample" in txt and "spawn_x" not in txt.split("# Ne modifie")[1].replace("spawn_x1..x5", "") and "OFSI_SPAWNFEAT=share" in txt and txt.count("ln -s") == 2, "un seul lien vers le shard d'apparition + --oversample"
    assert "spawn_x$i" in (ROOT / "perf/run_bc_spawn.sh").read_text(), "l'ancien script n'est pas modifie"


def test_spawn_regret_metrics():
    from ofsi.rl2.spawn_regret import spawn_metrics, summarize
    legal = np.zeros((3, 64), bool); legal[:, :4] = True; mass = np.zeros((3, 64)); mass[:, :4] = [0.5, 0.2, 0.5, 0.1]; mass[2, :4] = 1e-7
    sc = np.full((3, 64), -5.0); sc[0, :4] = [0, 0, 0, 0]; sc[1, :4] = [0, 3, 0, 0]
    m = spawn_metrics(sc, legal, mass, np.array([2, 0, 0]))
    assert list(m["valid"]) == [True, True, False], "etat legacy exclu"
    assert abs(m["p_masse_max"][0] - 0.5) < 1e-9 and abs(m["p_groupe_etiquette"][0] - 0.5) < 1e-9 and m["regret_argmax"][0] == 0.0
    assert m["masse_choisie"][1] == 0.2 and abs(m["regret_argmax"][1] - 0.3) < 1e-12 and not m["argmax_sur_masse_max"][1]
    s = summarize(m, np.ones(3, bool)); assert s["n"] == 2 and sum(s["calibration"]["effectif_p_masse_max"]) == 2, s


def test_spawn_regret_run_on_checkpoint():
    from ofsi.rl2.spawn_regret import run
    from ofsi.rl2.model import PolicyV2
    from ofsi.rl2 import ckpt
    T = _corpus(pathlib.Path(tempfile.mkdtemp()) / "c"); torch.manual_seed(0); m = PolicyV2(d=32, layers=1, heads=2, ff=64); cp = str(T.parent / "ckpt_latest.pt")
    ckpt.save(cp, {"model": m.state_dict(), "arch": m.arch, "update": 0}, keep=0)
    r = run(str(T / "*.npz"), cp)
    assert r["n_spawn"] == 40 and r["tous"]["n"] == 40 and r["entrainement"]["n"] + r["validation"]["n"] == 40 and 0 <= r["tous"]["p_masse_max_moy"] <= 1 and r["spawnfeat_ckpt"] == "share", r


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]; ok = 0
    for t in tests:
        try: t(); ok += 1; print("PASS", t.__name__, flush=True)
        except Exception as e: print("FAIL", t.__name__, type(e).__name__, str(e)[:1500], flush=True)
    print(f"{ok}/{len(tests)} PASS"); sys.exit(0 if ok == len(tests) else 1)
