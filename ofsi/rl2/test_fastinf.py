"""Preuve d'identite de la voie d'inference rapide (OFSI_FASTINF, OFSI_PACKENC) contre la voie historique, sur observations REELLES (moteur officiel, plusieurs cartes, graines fixes).
Gestion du RNG : chaque comparaison re-seme torch (manual_seed) a l'identique avant la voie A et la voie B ; les deux voies appellent sample() dans le MEME ordre sur des distributions
de MEMES formes, donc consomment le flux RNG identiquement : des logits identiques bit a bit => tirages identiques. Pour PACKENC (non bit a bit) on mesure l'ecart max des logits/valeurs
et le taux d'actions identiques sous meme graine.
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share python ofsi/rl2/test_fastinf.py [CKPT]   (sans CKPT : reseau aleatoire graine 0)"""
import sys, os, pathlib, hashlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
import torch
from ofsi.rl2 import model as Mo, space as S
from ofsi.rl2 import ckpt as C

CKPT = sys.argv[1] if len(sys.argv) > 1 else None
MAPS = [("World", 100, 60), ("Europe", 20, 60), ("Britannia", 100, 60)]
KEYS = ("types", "ptrs", "params", "logp", "entropy", "value", "type_probs0", "param_logits", "ptr_scores")
_OBS = None; ok = []


def check(name, cond, extra=""):
    ok.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (" " + extra if extra else ""), flush=True)


def build():
    if CKPT: return C.build_model(C.load(CKPT, "cpu"), "cpu").eval()
    torch.manual_seed(0); return Mo.PolicyV2().eval()


def flags(fast, pack, pack_train=False):
    Mo.FASTINF, Mo.PACKENC, Mo.PACKENC_TRAIN = fast, pack, pack_train


def obs_hash(o):
    h = hashlib.sha256()
    for k in sorted(o): h.update(k.encode()); h.update(np.ascontiguousarray(o[k]).tobytes())
    return h.hexdigest()


def play(m, fast, pack, cfg, seed, n):
    """Partie reelle conduite par le reseau (echantillonne, graine torch 0) : retourne la trace (hash obs, actions, recompense de faconnage, tick) et les observations."""
    from ofsi.rl2.env2 import Session
    from ofsi.rl2.vecenv2 import potential
    flags(fast, pack); torch.manual_seed(0); sess = Session(20, n + 50); obs = sess.start(cfg, seed); tr = []; O = []; pot = 0.0
    try:
        for _ in range(n):
            if obs is None: break
            O.append(obs)
            with Mo.infer_ctx(): out = m.act(Mo.collate([obs], "cpu"))
            acts = [(int(out["types"][0, k]), int(out["ptrs"][0, k]), int(out["params"][0, k])) for k in range(S.M_SUB)]
            acts = acts[:next((k for k, a in enumerate(acts) if a[0] == S.T["STOP"]), S.M_SUB)]
            was = bool(sess.cur[0].get("spawnPhase")); r = sess.apply(acts)
            if was: sess.spawn_wait(); r = sess.last
            st = r["state"]; p = potential(st) if not st.get("spawnPhase") else 0.0
            tr.append((obs_hash(obs), acts, round(p - pot, 12), r.get("tick"), r.get("winner"))); pot = p
            if r.get("winner") is not None or "self" not in st: break
            obs = sess.observe()
    finally:
        sess.close()
    return tr, O


def act_with(m, batch, fast, pack, seed=123, greedy=False):
    flags(fast, pack); torch.manual_seed(seed)
    with Mo.infer_ctx(): return m.act(Mo.collate(batch, "cpu"), greedy=greedy)


def collect():
    global _OBS
    if _OBS is None:
        m = build(); _OBS = {}
        for mp, bots, n in MAPS:
            _OBS[mp] = play(m, False, False, {"map": mp, "bots": bots, "difficulty": "Medium", "overtime": True}, f"fastinf-{mp}", n)
    return _OBS


def test_fastinf_trajectory_bitexact():
    """Partie complete (moteur reel) : observations, actions et recompenses IDENTIQUES entre voie historique et OFSI_FASTINF=1."""
    m = build(); ref = collect()
    for mp, bots, n in MAPS:
        for fast, pack in ((True, False), (True, True)):
            tr, _ = play(m, fast, pack, {"map": mp, "bots": bots, "difficulty": "Medium", "overtime": True}, f"fastinf-{mp}", n)
            check(f"trajectoire FASTINF={int(fast)} PACKENC={int(pack)} identique {mp}:{bots} ({len(tr)} decisions)", tr == ref[mp][0] and len(tr) > 10)
    flags(False, False)


def test_fastinf_outputs_bitexact():
    """Toutes les sorties de model.act (logits, logp, entropie, valeur, tirages) egales bit a bit, batch 1 et batch 4, echantillonne et glouton."""
    m = build(); obs = [o for mp in collect() for o in collect()[mp][1]]
    bad = 0; n = 0
    for bs in (1, 4):
        for i in range(0, len(obs) - bs + 1, bs):
            for greedy in (False, True):
                a = act_with(m, obs[i:i + bs], False, False, seed=i, greedy=greedy); b = act_with(m, obs[i:i + bs], True, False, seed=i, greedy=greedy); n += 1
                bad += not all(torch.equal(a[k], b[k]) for k in KEYS)
    check(f"sorties FASTINF bit a bit ({n} appels, batch 1 et 4)", bad == 0, f"differences={bad}")
    flags(False, False)


def test_packenc_tolerance():
    """PACKENC : ecart max des logits/valeurs (tolerance documentee 1e-4 absolue sur les logits non masques) et actions identiques sous meme graine."""
    m = build(); obs = [o for mp in collect() for o in collect()[mp][1]]
    dmax = 0.0; same = 0; n = 0
    for bs in (1, 4):
        for i in range(0, len(obs) - bs + 1, bs):
            a = act_with(m, obs[i:i + bs], False, False, seed=i); b = act_with(m, obs[i:i + bs], False, True, seed=i); n += 1
            same += all(torch.equal(a[k], b[k]) for k in ("types", "ptrs", "params"))
            for k in ("value", "type_probs0"):
                dmax = max(dmax, float((a[k] - b[k]).abs().max()))
            pl = a["param_logits"]; dmax = max(dmax, float((pl - b["param_logits"]).abs().max()))
            sc = a["ptr_scores"]; msk = sc > -1e8; dmax = max(dmax, float((sc - b["ptr_scores"])[msk].abs().max()) if msk.any() else 0.0)
    print(json.dumps({"packenc_ecart_max": dmax, "actions_identiques": same, "appels": n}), flush=True)
    check(f"PACKENC ecart max {dmax:.2e} <= 1e-4 et actions identiques {same}/{n}", dmax <= 1e-4 and same == n)
    flags(False, False)


def test_packenc_train_grads():
    """OFSI_PACKENC=2 (apprentissage) : NON bit a bit (mesure : ecart de gradient ~1e-4 absolu) -> le test VERIFIE qu'il reste HORS defaut et RAPPORTE l'ecart.
    Comparaison : pertes et gradients (teacher forcing, mode train, comme ppo2/pretrain) compares a la voie historique ; batchs de 16 etats reels melanges des 3 cartes."""
    m = build(); m.train(); obs = [o for mp in collect() for o in collect()[mp][1]]
    rng = np.random.default_rng(0); dl = dg = 0.0; n = 0; exact = 0
    for _ in range(8):
        idx = rng.choice(len(obs), 16, replace=False); batch = [obs[i] for i in idx]
        flags(False, False); torch.manual_seed(0)
        with torch.no_grad(): act = m.act(Mo.collate(batch, "cpu"))
        acts = {k: act[k] for k in ("types", "ptrs", "params")}; res = []
        for pt in (False, True):
            flags(False, pt, pt); m.zero_grad(set_to_none=True); o = m.act(Mo.collate(batch, "cpu"), actions=acts)
            loss = -o["logp"].mean() + 0.5 * o["value"].pow(2).mean() - 0.01 * o["entropy"].mean(); loss.backward()
            res.append((loss.detach().clone(), {k: p.grad.detach().clone() for k, p in m.named_parameters() if p.grad is not None}))
        (l0, g0), (l1, g1) = res; n += 1
        dl = max(dl, float((l0 - l1).abs())); dg = max(dg, max(float((g0[k] - g1[k]).abs().max()) for k in g0))
        exact += bool(torch.equal(l0, l1) and set(g0) == set(g1) and all(torch.equal(g0[k], g1[k]) for k in g0))
    flags(False, False); print(json.dumps({"packenc_train_ecart_perte": dl, "ecart_grad_max": dg, "lots_bit_a_bit": exact, "lots": n}), flush=True)
    check(f"PACKENC=2 NON identique (ecart perte {dl:.2e}, grad {dg:.2e}, bit a bit {exact}/{n}) => reste desactive par defaut", os.environ.get("OFSI_PACKENC", "0") != "2" and not Mo.PACKENC_TRAIN)
    flags(False, False); m.eval()


def test_infer_threads():
    """OFSI_INFER_THREADS (ppo2) : l'inference sans gradient donne des sorties IDENTIQUES bit a bit a 1, 2 et 4 threads torch (batch 1, 4, 16), voies historique et rapide."""
    m = build(); obs = [o for mp in collect() for o in collect()[mp][1]]; th0 = torch.get_num_threads(); bad = 0; n = 0
    for fast, pack in ((False, False), (True, True)):
        for bs in (1, 4, 16):
            for i in range(0, min(len(obs), 96) - bs + 1, bs):
                ref = None
                for th in (1, 2, 4):
                    torch.set_num_threads(th); o = act_with(m, obs[i:i + bs], fast, pack, seed=i)
                    if ref is None: ref = o
                    else: n += 1; bad += not all(torch.equal(ref[k], o[k]) for k in KEYS)
    torch.set_num_threads(th0); flags(False, False)
    check(f"inference identique a 1/2/4 threads ({n} comparaisons)", bad == 0, f"differences={bad}")


if __name__ == "__main__":
    torch.set_num_threads(1)
    test_fastinf_outputs_bitexact(); test_packenc_tolerance(); test_packenc_train_grads(); test_infer_threads(); test_fastinf_trajectory_bitexact()
    print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
