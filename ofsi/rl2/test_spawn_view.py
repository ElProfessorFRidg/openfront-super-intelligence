"""Tests de la perception pre-apparition sv5 (OPT-IN, OFSI_SPAWNVIEW=v5). Script simple PASS/FAIL (pas de pytest).
Usage : PYTHONPATH=. python ofsi/rl2/test_spawn_view.py [--quick] [--bench NorthAmerica:100,Europe:100]
  (moteur officiel requis : lance des demons via ofsi.client ; sous-processus pour les profils v3/v4 ; 1 fil torch ; aucune partie complete jouee)
Verifie :
  0. contrat hors moteur : dimensions, normalisation dans [0,1], « inconnu » distinct de « zero » ;
  1. ORACLE : chaque entier de `spawn_view` (lignes candidats + trame) est recalcule EXACTEMENT par une implementation Python independante qui ne lit que les
     entrees AUTORISEES (`spawn_raw` : terrain, proprietaires visibles, type et tuile d'apparition des joueurs visibles) — tick 1 (personne n'est apparu) et tick 5
     (bots et nations apparus) ; donc aucune autre information (RNG, positions futures, manifeste) ne peut influencer la vue ;
  2. FUITE : au tick 1, (a) aucun joueur visible et part inconnue = 1 alors que la configuration annonce des bots/nations ; (b) deux graines differentes donnent des
     lignes IDENTIQUES (rien ne transpire des tirages de la partie) ; (c) canal `prior` (manifeste) nul et absent sans opt-in ; (d) Session reutilisee A -> B :
     cles sv5 identiques a une Session neuve B (analogue STR-046) ;
  3. PERMUTATION : candidats permutes -> lignes permutees a l'identique, trame identique ;
  4. NON-REGRESSION : pour OFSI_OBS=v3 et v4, env2 du depot de BASE (git show) et env2 courant (sv5 OFF puis ON) : toutes les cles existantes identiques (sha256)
     a l'apparition, apres apparition et apres une decision, et empreinte du snapshot COMPLET du moteur identique (spawn_view est en lecture seule) ;
  5. OPTION WAIT (bras distinct) : decision apres k ticks, candidats occupes retires, joueurs visibles > 0, apparition acceptee par le moteur ;
  6. COUT : millisecondes par appel (adaptateur) et par construction Python, taille JSON."""
import sys, os, pathlib, json, subprocess, tempfile, hashlib, time, argparse, random, importlib.util
from collections import deque
ROOT = pathlib.Path(__file__).resolve().parents[2]
PY = sys.executable
BASE = os.environ.get("OFSI_SV5_BASE", "70763ea")          # revision de base de la branche (env2.py de reference)
MAP, BOTS = "Onion", 20
FAILS = []


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond: FAILS.append(msg)


def _env(**kw):
    e = dict(os.environ); e.update({"OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "PYTHONPATH": str(ROOT)}); e.update({k: str(v) for k, v in kw.items()})
    for k in [k for k, v in kw.items() if v is None]: e.pop(k, None)
    return e


# ============================================================== oracle independant (numpy + BFS Python), entrees autorisees seulement
def _dec(b, dt, W, H):
    import base64, numpy as np
    return np.frombuffer(base64.b64decode(b), dt).reshape(H, W)


def _label(mask):
    """Etiquettes 4-connexes -> (comp [H,W] int, sizes list)."""
    import numpy as np
    H, W = mask.shape; comp = -np.ones((H, W), np.int64); sizes = []
    for y in range(H):
        for x in range(W):
            if not mask[y, x] or comp[y, x] >= 0: continue
            cid = len(sizes); n = 0; dq = [(y, x)]; comp[y, x] = cid
            while dq:
                cy, cx = dq.pop(); n += 1
                for ny, nx in ((cy, cx + 1), (cy, cx - 1), (cy + 1, cx), (cy - 1, cx)):
                    if 0 <= ny < H and 0 <= nx < W and mask[ny, nx] and comp[ny, nx] < 0: comp[ny, nx] = cid; dq.append((ny, nx))
            sizes.append(n)
    return comp, sizes


def _bfs(srcs, pas, cap):
    import numpy as np
    H, W = pas.shape; d = np.full((H, W), cap + 1, np.int64); dq = deque()
    for (y, x) in srcs:
        if d[y, x] > 0: d[y, x] = 0; dq.append((y, x))
    while dq:
        y, x = dq.popleft(); di = d[y, x]
        if di >= cap: continue
        for ny, nx in ((y, x + 1), (y, x - 1), (y + 1, x), (y - 1, x)):
            if 0 <= ny < H and 0 <= nx < W and pas[ny, nx] and d[ny, nx] > di + 1: d[ny, nx] = di + 1; dq.append((ny, nx))
    return d


class Oracle:
    def __init__(self, raw, SV):
        import numpy as np
        self.SV = SV; W, H = raw["W"], raw["H"]; self.W, self.H = W, H
        self.land = _dec(raw["land"], np.uint8, W, H).astype(bool); self.pas = _dec(raw["pass"], np.uint8, W, H).astype(bool)
        self.shore = _dec(raw["shore"], np.uint8, W, H).astype(bool); self.osh = _dec(raw["oshore"], np.uint8, W, H).astype(bool)
        self.terr = _dec(raw["terr"], np.uint8, W, H); self.ocean = _dec(raw["ocean"], np.uint8, W, H).astype(bool); own = _dec(raw["own"], np.int32, W, H)
        ptype = {p["sid"]: p["type"] for p in raw["players"]}
        self.ownT = [np.zeros((H, W), bool) for _ in range(3)]
        for sid, t in ptype.items(): self.ownT[t] |= (own == sid)
        self.owned = (own > 0) & self.land
        self.sp = [(p["type"], p["spawn"] % W, p["spawn"] // W) for p in raw["players"] if p["spawn"] is not None]
        self.lcomp, self.lsize = _label(self.land); self.wcomp, self.wsize = _label(~self.land)
        self.coast = _bfs([tuple(v) for v in np.argwhere(self.shore)], self.land, SV.COAST_MAX)
        srcs = [tuple(v) for v in np.argwhere(self.owned & self.pas)]
        self.dOwn = _bfs(srcs, self.pas, SV.GEO_MAX) if srcs else None
        # connectivite maritime
        lmW, wLm = {}, {}
        for y, x in np.argwhere(self.land):
            for ny, nx in ((y, x + 1), (y, x - 1), (y + 1, x), (y - 1, x)):
                if 0 <= ny < H and 0 <= nx < W and not self.land[ny, nx]:
                    lc, wc = int(self.lcomp[y, x]), int(self.wcomp[ny, nx]); lmW.setdefault(lc, set()).add(wc); wLm.setdefault(wc, set()).add(lc)
        wOcean = set(int(c) for c in self.wcomp[self.ocean])
        self.reach = {}
        for lc, ws in lmW.items():
            oth = set(o for wc in ws for o in wLm[wc] if o != lc and self.lsize[o] >= 40)
            self.reach[lc] = (len(oth), sum(self.lsize[o] for o in oth), max(self.wsize[wc] for wc in ws), int(any(wc in wOcean for wc in ws)))

    def _box(self, a, x, y, r):
        return int(a[max(0, y - r):min(self.H, y + r + 1), max(0, x - r):min(self.W, x + r + 1)].sum())

    def row(self, t):
        SV, W, H = self.SV, self.W, self.H; x, y = t % W, t // W; out = []
        lc = int(self.lcomp[y, x]); rc = self.reach.get(lc, (0, 0, 0, 0))
        out += [int(self.land[y, x]), int(self.terr[y, x]), int(self.shore[y, x]), int(self.osh[y, x]), self.lsize[lc] if lc >= 0 else 0, int(self.coast[y, x])]
        for r in SV.R_WIN: out += [self._box(self.land, x, y, r), (min(W, x + r + 1) - max(0, x - r)) * (min(H, y + r + 1) - max(0, y - r))]
        out += list(rc)
        for r in SV.R_WIN:
            for k in range(3): out.append(self._box(self.ownT[k], x, y, r))
        for r in SV.R_WIN:
            for k in range(3): out.append(sum(1 for (tp, px, py) in self.sp if tp == k and abs(px - x) <= r and abs(py - y) <= r))
        for k in range(3): out.append(min([(px - x) ** 2 + (py - y) ** 2 for (tp, px, py) in self.sp if tp == k] or [SV.BIG]))
        out += [int(self.owned[y, x]), int(self.dOwn[y, x]) if self.dOwn is not None else SV.GEO_MAX + 1]
        G = SV.G_DEPTH; acc = [0] * len(G); unc = [0] * len(G); quad = [0, 0, 0, 0]; DM = G[-1]
        if self.pas[y, x] and not self.owned[y, x]:
            seen = {(y, x): 0}; dq = deque([(y, x)])
            while dq:
                ay, ax = dq.popleft(); da = seen[(ay, ax)]; free = self.dOwn is None or da < self.dOwn[ay, ax]
                for k, g in enumerate(G):
                    if da <= g: acc[k] += 1; unc[k] += int(free)
                if free and da <= DM:
                    dx, dy = ax - x, ay - y
                    if dx or dy:
                        if dx > 0 and abs(dy) <= dx: quad[0] += 1
                        elif dy < 0 and abs(dx) <= -dy: quad[1] += 1
                        elif dx < 0 and abs(dy) <= -dx: quad[2] += 1
                        else: quad[3] += 1
                if da >= DM: continue
                for ny, nx in ((ay, ax + 1), (ay, ax - 1), (ay + 1, ax), (ay - 1, ax)):
                    if 0 <= ny < H and 0 <= nx < W and (ny, nx) not in seen and self.pas[ny, nx] and not self.owned[ny, nx]: seen[(ny, nx)] = da + 1; dq.append((ny, nx))
        return out + acc + unc + quad

    def raster(self, tiles, size=32):
        import numpy as np
        W, H = self.W, self.H; blk = max(1, -(-max(W, H) // size)); gw, gh = -(-W // blk), -(-H // blk); NC = len(self.SV.RCH)
        r = np.zeros((gh, gw, NC), np.int64); cy = (np.arange(H) // blk)[:, None].repeat(W, 1); cx = (np.arange(W) // blk)[None, :].repeat(H, 0)
        def add(ch, m): np.add.at(r[:, :, ch], (cy[m], cx[m]), 1)
        add(0, np.ones((H, W), bool)); add(1, self.land); add(2, self.land & self.shore); add(3, self.land & (self.terr == 1)); add(4, self.land & (self.terr == 2))
        add(5, ~self.land & self.ocean); add(6, ~self.land & ~self.ocean)
        for k in range(3): add(7 + k, self.land & self.ownT[k])
        for t in tiles: r[(t // W) // blk, (t % W) // blk, 10] += 1
        return r.reshape(-1).tolist()


# ============================================================== tests moteur (dans ce processus)
def _engine():
    from ofsi.client import OFEnvProc
    return OFEnvProc()


def _reset(e, seed, bots=BOTS, m=MAP):
    return e.reset(map=m, seed=seed, agents=1, difficulty="Medium", nations="default", bots=bots)


def test_contract():
    import numpy as np
    from ofsi.rl2 import spawn_view as SV
    ok(len(SV.FEATS) == SV.FV and len(set(SV.FEATS)) == SV.FV, f"contrat : {SV.FV} caracteristiques nommees, uniques ; ligne brute {SV.RAW_LEN} entiers")
    rng = random.Random(0)
    v = {"W": 512, "H": 512, "landTotal": 100000, "tick": 1, "spawnPhase": True, "visible": [0, 0, 0], "expected": [3, 20, None]}
    row = [rng.randint(0, 50) for _ in range(SV.RAW_LEN)]
    f0 = SV.cand_features(row, v); v2 = dict(v, visible=[3, 20, 0]); f1 = SV.cand_features(row, v2)
    ok(bool(np.all(f0[-3:] == [1, 1, 1])) and bool(np.all(f1[-3:] == [0, 0, 1])), "inconnu != zero : part inconnue 1 (personne n'est apparu) / 0 (tout est visible) ; humains : effectif non annonce -> inconnu")
    g0, g1 = SV.glob_features(v), SV.glob_features(v2)
    ok(g0[SV.GLOB.index("nothing_visible")] == 1 and g1[SV.GLOB.index("nothing_visible")] == 0, "global : indicateur « rien de visible » distinct des comptes")


def test_oracle_and_leak(quick=False):
    import numpy as np
    from ofsi.rl2 import spawn_view as SV
    e = _engine(); _reset(e, "sv5-oracle-1")
    c = e.spawn_candidates(stride=10, min_tiles=40); rng = random.Random(1); rng.shuffle(c); tiles = sorted(c[:12 if quick else 24])
    W = e.call("spawn_raw")["v"]["W"]
    tiles += [0, W * 3 + 5]                                     # bord de carte / eau eventuelle : la ligne doit rester definie
    for extra in (0, 4):
        if extra: e.step(extra)
        raw = e.call("spawn_raw")["v"]; v = e.call("spawn_view", tiles=tiles)["v"]
        o = Oracle(raw, SV)
        bad = [i for i, t in enumerate(tiles) if o.row(t) != v["rows"][i]]
        ok(not bad, f"oracle tick {v['tick']} : {len(tiles)} lignes candidates identiques a l'oracle independant (ecarts : {bad[:3]})")
        ok(o.raster(tiles) == v["raster"]["data"], f"oracle tick {v['tick']} : trame {v['raster']['gh']}x{v['raster']['gw']}x{len(SV.RCH)} identique")
        if extra == 0:
            ok(v["visible"] == [0, 0, 0] and (v["expected"][1] or 0) == BOTS and SV.unknown_frac(v)[:2] == [1.0, 1.0],
               f"fuite : tick {v['tick']} aucun joueur visible ({v['visible']}) alors que {v['expected']} sont annonces -> part inconnue 1")
            ok(v["prior"] is None and sum(v["raster"]["data"][11::len(SV.RCH)]) == 0, "fuite : canal manifeste (prior) absent et nul sans opt-in")
            vis0 = v
        else:
            ok(v["visible"][1] > 0, f"tick {v['tick']} : bots visibles {v['visible']}")
            k0 = 6 + 2 * len(SV.R_WIN) + 4; dyn = [r for r in v["rows"] if sum(r[k0:k0 + 15]) > 0 and r[k0 + 34] <= SV.GEO_MAX]
            unc_lt = [r for r in v["rows"] if r[-8 + 3] < r[-12 + 3]]
            ok(len(dyn) > 0 and len(unc_lt) > 0, f"oracle non trivial au tick {v['tick']} : {len(dyn)} lignes avec territoires visibles en fenetre et distance terrestre finie, {len(unc_lt)} avec aire disputee (non disputee < accessible)")
            occ = SV.occupied(v); ok(all(bool(r[SV._RS + 30 + 3]) == occ[i] for i, r in enumerate(v["rows"])), "colonne `occupied` lue au bon indice")
    # (b) graine differente, meme tick 1 : lignes identiques (rien ne depend des tirages de la partie)
    e2 = _engine(); _reset(e2, "sv5-oracle-2-autre-graine"); v2 = e2.call("spawn_view", tiles=tiles)["v"]
    ok(v2["rows"] == vis0["rows"] and v2["raster"] == vis0["raster"], f"fuite : tick {v2['tick']} (avant toute apparition), deux graines differentes -> vues identiques (aucune information des tirages)")
    # PERMUTATION
    perm = list(range(len(tiles))); random.Random(7).shuffle(perm)
    vp = e2.call("spawn_view", tiles=[tiles[i] for i in perm])["v"]
    ok(all(vp["rows"][k] == v2["rows"][perm[k]] for k in range(len(perm))) and vp["raster"] == v2["raster"], "permutation des candidats : lignes permutees a l'identique, trame identique")
    bp = SV.build(vp, len(perm)); b0 = SV.build(v2, len(perm))
    ok(np.array_equal(bp["sv5_cand"][:len(perm)], b0["sv5_cand"][perm]) and np.array_equal(bp["sv5_map"], b0["sv5_map"]), "permutation : caracteristiques normalisees equivariantes")
    # prior opt-in : canal separe, ne touche aucune autre valeur
    vpr = e2.call("spawn_view", tiles=tiles, prior=True)["v"]
    NC = len(SV.RCH); d0, d1 = vis0["raster"]["data"], vpr["raster"]["data"]
    ok(vpr["rows"] == vis0["rows"] and all(d0[i] == d1[i] for i in range(len(d0)) if i % NC != 11) and vpr["prior"] is not None,
       f"prior opt-in : seul le canal `prior` change ({len(vpr['prior'] or [])} cellules de nations du manifeste)")
    # COUT (petite carte)
    t = time.perf_counter(); vv = e2.call("spawn_view", tiles=c[:64])["v"]; rt = (time.perf_counter() - t) * 1000
    t = time.perf_counter(); SV.build(vv, 64); bt = (time.perf_counter() - t) * 1000
    print(f"INFO cout {MAP} {vv['W']}x{vv['H']} 64 candidats : adaptateur {vv['ms']} ms, aller-retour {rt:.1f} ms, construction Python {bt:.1f} ms, JSON {len(json.dumps(vv))} o")
    e.close(); e2.close()


# ============================================================== sous-processus : Session env2 (base / courant), profils v3/v4
def _first_spawn(o):
    import numpy as np
    from ofsi.rl2 import space as S
    p = np.flatnonzero(o["ptr_mask"][S.T["SPAWN"]]); return int(p[0])


def _ohash(o, keys=None):
    import numpy as np
    h = hashlib.sha256()
    for k in sorted(keys or o): h.update(k.encode()); h.update(np.ascontiguousarray(o[k]).tobytes())
    return h.hexdigest()


def cmd_session(a):
    """Rejoue apparition + attente + 1 decision (STOP) avec env2 de BASE (a.impl=base) ou courant ; ecrit les empreintes."""
    from ofsi.rl2 import space as S
    if a.impl == "base":
        src = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE}:ofsi/rl2/env2.py"], capture_output=True, text=True, check=True).stdout
        p = pathlib.Path(a.out).with_suffix(".env2_base.py"); p.write_text(src)
        spec = importlib.util.spec_from_file_location("env2_base", p); E = importlib.util.module_from_spec(spec); spec.loader.exec_module(E)
    else:
        from ofsi.rl2 import env2 as E
    res = {"steps": []}
    def rec(tag, o, s):
        res["steps"].append({"tag": tag, "keys": sorted(o), "h": {k: _ohash(o, [k]) for k in o}, "snap": s.e.call("snaphash")["sha"]})
    if a.reuse:                                          # Session reutilisee : une autre carte d'abord
        s = E.Session(decide_every=20); s.start({"map": "Pangaea", "difficulty": "Medium", "bots": 10}, "sv5-reuse-A"); s.apply([(S.T["SPAWN"], _first_spawn(s.observe()), None)]); s.spawn_wait(); s.apply([]); s.observe()
    else:
        s = E.Session(decide_every=20)
    o = s.start({"map": MAP, "difficulty": "Medium", "bots": BOTS}, a.seed); rec("spawn", o, s)
    if a.reuse: res["sv5"] = {k: o[k].tolist() for k in o if k.startswith("sv5_")}
    ptr = _first_spawn(o); tile = s.cur[2]["spawn"][ptr - S.OFF["spawn"][0]][3]; res["chosen_tile"] = tile
    s.apply([(S.T["SPAWN"], ptr, None)]); o = s.spawn_wait(); rec("after_spawn", o, s)
    s.apply([]); o = s.observe(); rec("decision1", o, s)
    me = [p for p in s.e.result()["players"] if p["clientID"] == s.cid]; res["spawn_accepted"] = me[0]["spawnTile"] if me else None
    if hasattr(s, "sv5") and s.sv5 is not None: res["sv5_visible"] = s.sv5["visible"]; res["n_cands"] = len(s.spawn_cands)
    s.close(); pathlib.Path(a.out).write_text(json.dumps(res))


def _run_session(tmp, tag, impl, obs, sv=None, wait=None, reuse=False, seed="sv5-nonreg-1"):
    out = tmp / f"{tag}.json"
    env = _env(OFSI_OBS=obs, OFSI_FRACS="fine", OFSI_SPAWNVIEW=sv, OFSI_SPAWNVIEW_WAIT=wait)
    r = subprocess.run([PY, __file__, "session", "--impl", impl, "--out", str(out), "--seed", seed] + (["--reuse"] if reuse else []), env=env, capture_output=True, text=True, timeout=900)
    if r.returncode: print(r.stderr[-3000:]); raise SystemExit(f"sous-processus {tag} en echec")
    return json.loads(out.read_text())


def test_nonreg(tmp, profiles):
    for obs in profiles:
        base = _run_session(tmp, f"base_{obs}", "base", obs)
        off = _run_session(tmp, f"off_{obs}", "cur", obs)
        on = _run_session(tmp, f"on_{obs}", "cur", obs, sv="v5")
        same_off = all(b["keys"] == c["keys"] and b["h"] == c["h"] and b["snap"] == c["snap"] for b, c in zip(base["steps"], off["steps"]))
        ok(same_off and len(base["steps"]) == 3, f"non-regression OFSI_OBS={obs}, sv5 OFF : 3 observations (apparition, apres apparition, decision) et snapshots moteur IDENTIQUES a env2 de base {BASE}")
        same_on = all(all(c["h"][k] == b["h"][k] for k in b["keys"]) and b["snap"] == c["snap"] for b, c in zip(base["steps"], on["steps"]))
        added = sorted(set(on["steps"][0]["keys"]) - set(base["steps"][0]["keys"]))
        ok(same_on and added == ["sv5_cand", "sv5_cmask", "sv5_glob", "sv5_map"] and on["steps"][1]["keys"] == base["steps"][1]["keys"],
           f"non-regression OFSI_OBS={obs}, sv5 ON : cles existantes et snapshots identiques ; cles ajoutees a l'apparition seulement : {added}")
    return on


def test_reuse(tmp):
    fresh = _run_session(tmp, "fresh_v3", "cur", "v3", sv="v5", seed="sv5-reuse-B")
    reuse = _run_session(tmp, "reuse_v3", "cur", "v3", sv="v5", reuse=True, seed="sv5-reuse-B")
    fresh_sv = {k: v for k, v in fresh["steps"][0]["h"].items() if k.startswith("sv5_")}; reuse_sv = {k: v for k, v in reuse["steps"][0]["h"].items() if k.startswith("sv5_")}
    ok(fresh_sv == reuse_sv and len(fresh_sv) == 4, "fuite : Session reutilisee (Pangaea joue puis Onion) -> cles sv5 identiques a une Session neuve (analogue STR-046)")


def test_wait(tmp):
    r = _run_session(tmp, "wait4_v3", "cur", "v3", sv="v5", wait=4, seed="sv5-wait-1")
    ok(sum(r.get("sv5_visible", [0])) > 0, f"WAIT=4 : joueurs visibles a la decision {r.get('sv5_visible')} ; candidats retenus {r.get('n_cands')}")
    ok(r["spawn_accepted"] == r["chosen_tile"], f"WAIT=4 : tuile choisie {r['chosen_tile']} acceptee par le moteur ({r['spawn_accepted']})")


def bench(spec):
    import numpy as np
    from ofsi.rl2 import spawn_view as SV
    out = []
    for item in spec.split(","):
        m, b = item.split(":"); e = _engine(); t = time.perf_counter(); r = _reset(e, "sv5-bench-1", int(b), m); t_reset = time.perf_counter() - t
        c = e.spawn_candidates(stride=10, min_tiles=40); rng = random.Random(3); rng.shuffle(c); c = sorted(c[:64])
        for extra in (0, 4):
            if extra: e.step(extra)
            t = time.perf_counter(); v = e.call("spawn_view", tiles=c)["v"]; rt = time.perf_counter() - t
            t = time.perf_counter(); o = SV.build(v, len(c)); bt = time.perf_counter() - t
            row = {"carte": m, "bots": int(b), "W": v["W"], "H": v["H"], "tick": v["tick"], "visible": v["visible"], "attendus": v["expected"], "adaptateur_ms": v["ms"],
                   "aller_retour_ms": round(rt * 1000, 1), "python_ms": round(bt * 1000, 2), "json_octets": len(json.dumps(v)), "obs_octets_float32": int(sum(np.asarray(x).nbytes for x in o.values())),
                   "reset_s": round(t_reset, 2), "premier_appel": extra == 0}
            print("BENCH", json.dumps(row, ensure_ascii=False), flush=True); out.append(row)
        e.close()
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", nargs="?", default="all"); ap.add_argument("--impl"); ap.add_argument("--out"); ap.add_argument("--seed", default="sv5-nonreg-1")
    ap.add_argument("--reuse", action="store_true"); ap.add_argument("--quick", action="store_true"); ap.add_argument("--bench"); ap.add_argument("--bench-out")
    ap.add_argument("--profiles", default="v2,v3,v4")
    a = ap.parse_args()
    if a.cmd == "session": return cmd_session(a)
    os.environ["OFSI_SPAWNVIEW"] = "v5"; sys.path.insert(0, str(ROOT))
    if a.bench:
        rows = bench(a.bench)
        if a.bench_out: pathlib.Path(a.bench_out).write_text(json.dumps(rows, indent=1, ensure_ascii=False))
        return
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="sv5_"))
    t0 = time.time()
    test_contract(); test_oracle_and_leak(a.quick); test_nonreg(tmp, a.profiles.split(",")); test_reuse(tmp); test_wait(tmp)
    print(f"\n{'ECHEC' if FAILS else 'OK'} : {len(FAILS)} echec(s) ; {time.time() - t0:.0f} s ; dossier temporaire {tmp}")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
