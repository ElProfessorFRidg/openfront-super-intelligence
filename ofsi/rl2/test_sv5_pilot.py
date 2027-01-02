"""Tests du lot 2 perception (collecte riche sv5 + tete d'apparition sv5). Script simple PASS/FAIL (pas de pytest).
Usage : PYTHONPATH=. python ofsi/rl2/test_sv5_pilot.py [--offline]     (moteur : environnement de perf/env_perception.sh ; --offline : sans moteur)
Verifie :
  A. STOCKAGE : pack_sv5 / unpack_sv5 aller-retour (masques exacts, flottants a la precision float16 documentee) ;
  B. CONTREFACTUELS : choose_cf deterministe, distinct, valide, choix v5 en tete, un autre ex aequo de masse maximale s'il existe ;
  C. FUITE (tete) : liste blanche d'entrees ; toute cle d'etiquette / de vue future (cf_, lab_, v5_, w5_...) refusee ; la sortie ne depend d'aucune cle hors liste ;
     bras de controle : sortie INDEPENDANTE des entrees sv5 ;
  D. PERMUTATION : candidats permutes -> scores et valeurs permutes a l'identique (tolerance flottante) ;
  E. NON-REGRESSION (tete) : a l'initialisation, scores = scores du reseau de base BIT A BIT (it2b) ;
  F. (moteur) FUITE / DETERMINISME de la collecte : une partie collectee rejouee -> meme empreinte d'observation de decision ; vue de decision sans aucun joueur
     visible (tick 1) alors que la vue future w5 en voit ; etiquettes de valeur absentes de l'observation ;
  G. (moteur) NON-REGRESSION : sans OFSI_SPAWNVIEW, observation d'apparition sans cle sv5 ET agent sv5head refuse ; avec sv5 et une tete a l'initialisation,
     l'agent sv5head joue EXACTEMENT les memes actions que spawngreedy:<base> (apparition + 6 decisions, meme graine de decodage)."""
import sys, os, json, pathlib, subprocess, tempfile, argparse, hashlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
FAILS = []
BASE = os.environ.get("OFSI_SV5_BASE_CKPT", str(ROOT / "runs/_snap/spawn_it2b_last.pt"))


def ok(c, m):
    print(("PASS " if c else "FAIL ") + m, flush=True)
    if not c: FAILS.append(m)


def fake_obs(rng, n=64):
    from ofsi.rl2 import space as S, spawn_view as SV
    o = {"self": rng.random(S.S_DIM).astype(np.float32), "players": np.zeros((S.N_PLAYERS, S.FP), np.float32), "pmask": np.zeros(S.N_PLAYERS, bool), "units": np.zeros((S.N_UNITS, S.FU), np.float32),
         "umask": np.zeros(S.N_UNITS, bool), "atts": np.zeros((S.N_ATT, S.FA), np.float32), "amask": np.zeros(S.N_ATT, bool), "bank": np.zeros((S.NB, S.FC), np.float32), "bmask": np.zeros(S.NB, bool),
         "type_mask": np.zeros(S.NT, bool), "ptr_mask": np.zeros((S.NT, S.NB), bool), "grid": np.zeros((4, S.G, S.G), np.float32)}
    o0 = S.OFF["spawn"][0]; o["bank"][o0:o0 + n, :3] = rng.random((n, 3)); o["bmask"][o0:o0 + n] = True; o["ptr_mask"][S.T["SPAWN"], o0:o0 + n] = rng.random(n) > 0.2; o["type_mask"][S.T["SPAWN"]] = True
    o["sv5_cand"] = (rng.integers(0, 50, (SV.N_SPAWN, SV.FV)) / 50.0).astype(np.float32); o["sv5_cmask"] = np.arange(SV.N_SPAWN) < n
    o["sv5_map"] = (rng.integers(0, 17, (SV.NCH, SV.G, SV.G)) / 16.0).astype(np.float32); o["sv5_map"][0, :, 20:] = 0; o["sv5_glob"] = rng.random(SV.NG).astype(np.float32)
    return o


def t_storage():
    from ofsi.rl2.sv5_collect import pack_sv5, unpack_sv5
    rng = np.random.default_rng(1); obs = [fake_obs(rng) for _ in range(3)]; P = [pack_sv5(o) for o in obs]; sh = {k: np.stack([p[k] for p in P]) for k in P[0]}
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "s.npz"); np.savez_compressed(f, **sh); d = np.load(f); u = [unpack_sv5(d, i) for i in range(3)]
    exact = all(np.array_equal(u[i][k], obs[i][k]) for i in range(3) for k in ("pmask", "umask", "amask", "bmask", "type_mask", "ptr_mask", "sv5_cmask"))
    err = max(float(np.abs(u[i][k] - obs[i][k]).max()) for i in range(3) for k in ("sv5_cand", "sv5_map", "sv5_glob", "bank", "self"))
    ok(exact, "stockage : masques identiques apres aller-retour npz (bits empaquetes)")
    ok(err <= 5e-4, f"stockage : flottants a la precision float16 (ecart max {err:.2e} <= 5e-4 ; valeurs dans [0, 1])")
    ok(set(u[0]) == set(obs[0]), "stockage : memes cles apres aller-retour")


def t_cf():
    import random
    from ofsi.rl2.sv5_collect import choose_cf
    mass = [0.5] * 5 + [0.2] * 10 + [0.5] * 3; valid = [True] * 18; valid[2] = False
    a = choose_cf(18, valid, mass, 0, 4, random.Random("x")); b = choose_cf(18, valid, mass, 0, 4, random.Random("x"))
    ok(a == b and a[0] == 0 and len(set(a)) == 4 and all(valid[i] for i in a), f"contrefactuels : deterministes, distincts, valides, v5 en tete ({a})")
    ok(mass[a[1]] == 0.5 and a[1] != 0, "contrefactuels : 2e candidat = autre ex aequo de masse maximale")
    c = choose_cf(3, [True, True, False], [0.9, 0.1, 0.9], 0, 4, random.Random("y")); ok(c == [0, 1], f"contrefactuels : K borne par les valides ({c})")


def _head(use_sv5=True, seed=0):
    import torch
    from ofsi.rl2.sv5_head import SV5SpawnHead
    torch.manual_seed(seed); h = SV5SpawnHead(n_val=5, use_sv5=use_sv5).eval()
    with torch.no_grad():
        for p in h.delta[2].parameters(): p.normal_(0, 0.5)        # delta non nul pour les tests de permutation / dependance
    return h


def _batch(obs):
    import torch
    from ofsi.rl2.sv5_head import INPUT_KEYS
    return {k: torch.from_numpy(np.stack([o[k] for o in obs])) for k in INPUT_KEYS}


def t_head_leak_perm():
    import torch
    from ofsi.rl2 import space as S
    from ofsi.rl2.sv5_head import INPUT_KEYS, FORBIDDEN_PREFIX
    from ofsi.rl2 import sv5_collect as SC
    ok(not any(k.startswith(FORBIDDEN_PREFIX) for k in INPUT_KEYS), "fuite : aucune cle d'etiquette / vue future / identifiant dans la liste blanche de la tete")
    rng = np.random.default_rng(2); obs = [fake_obs(rng) for _ in range(2)]; h = _head(); b = _batch(obs); bs = torch.randn(2, 64)
    for bad in ("cf_share", "w5_cand", "v5_idx", "lab_x"):
        try: h({**b, bad: torch.zeros(2, 4)}, bs); ok(False, f"fuite : cle {bad} acceptee")
        except KeyError: ok(True, f"fuite : cle {bad} refusee en entree")
    with torch.no_grad():
        s1, v1 = h(b, bs); hc = _head(False); c1, w1 = hc(b, bs)
        b2 = dict(b); b2["sv5_cand"] = torch.rand_like(b["sv5_cand"]); b2["sv5_map"] = torch.rand_like(b["sv5_map"]); b2["sv5_glob"] = torch.rand_like(b["sv5_glob"]); c2, w2 = hc(b2, bs); s2, _ = h(b2, bs)
    ok(torch.equal(c1, c2) and torch.equal(w1, w2), "bras controle : sorties independantes des entrees sv5 (bit a bit)")
    ok(not torch.allclose(s1, s2), "bras sv5 : les entrees sv5 changent les scores (elles sont lues)")
    # permutation des candidats (domaine spawn de la banque, masque SPAWN, lignes sv5, scores de base)
    o0, sz = S.OFF["spawn"]; perm = torch.from_numpy(np.random.default_rng(3).permutation(64))
    bp = dict(b); bk = b["bank"].clone(); bk[:, o0:o0 + sz] = b["bank"][:, o0:o0 + sz][:, perm]; bp["bank"] = bk
    pm = b["ptr_mask"].clone(); pm[:, :, o0:o0 + sz] = b["ptr_mask"][:, :, o0:o0 + sz][:, :, perm]; bp["ptr_mask"] = pm
    bp["sv5_cand"] = b["sv5_cand"][:, perm]; bp["sv5_cmask"] = b["sv5_cmask"][:, perm]
    with torch.no_grad(): sp_, vp_ = h(bp, bs[:, perm])
    legal = b["ptr_mask"][:, S.T["SPAWN"], o0:o0 + sz]
    e1 = float((sp_ - s1[:, perm]).abs()[legal[:, perm]].max()); e2 = float((vp_ - v1[:, perm]).abs()[legal[:, perm]].max())
    ok(e1 < 1e-4 and e2 < 1e-4, f"permutation : scores et valeurs permutes a l'identique (ecarts max {e1:.1e}, {e2:.1e})")
    ok(bool((sp_[~legal[:, perm]] <= -1e8).all()), "masque : candidats illegaux a -1e9 apres permutation")


def t_head_identity_offline():
    """Tete a l'initialisation (delta = 0) : scores = scores du reseau de base, bit a bit, sur des etats d'apparition synthetiques."""
    import torch
    from ofsi.rl2 import ckpt as C
    from ofsi.rl2.sv5_head import SV5SpawnHead, base_spawn_scores, head_inputs
    from ofsi.rl2 import space as S
    if not os.path.exists(BASE): ok(False, f"reseau de base absent : {BASE}"); return
    m = C.build_model(C.load(BASE, "cpu"), "cpu").eval(); rng = np.random.default_rng(4); obs = [fake_obs(rng) for _ in range(3)]
    b = {k: torch.from_numpy(np.stack([o[k] for o in obs])) for k in obs[0]}; bs = base_spawn_scores(m, b)
    torch.manual_seed(0); h = SV5SpawnHead(n_val=5).eval()
    with torch.no_grad(): sc, _ = h(head_inputs(b), bs)
    o0, sz = S.OFF["spawn"]; legal = b["ptr_mask"][:, S.T["SPAWN"], o0:o0 + sz]
    ok(torch.equal(sc[legal], bs[legal]), "non-regression : tete a l'initialisation -> scores IDENTIQUES (bit a bit) au reseau de base sur les candidats legaux")
    ok(torch.equal(sc.argmax(-1), bs.masked_fill(~legal, -1e9).argmax(-1)), "non-regression : argmax identique a spawngreedy:<base>")


# ------------------------------------------------------------------ tests moteur (sous-processus : profil sv5 fixe a l'import)
def _sub(code, **env):
    e = dict(os.environ); e.update({"PYTHONPATH": str(ROOT), "OMP_NUM_THREADS": "1"}); e.update({k: str(v) for k, v in env.items() if v is not None})
    for k, v in env.items():
        if v is None: e.pop(k, None)
    r = subprocess.run([sys.executable, "-c", code], env=e, capture_output=True, text=True, timeout=3600, cwd=str(ROOT))
    if r.returncode != 0: print(r.stdout[-2000:], r.stderr[-3000:])
    return r


CODE_F = r'''
import json, numpy as np, tempfile, pathlib
from ofsi.rl2 import sv5_collect as SC, spawn_view as SV
from ofsi.rl2.env2 import Session
td = pathlib.Path(tempfile.mkdtemp(prefix="sv5t_"))
r = SC.job((7, {"map": "Britannia", "bots": 20, "difficulty": "Medium", "overtime": True}, 2, 10))
assert "row" in r, r
s = Session(20, 60); o = s.start({"map": "Britannia", "bots": 20, "difficulty": "Medium", "overtime": True}, "sv5pilot-train-7"); d2 = SC.obs_digest(o); vis = list(s.sv5["visible"]); s.close()
m = r["man"]; row = r["row"]
print(json.dumps({"digest_ok": d2 == m["obs_sha256"], "branches_ok": m["obs_identique_toutes_branches"], "acc_ok": all(m["accepte_egal_impose"]), "vis_tick1": vis, "w5": m["w5_visibles"],
  "labels_in_obs": [k for k in o if k.startswith(("cf_", "w5_", "v5_", "lab_"))], "row_keys_cf": sorted(k for k in row if k.startswith("cf_")), "share": m["share_h"]}))
'''

CODE_G_OFF = r'''
import json
from ofsi.rl2.env2 import Session
s = Session(20, 60); o = s.start({"map": "Britannia", "bots": 20, "difficulty": "Medium"}, "sv5pilot-tech-g"); s.close()
err = None
try:
    from ofsi.rl2.league import make_agent; make_agent("sv5head:argmax:/nonexistant.pt")
except Exception as e: err = str(e)
print(json.dumps({"sv5_keys": [k for k in o if k.startswith("sv5_")], "agent_err": err}))
'''

CODE_G_ON = r'''
import json, sys, torch, tempfile, os
from ofsi.rl2 import ckpt as C
from ofsi.rl2.sv5_head import SV5SpawnHead, save_head
from ofsi.rl2.env2 import Session
from ofsi.rl2.league import make_agent
base = sys.argv[1] if len(sys.argv) > 1 else os.environ["BASE"]
td = tempfile.mkdtemp(prefix="sv5g_"); hp = os.path.join(td, "h.pt"); torch.manual_seed(0); save_head(hp, SV5SpawnHead(n_val=5), base, C.sha(base))
def run(spec):
    ag = make_agent(spec, seed=1234, isolate=True); s = Session(20, 60); obs = s.start({"map": "Britannia", "bots": 20, "difficulty": "Medium"}, "sv5pilot-tech-g2"); out = []
    for i in range(7):
        if obs is None: break
        st, costs, cands = s.cur; was = bool(st.get("spawnPhase")); a = ag.act(obs, st, costs, cands); out.append([list(map(int, x)) for x in a]); s.apply(a)
        if was: s.spawn_wait()
        obs = s.observe()
    s.close(); return out, getattr(ag, "log", None)
a, la = run("sv5head:argmax:" + hp); b, _ = run("spawngreedy:" + base)
print(json.dumps({"same": a == b, "a": a[:2], "b": b[:2], "log": la}))
'''


def t_engine():
    r = _sub(CODE_F, OFSI_SPAWNVIEW="v5")
    if r.returncode != 0: ok(False, "collecte : job moteur en erreur"); return
    j = json.loads(r.stdout.strip().splitlines()[-1])
    ok(j["digest_ok"], "fuite/determinisme : partie rejouee -> meme empreinte d'observation de decision que la collecte")
    ok(j["branches_ok"] and j["acc_ok"], "collecte : etat de decision identique dans toutes les branches ; tuile imposee = tuile acceptee par le moteur")
    ok(sum(j["vis_tick1"]) == 0 and sum(j["w5"]) > 0, f"fuite : vue de decision sans joueur visible {j['vis_tick1']} alors que la vue future w5 en voit {j['w5']} (stockee a part, interdite en entree)")
    ok(not j["labels_in_obs"] and j["row_keys_cf"], f"fuite : aucune etiquette dans l'observation ; etiquettes stockees sous cf_* ({len(j['row_keys_cf'])} cles)")
    r = _sub(CODE_G_OFF, OFSI_SPAWNVIEW=None)
    if r.returncode != 0: ok(False, "non-regression OFF : erreur"); return
    j = json.loads(r.stdout.strip().splitlines()[-1])
    ok(j["sv5_keys"] == [], "non-regression : sans OFSI_SPAWNVIEW, aucune cle sv5 dans l'observation d'apparition")
    ok(j["agent_err"] is not None and "OFSI_SPAWNVIEW" in j["agent_err"], f"non-regression : agent sv5head refuse sans OFSI_SPAWNVIEW=v5 ({(j['agent_err'] or '')[:80]})")
    r = _sub(CODE_G_ON, OFSI_SPAWNVIEW="v5", BASE=BASE)
    if r.returncode != 0: ok(False, "non-regression ON : erreur"); return
    j = json.loads(r.stdout.strip().splitlines()[-1])
    ok(j["same"], f"non-regression : sv5head (tete a l'initialisation) = spawngreedy:<base> sur apparition + 6 decisions (meme graine) ; log {j['log'] and j['log'].get('indice_choisi')}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--offline", action="store_true"); a = ap.parse_args()
    import time; t0 = time.time(); import torch; torch.set_num_threads(1)
    os.environ.setdefault("OFSI_SPAWNVIEW", "v5")
    t_storage(); t_cf(); t_head_leak_perm(); t_head_identity_offline()
    if not a.offline: t_engine()
    print(f"\n{'OK' if not FAILS else 'ECHEC'} : {len(FAILS)} echec(s) ; {time.time() - t0:.0f} s")
    sys.exit(1 if FAILS else 0)
