"""Collecte RICHE d'apparition (lot 2 du programme perception, STR-089/090, tache T2 + T4 « proxy ») : par partie, l'ETAT D'APPARITION complet
(observation v3 + perception pre-apparition sv5), l'etiquette du professeur v5 GELE, et des ETIQUETTES DE VALEUR CONTREFACTUELLES obtenues par rollouts :
pour K candidats de la MEME partie (meme graine moteur, meme etat), on impose l'apparition sur ce candidat puis le professeur v5 (meme graine de professeur
dans toutes les branches = aleatoire commun) joue H decisions ; on releve la croissance (tuiles possedees / terre totale) a plusieurs horizons et la survie.

Contrat d'information (tests : ofsi/rl2/test_sv5_pilot.py) :
  - l'observation stockee est celle de la decision (tick 1, avant tout ordre SPAWN) ; elle est calculee AVANT toute branche et chaque branche verifie que sa propre
    observation de decision est bit a bit identique (sinon la partie est rejetee : `obs_identique` = 0) ;
  - les etiquettes de valeur (issues de branches FUTURES) ne sont JAMAIS des entrees du modele : cles prefixees `cf_` / `lab_`, liste blanche d'entrees dans sv5_head.py ;
  - etiquette = croissance a horizon court sous le professeur v5 : un PROXY (STR-045), pas une victoire ni une mesure de force.

Graines : CHAINES NON NUMERIQUES `sv5pilot-train-<k>` (aucun recouvrement possible avec les blocs bg72M-82M, 90M, 91M, 92M, 93M). Cartes d'entrainement seulement
(Asia = carte de test ; GiantWorldMap, Australia, MiddleEast = finales : refusees).
Stockage : un fragment npz compresse par lot de parties + `manifest.jsonl` (une ligne par partie, reprise sur incident) + `meta.json` (provenance) ; schema : docs/DONNEES_SV5_PILOTE.md.

Usage (moteur prive, voir perf/env_perception.sh) :
  OFSI_SPAWNVIEW=v5 bash perf/env_perception.sh ofsi/rl2/sv5_collect.py --out /home/user/sv5_pilot/data --games 400 --workers 2 --k 4 --horizon 60
"""
import sys, os, json, time, hashlib, argparse, pathlib, random, subprocess
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCHEMA = "ofsi-sv5-collect-1"
FORBIDDEN_MAPS = {"Asia", "GiantWorldMap", "Australia", "MiddleEast"}
MAPS_DEFAULT = "World,Europe,NorthAmerica,Africa,Britannia,Oceania,Iceland,BlackSea,Aegean,Pangaea,Caucasus,Canada"
SEED_PREFIX = "sv5pilot-train-"
CKPTS = (10, 20, 40, 60, 100, 150, 200)      # decisions apres l'apparition ou la croissance est relevee (ceux <= horizon)
END_CODES = {"horizon": 0, "dead": 1, "spawn_failed": 2, "win": 3, "loss_winner_other": 4, "error": 9}
SV5_KEYS = ("sv5_cand", "sv5_cmask", "sv5_map", "sv5_glob")
WAIT5 = 4                                    # ticks supplementaires de la vue future w5_* (meme valeur que le bras C-wait du plan, OFSI_SPAWNVIEW_WAIT=4)


def obs_digest(o):
    """Empreinte SHA-256 de TOUTES les cles d'une observation (ordre trie ; dtype + forme + octets)."""
    h = hashlib.sha256()
    for k in sorted(o):
        a = np.ascontiguousarray(o[k]); h.update(k.encode() + b"\0" + str(a.dtype).encode() + str(a.shape).encode() + a.tobytes())
    return h.hexdigest()


def pack_sv5(o):
    from ofsi.rl2.collect_v2 import pack
    d = pack(o)
    d["sv5_cand"] = o["sv5_cand"].astype(np.float16); d["sv5_map"] = o["sv5_map"].astype(np.float16); d["sv5_glob"] = o["sv5_glob"].astype(np.float16)
    d["sv5_cmask"] = np.packbits(o["sv5_cmask"].astype(np.uint8))
    return d


def unpack_sv5(shard, idx):
    """Inverse de pack_sv5 (float16 -> float32 : les valeurs sv5 sont des fractions de petits entiers, arrondi float16 verifie dans les tests)."""
    from ofsi.rl2.collect_v2 import unpack
    from ofsi.rl2 import spawn_view as SV
    o = unpack(shard, idx)
    for k in ("sv5_cand", "sv5_map", "sv5_glob"): o[k] = shard[k][idx].astype(np.float32)
    o["sv5_cmask"] = np.unpackbits(shard["sv5_cmask"][idx])[:SV.N_SPAWN].astype(bool)
    return o


def choose_cf(n_cand, valid, mass, i_v5, k, rng):
    """Candidats contrefactuels (indices dans le domaine spawn) : [choix v5, un autre ex aequo de masse maximale (s'il existe), puis tirages uniformes distincts
    parmi les valides]. Ne depend que de l'etat de decision et de `rng` (graine derivee de la graine de la partie)."""
    vi = [i for i in range(n_cand) if valid[i]]
    if not vi: return []
    m = max(mass[i] for i in vi); tie = [i for i in vi if mass[i] == m and i != i_v5]
    out = [i_v5]
    if tie and k > 1: out.append(rng.choice(tie))
    rest = [i for i in vi if i not in out]; rng.shuffle(rest)
    out += rest[:max(0, k - len(out))]
    return out[:k]


def _branch(sess, cfg, seed, tseed, idx, horizon, ref_digest):
    """Une branche : nouvelle partie (meme graine), verification de l'etat de decision, apparition imposee sur le candidat `idx`, puis v5 pendant `horizon` decisions."""
    from ofsi.rl2 import space as S
    from ofsi.rl2.league import TeacherAgent
    from ofsi.rl2.teacher_v5 import TeacherV5
    from ofsi.rl2.eval_big import classify_step
    obs = sess.start(cfg, seed); same = obs_digest(obs) == ref_digest
    st, costs, cands = sess.cur; tea = TeacherAgent(TeacherV5, tseed)
    A = tea.act(obs, st, costs, cands)                          # consommation IDENTIQUE du flux du professeur dans toutes les branches (aleatoire commun)
    k = next((j for j, a in enumerate(A) if a[0] == S.T["SPAWN"]), None)
    if k is None: raise RuntimeError("v5 n'a pas emis SPAWN")
    A = list(A); A[k] = (A[k][0], S.OFF["spawn"][0] + int(idx), A[k][2]); tile = int(cands["spawn"][idx][3])
    sess.apply(A); sess.spawn_wait(); r = sess.last
    end = "horizon"; acc = None
    if classify_step(r, after_spawn=True)[0] == "spawn_failed": end = "spawn_failed"
    else:
        mine = next((p for p in sess.e.result()["players"] if p.get("clientID") == sess.cid), None)
        acc = int(mine["spawnTile"]) if mine and "spawnTile" in mine else None
    LT = max(1, sess.land_total); ck = [c for c in CKPTS if c <= horizon]; tiles = np.full(len(ck), -1, np.int32); alive = np.zeros(len(ck), np.int8); others = np.full(len(ck), -1, np.int32)
    steps = 0; t_last = 0; obs = sess.observe() if end == "horizon" else None
    while end == "horizon" and steps < horizon:
        if obs is None: end = "dead"; break
        st, costs, cands = sess.cur; r = sess.apply(tea.act(obs, st, costs, cands)); steps += 1
        me = r["state"].get("self"); t_last = int(me["tiles"]) if me else 0
        if steps in ck:
            j = ck.index(steps); tiles[j] = t_last; alive[j] = int(bool(me and me["alive"])); others[j] = int(r["state"].get("nOthersAlive", -1))
        e_, _w = classify_step(r)
        if e_ is not None: end = e_; break
        obs = sess.observe()
    for j, c in enumerate(ck):                                   # apres la fin (mort / victoire) : valeur terminale propagee aux horizons restants
        if tiles[j] < 0 and c > steps: tiles[j] = t_last if end == "win" else 0; alive[j] = int(end == "win")
    return {"tile": tile, "accepted": acc, "same_obs": bool(same), "end": end, "steps": steps, "tiles": tiles, "share": tiles.astype(np.float64) / LT, "alive": alive, "others": others, "tick": int((r or {}).get("state", {}).get("tick", -1))}


def job(args):
    """Une partie : etat de decision + K branches. Retourne un dict (ligne de fragment + ligne de manifeste) ou {'error'}."""
    import torch; torch.set_num_threads(1)
    from ofsi.rl2.env2 import Session
    from ofsi.rl2 import space as S, spawn_view as SV
    from ofsi.rl2.league import TeacherAgent
    from ofsi.rl2.teacher_v5 import TeacherV5
    gi, cfg, K, horizon = args; seed = f"{SEED_PREFIX}{gi}"; tseed = int(hashlib.sha256(("sv5pilot-teacher|" + seed).encode()).hexdigest()[:8], 16)
    t0 = time.time(); sess = Session(20, horizon + 60)
    try:
        if not SV.ON: raise RuntimeError("OFSI_SPAWNVIEW=v5 requis")
        obs = sess.start(cfg, seed); st, costs, cands = sess.cur
        if not st.get("spawnPhase"): raise RuntimeError("pas en phase d'apparition")
        dig = obs_digest(obs); sp = cands["spawn"]; o0 = S.OFF["spawn"][0]; n = len(sp)
        valid = np.asarray(obs["ptr_mask"][S.T["SPAWN"], o0:o0 + n], bool); mass = [float(c[2]) for c in sp]
        A = TeacherAgent(TeacherV5, tseed).act(obs, st, costs, cands); i_v5 = next(int(a[1]) - o0 for a in A if a[0] == S.T["SPAWN"])
        rng = random.Random("sv5pilot-cf|" + seed); cf = choose_cf(n, valid, mass, i_v5, K, rng)
        row = pack_sv5(obs); t_obs = time.time() - t0; B = []
        # Vue FUTURE (tick 1 + WAIT5 ticks, joueurs apparus) des MEMES candidats : donnee pour un bras de protocole distinct (decision retardee, OFSI_SPAWNVIEW_WAIT),
        # INTERDITE en entree d'une decision au tick 1 (prefixe `w5_` dans FORBIDDEN_PREFIX de sv5_head.py ; teste). Calculee sur la session de reference, qui est ensuite rejouee.
        sess.e.step_state(WAIT5); w = SV.fetch(sess.e, [c[3] for c in sp[:SV.N_SPAWN]]); wb = SV.build(w, n, wait=WAIT5)
        row.update({"w5_cand": wb["sv5_cand"].astype(np.float16), "w5_glob": wb["sv5_glob"].astype(np.float16),
                    "w5_occupied": np.packbits(np.array(SV.occupied(w) + [False] * (SV.N_SPAWN - n), np.uint8)[:SV.N_SPAWN]), "w5_visible": np.array(w["visible"], np.int16)})
        for i in cf: B.append(_branch(sess, cfg, seed, tseed, i, horizon, dig))
        nck = len([c for c in CKPTS if c <= horizon]); Kp = K
        pad = lambda vals, fill, dt: np.array(list(vals) + [fill] * (Kp - len(vals)), dt)
        row.update({"v5_idx": np.int16(i_v5), "n_cand": np.int16(n), "cand_tile": np.array([int(c[3]) for c in sp] + [-1] * (SV.N_SPAWN - n), np.int32),
                    "cand_mass": np.array(mass + [0.0] * (SV.N_SPAWN - n), np.float32),
                    "cf_idx": pad(cf, -1, np.int16), "cf_tile": pad([b["tile"] for b in B], -1, np.int32), "cf_accepted": pad([(b["accepted"] if b["accepted"] is not None else -1) for b in B], -1, np.int32),
                    "cf_same_obs": pad([int(b["same_obs"]) for b in B], 0, np.int8), "cf_end": pad([END_CODES[b["end"]] for b in B], -1, np.int8), "cf_steps": pad([b["steps"] for b in B], -1, np.int16),
                    "cf_tiles": np.stack([b["tiles"] for b in B] + [np.full(nck, -1, np.int32)] * (Kp - len(B))), "cf_share": np.stack([b["share"].astype(np.float32) for b in B] + [np.full(nck, -1, np.float32)] * (Kp - len(B))),
                    "cf_alive": np.stack([b["alive"] for b in B] + [np.zeros(nck, np.int8)] * (Kp - len(B))), "cf_others": np.stack([b["others"] for b in B] + [np.full(nck, -1, np.int32)] * (Kp - len(B))),
                    "land_total": np.int64(sess.land_total), "game": np.int32(gi)})
        man = {"game": gi, "seed": seed, "teacher_seed": tseed, "cfg": cfg, "n_cand": n, "n_valid": int(valid.sum()), "v5_idx": i_v5, "cf_idx": cf, "obs_sha256": dig,
               "obs_identique_toutes_branches": all(b["same_obs"] for b in B), "fins": [b["end"] for b in B], "accepte_egal_impose": [b["accepted"] == b["tile"] for b in B],
               "share_h": [[round(float(x), 6) for x in b["share"]] for b in B], "sec_obs": round(t_obs, 2), "sec": round(time.time() - t0, 1),
               "sv5_visibles_tick1": [int(x) for x in sess.sv5["visible"]] if sess.sv5 else None, "w5_visibles": [int(x) for x in w["visible"]]}
        return {"row": row, "man": man}
    except Exception as e:
        import traceback; return {"error": f"{type(e).__name__}: {e}", "tb": traceback.format_exc()[-2000:], "game": gi, "cfg": cfg}
    finally:
        sess.close()


def plan_games(n, maps, bots, seed0=0):
    """Configuration deterministe de la partie `gi` (cyclique carte x bots, sans tirage) ; difficulte Medium, overtime public."""
    out = []
    for gi in range(seed0, seed0 + n):
        m = maps[gi % len(maps)]; b = bots[(gi // len(maps)) % len(bots)]
        out.append((gi, {"map": m, "bots": b, "difficulty": "Medium", "overtime": True}))
    return out


def _git():
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=20).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "--untracked-files=no", "--", "ofsi", "adapter"], cwd=ROOT, capture_output=True, text=True, timeout=60).stdout.strip())
        return head, dirty
    except Exception: return None, None


def provenance(args):
    from ofsi.rl2.eval_big import code_identity
    from ofsi.rl2 import space as S, spawn_view as SV
    ci = code_identity(); head, dirty = _git()
    eng = (ROOT / "vendor/openfront-engine").resolve()
    return {"schema": SCHEMA, "git_head": head, "git_dirty": dirty, "adapter_sha256": ci.get("adapter_sha256"), "engine_commit": ci.get("engine_commit"), "engine_path": str(eng),
            "sv5_version": SV.VERSION, "obs": S.OBS_PROFILE, "fracs": S.FRAC_PROFILE, "spawnfeat": S.SPAWNFEAT, "n_players": S.N_PLAYERS, "teacher": "v5 (TeacherAgent(TeacherV5, graine), GELE)",
            "seed_rule": f"graine moteur '{SEED_PREFIX}<game>' (chaine non numerique) ; graine du professeur = sha256('sv5pilot-teacher|'+graine)[:8] ; candidats contrefactuels : random.Random('sv5pilot-cf|'+graine)",
            "ckpts_decisions": [c for c in CKPTS if c <= args.horizon], "args": vars(args), "env_ofsi": {k: ("<REDACTED>" if any(w in k for w in ("TOKEN", "KEY", "SECRET", "PIN", "PASS")) else v) for k, v in sorted(os.environ.items()) if k.startswith("OFSI_")}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--games", type=int, default=400); ap.add_argument("--first", type=int, default=0, help="indice de la premiere partie (graine sv5pilot-train-<first>)")
    ap.add_argument("--maps", default=MAPS_DEFAULT); ap.add_argument("--bots", default="20,100"); ap.add_argument("--k", type=int, default=4); ap.add_argument("--horizon", type=int, default=60)
    ap.add_argument("--workers", type=int, default=2); ap.add_argument("--shard", type=int, default=20)
    a = ap.parse_args()
    out = pathlib.Path(a.out); assert out.is_absolute(), "--out doit etre un chemin ABSOLU (incident passe : ecriture relative dans le vendor principal)"
    assert not str(out.resolve()).startswith("/home/user/openfront-super-intelligence/vendor"), "ecriture interdite dans le vendor principal"
    maps = a.maps.split(","); bad = FORBIDDEN_MAPS & set(maps)
    if bad: raise SystemExit(f"cartes interdites pour l'entrainement : {sorted(bad)}")
    out.mkdir(parents=True, exist_ok=True); prov = provenance(a)
    if prov["git_dirty"]: print("ATTENTION : arbre git modifie (ofsi/adapter) : provenance marquee git_dirty=True", flush=True)
    metap = out / "meta.json"
    if metap.exists():
        old = json.loads(metap.read_text())
        for k in ("adapter_sha256", "sv5_version", "obs", "fracs", "spawnfeat"):
            if old.get(k) != prov.get(k): raise SystemExit(f"reprise refusee : {k} {old.get(k)!r} != {prov.get(k)!r}")
        if old["args"]["horizon"] != a.horizon or old["args"]["k"] != a.k: raise SystemExit("reprise refusee : horizon / k differents")
        prov["reprises"] = old.get("reprises", []) + [{"git_head": prov["git_head"], "t": time.strftime("%Y-%m-%d %H:%M:%S")}]; prov["premier_lancement"] = old.get("premier_lancement", old.get("t"))
    prov["t"] = time.strftime("%Y-%m-%d %H:%M:%S"); metap.write_text(json.dumps(prov, indent=1, ensure_ascii=False))
    manp = out / "manifest.jsonl"; done = set()
    if manp.exists():
        for l in manp.read_text().splitlines():
            if l.strip(): r = json.loads(l); done.add(r["game"]) if r.get("status") in ("ok", "rejete") and r.get("shard") else None
    todo = [(gi, c, a.k, a.horizon) for gi, c in plan_games(a.games, maps, [int(x) for x in a.bots.split(",")], a.first) if gi not in done]
    print(f"{len(todo)} parties a jouer ({len(done)} deja faites) ; K={a.k} ; horizon={a.horizon} decisions ; {a.workers} travailleurs", flush=True)
    import multiprocessing as mp
    buf, pend = [], []; si = len(list(out.glob("sv5_shard_*.npz"))); t0 = time.time(); nok = nerr = 0

    def flush():
        nonlocal buf, pend, si
        if not buf: return
        name = f"sv5_shard_{si:04d}.npz"; tmp = out / (name + ".tmp.npz")
        np.savez_compressed(tmp, **{k: np.stack([r[k] for r in buf]) for k in buf[0]}); os.replace(tmp, out / name)
        with open(manp, "a") as f:
            for m in pend: f.write(json.dumps({**m, "shard": name}, ensure_ascii=False) + "\n")
        si += 1; buf, pend = [], []
    with mp.get_context("spawn").Pool(a.workers, maxtasksperchild=8) as pool:
        for r in pool.imap_unordered(job, todo, chunksize=1):
            if "error" in r:
                nerr += 1
                with open(manp, "a") as f: f.write(json.dumps({"game": r["game"], "status": "erreur", "error": r["error"], "cfg": r["cfg"]}, ensure_ascii=False) + "\n")
                print(f"ERREUR partie {r['game']} {r['cfg']['map']}-{r['cfg']['bots']} : {r['error']}", flush=True); continue
            m = r["man"]; st = "ok" if m["obs_identique_toutes_branches"] and all(m["accepte_egal_impose"]) else "rejete"
            if st == "ok": buf.append(r["row"]); nok += 1
            if st == "ok": pend.append({**m, "status": st})
            else:
                with open(manp, "a") as f: f.write(json.dumps({**m, "status": st, "shard": "aucun"}, ensure_ascii=False) + "\n")
            el = time.time() - t0
            print(f"[{nok + nerr}/{len(todo)}] partie {m['game']} {m['cfg']['map']}-{m['cfg']['bots']} {st} fins={m['fins']} part@H={[round(x[-1], 4) for x in m['share_h']]} {m['sec']}s | {el / 3600:.2f} h", flush=True)
            if len(buf) >= a.shard: flush()
    flush()
    print(f"termine : {nok} parties stockees, {nerr} erreurs, {(time.time() - t0) / 3600:.2f} h", flush=True)


if __name__ == "__main__":
    main()
