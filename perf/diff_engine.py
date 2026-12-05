"""Harnais de DIFFERENCE moteur (STR-060 perf) : la voie de REFERENCE et une voie RAPIDE jouent la MEME partie (meme graine, meme configuration, MEMES actions)
et doivent produire EXACTEMENT les memes sorties a chaque decision. Rapporte le PREMIER point de divergence.

Voies :
  reference = copie GELEE de l'adaptateur d'une revision git (defaut : base commune de HEAD et main-vl3jm6, l'adaptateur d'origine) exportee dans vendor/openfront-engine/osi_ref_<rev>/, OFSI_FAST non defini
              (--ref-mode flag : l'adaptateur courant osi/ avec OFSI_FAST=0, pour verifier aussi que sa branche de reference n'a pas bouge)
  rapide    = adaptateur courant (vendor/openfront-engine/osi/, synchronise depuis adapter/ avec --sync) avec OFSI_FAST=<--fast> (defaut "1" = toutes les optimisations)

Deroulement (UN SEUL processus moteur a la fois) : (1) la reference joue la partie avec le professeur v5 deterministe et ENREGISTRE chaque requete/reponse du demon
(state2, costs, candidats dans l'ordre, grid2, landmasses, spawn_candidates, step/step_state, tick, gagnant), plus a chaque decision le hash moteur (`result`),
l'observation encodee (tous les tableaux numpy, masques inclus), land_total, la recompense (comme vecenv2) et la fin de partie ; (2) la voie rapide REJOUE
les actions enregistrees et chaque element est compare (egalite EXACTE, flottants compris). Toute exception d'un cote est aussi une divergence.

Test negatif : --inject KIND@D perturbe volontairement une reponse de la voie rapide a la decision D (KIND : state | cands | grid | tick | order | land | hash) ; le harnais DOIT
la detecter (code de sortie 1) ; --selftest execute toutes les injections sur une partie courte et echoue si l'une d'elles passe inapercue.
--reuse N : joue d'abord N parties (graines differentes) dans le MEME demon avant la partie comparee (detecte les fuites d'etat entre parties ; voir env.mts freshFiles).

Exemples :
  python perf/diff_engine.py --sync --cases "Europe:20,Iceland:100:compact" --horizon 40
  python perf/diff_engine.py --selftest
Sortie : une ligne JSON par cas + resume ; code 0 si tout est identique, 1 sinon."""
import argparse, copy, hashlib, json, os, pathlib, shutil, subprocess, sys, time
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("OFSI_OBS", "v3"); os.environ.setdefault("OFSI_FRACS", "fine")
import numpy as np
from ofsi import client as C
from ofsi.rl2.env2 import Session
from ofsi.rl2 import env2 as E2
from ofsi.rl2.vecenv2 import potential, shaped_reward, WIN_R, LOSS_R
from ofsi.rl2.teacher_v5 import TeacherV5

ENGINE = ROOT / "vendor/openfront-engine"
SNAPHASH = False; TEACHER_SEED = 1                                # fixes par main() (--snaphash, --teacher-seed)


# ---------------------------------------------------------------- preparation des voies
def sync_adapter():
    dst = ENGINE / "osi"
    if dst.exists(): shutil.rmtree(dst)
    shutil.copytree(ROOT / "adapter", dst)


def tree_hash(d):
    h = hashlib.sha256()
    for p in sorted(pathlib.Path(d).rglob("*")):
        if p.is_file(): h.update(str(p.relative_to(d)).encode()); h.update(p.read_bytes())
    return h.hexdigest()[:16]


def export_ref(rev):
    if rev != "merge-base" and (ENGINE / f"osi_ref_{rev}").is_dir(): return ENGINE / f"osi_ref_{rev}", rev     # deja exportee (ex. copie hors depot git)
    if rev == "merge-base": rev = subprocess.check_output(["git", "-C", str(ROOT), "merge-base", "HEAD", "main-vl3jm6"], text=True).strip()
    sha = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--short", rev], text=True).strip()
    d = ENGINE / f"osi_ref_{sha}"
    if not d.exists():
        tmp = d.with_name(d.name + ".tmp"); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
        tar = subprocess.check_output(["git", "-C", str(ROOT), "archive", sha, "adapter"])
        subprocess.run(["tar", "-x", "-C", str(tmp), "--strip-components=1"], input=tar, check=True)
        tmp.rename(d)
    return d, sha


# ---------------------------------------------------------------- enregistrement du trafic demon
class Tap:
    """Enveloppe OFEnvProc.call : enregistre (cmd, arguments, reponse) ; cote rapide, applique une injection eventuelle."""
    def __init__(self, proc, inject=None):
        self.proc, self.orig, self.log, self.inject, self.decision, self.fired, self.fired_at = proc, proc.call, [], inject, -1, False, None
        proc.call = self.call

    def call(self, cmd, **kw):
        r = self.orig(cmd, **kw)
        if self.inject and not self.fired and isinstance(self.decision, int) and self.decision >= self.inject[1]:     # premiere occasion a partir de la decision D
            r = self._perturb(cmd, r)
            if self.fired: self.fired_at = (self.decision, cmd)
        rr = copy.deepcopy(r); rr.pop("id", None)                  # numero de requete du protocole : depend des appels hors partie (fastinfo), pas du jeu
        self.log.append((cmd, json.loads(json.dumps(kw, default=_np_default)), rr))
        return r

    def _perturb(self, cmd, r):
        k = self.inject[0]
        if k == "state" and cmd == "step_state" and "self" in r.get("state", {}): r["state"]["self"]["troops"] += 1; self.fired = True
        elif k == "order" and cmd == "step_state" and len(r.get("state", {}).get("players", [])) >= 2: p = r["state"]["players"]; p[0], p[1] = p[1], p[0]; self.fired = True
        elif k == "cands" and cmd == "cands":
            c = r["cands"]
            if isinstance(c, list) and len(c) >= 2: c[0], c[1] = c[1], c[0]; self.fired = True
            elif isinstance(c, dict):
                for v in c.values():
                    if len(v) >= 2: v[0], v[1] = v[1], v[0]; self.fired = True; break
        elif k == "grid" and cmd == "grid2": r["data"][len(r["data"]) // 2] += 0.01; self.fired = True
        elif k == "tick" and cmd in ("step_state", "step"): r["tick"] += 1; self.fired = True
        elif k == "land" and cmd == "landmasses" and r["sizes"]: r["sizes"][0] += 1; self.fired = True
        elif k == "hash" and cmd == "result" and r["result"].get("hash") is not None: r["result"]["hash"] += "x"; self.fired = True
        elif k == "snap" and cmd == "snaphash": r["sha"] = "0" + r["sha"][1:] if r["sha"][0] != "0" else "1" + r["sha"][1:]; self.fired = True
        return r


def _np_default(o):
    if isinstance(o, np.integer): return int(o)
    if isinstance(o, np.floating): return float(o)
    if isinstance(o, np.ndarray): return o.tolist()
    raise TypeError(type(o))


# ---------------------------------------------------------------- une partie (copie de la boucle de vecenv2._one)
def new_session(daemon, env_extra, decide_every, horizon):
    old = {k: os.environ.get(k) for k in list(env_extra) + ["OFSI_DAEMON"]}
    os.environ["OFSI_DAEMON"] = daemon
    for k, v in env_extra.items():
        if v is None: os.environ.pop(k, None)
        else: os.environ[k] = v
    try: return Session(decide_every, horizon)
    finally:
        for k, v in old.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v


def play(sess, cfg, seed, horizon, actions=None, tap=None, teacher_seed=1, recs=None):
    """actions=None : le professeur v5 decide (reference) ; sinon rejoue la liste. Retourne la liste des enregistrements par decision."""
    recs = [] if recs is None else recs; E2._LAND_CACHE.clear()                    # chaque voie recalcule land_total via SON demon (aucun partage Python entre voies)
    te = TeacherV5(seed=teacher_seed) if actions is None else None
    tap.decision = 0
    obs = sess.start(cfg, seed); pot_prev = 0.0; ret = 0.0
    for d in range(horizon):
        tap.decision = d
        rec = {"d": d}
        if obs is None: rec["end"] = "obs_none"; recs.append(rec); break
        st, costs, cands = sess.cur
        acts = te.act(obs, st, costs, cands) if actions is None else actions[d]
        rec["obs"] = {k: np.asarray(v) for k, v in obs.items()}; rec["actions"] = json.loads(json.dumps(acts, default=_np_default)); rec["land_total"] = sess.land_total
        was_spawn = bool(sess.last["state"].get("spawnPhase"))
        r = sess.apply(acts); st = r["state"]; ended = None; win = False
        if not r["ok"]: ended = "engine_error"
        if was_spawn and not ended:
            sess.spawn_wait(); st = sess.last["state"]; r = sess.last
            if "self" not in st: ended = "spawn_failed"
        alive = "self" in st and st["self"]["alive"]; wid = r.get("winner"); me = st["self"]["id"] if "self" in st else None
        if wid is not None: win = (wid == me); ended = "win" if win else "loss_winner_other"
        elif not alive and not st.get("spawnPhase"): ended = "dead"
        elif d + 1 >= horizon: ended = "timeout"
        pot = potential(st) if not st.get("spawnPhase") else 0.0
        rew = shaped_reward(pot_prev, pot, None, ended in ("win", "dead", "loss_winner_other")) + (WIN_R if win else LOSS_R if ended in ("dead", "loss_winner_other") else 0.0)
        pot_prev = pot; ret += rew
        res = sess.e.call("result")["result"]                     # hash moteur + joueurs (lecture seule)
        if SNAPHASH: sess.e.call("snaphash"); sess.e.call("census", fallout=bool(ended) or d + 1 >= horizon)   # empreinte sha256 du SNAPSHOT complet du moteur + recensement (couverture), compares comme toute reponse
        rec.update(reward=rew, ret=ret, end=ended, winner=wid, tick=r["tick"], hash=res["hash"], n_players=len(res["players"]))
        rec["calls"] = tap.log; tap.log = []
        recs.append(rec)
        if ended: break
        tap.decision = d + 1                                      # les requetes de l'observation suivante appartiennent a la decision d+1
        obs = sess.observe()
    rec = {"d": "post", "calls": tap.log}; tap.log = []; recs.append(rec)
    return recs


# ---------------------------------------------------------------- comparaison
def first_json_diff(a, b, path="$"):
    if type(a) != type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool)):
        return f"{path}: type {type(a).__name__} != {type(b).__name__}"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            ka, kb = set(a), set(b)
            return f"{path}: cles {sorted(ka - kb)[:5]} / {sorted(kb - ka)[:5]}" if ka != kb else f"{path}: ordre des cles"
        for k in a:
            r = first_json_diff(a[k], b[k], f"{path}.{k}")
            if r: return r
        return None
    if isinstance(a, list):
        if len(a) != len(b): return f"{path}: longueur {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            r = first_json_diff(x, y, f"{path}[{i}]")
            if r: return r
        return None
    if a != b and not (isinstance(a, float) and isinstance(b, float) and np.isnan(a) and np.isnan(b)): return f"{path}: {str(a)[:80]} != {str(b)[:80]}"
    return None


def compare(ref, fst):
    """Premier point de divergence (None si identique)."""
    for i in range(max(len(ref), len(fst))):
        if i >= len(ref) or i >= len(fst): return {"decision": i, "what": "longueur de partie", "detail": f"{len(ref)} != {len(fst)} enregistrements"}
        a, b = ref[i], fst[i]
        ca, cb = a.get("calls", []), b.get("calls", [])
        for j in range(max(len(ca), len(cb))):
            if j >= len(ca) or j >= len(cb): return {"decision": a["d"], "what": "nombre de requetes demon", "detail": f"{len(ca)} != {len(cb)}"}
            (na, ka, ra), (nb, kb, rb) = ca[j], cb[j]
            if na != nb or ka != kb: return {"decision": a["d"], "what": f"requete #{j}", "detail": f"{na} {ka} != {nb} {kb}"[:300]}
            r = first_json_diff(ra, rb)
            if r: return {"decision": a["d"], "what": f"reponse #{j} ({na}{'/' + kb.get('kind') if kb.get('kind') else ''})", "detail": r}
        if "error" in a or "error" in b:
            if a.get("error") != b.get("error"): return {"decision": a["d"], "what": "exception", "detail": f"{a.get('error')} != {b.get('error')}"}
        if a["d"] == "post": continue
        if "obs" in a or "obs" in b:
            oa, ob = a.get("obs", {}), b.get("obs", {})
            if list(oa) != list(ob): return {"decision": a["d"], "what": "cles d'observation", "detail": f"{list(oa)} != {list(ob)}"}
            for k in oa:
                x, y = oa[k], ob[k]
                if x.dtype != y.dtype or x.shape != y.shape or not np.array_equal(x, y, equal_nan=x.dtype.kind == "f"):
                    idx = None
                    if x.shape == y.shape: nz = np.argwhere(~((x == y) | (np.isnan(x) & np.isnan(y)) if x.dtype.kind == "f" else (x == y))); idx = nz[0].tolist() if len(nz) else None
                    return {"decision": a["d"], "what": f"observation[{k}]" + (" (masque)" if "mask" in k else ""), "detail": f"{x.dtype}{x.shape} vs {y.dtype}{y.shape}, 1er indice {idx}"}
        for k in ("land_total", "actions", "reward", "ret", "end", "winner", "tick", "hash", "n_players"):
            if a.get(k) != b.get(k): return {"decision": a["d"], "what": k, "detail": f"{str(a.get(k))[:120]} != {str(b.get(k))[:120]}"}
    return None


# ---------------------------------------------------------------- un cas
def parse_case(case, difficulty="Medium"):
    parts = case.split(":"); cfg = {"map": parts[0], "bots": int(parts[1]) if len(parts) > 1 else 20, "difficulty": difficulty, "overtime": True}
    if "compact" in parts[2:]: cfg["compact"] = True
    return cfg


def run_lane(daemon, env_extra, cfg, seed, horizon, de, actions=None, inject=None, reuse=0, warmup=()):
    sess = new_session(daemon, env_extra, de, horizon); t0 = time.perf_counter(); info = None; tap = Tap(sess.e, None); recs = []
    try:
        if actions is not None or env_extra.get("OFSI_FAST"): info = tap.orig("fastinfo")
        for k in range(reuse):                                   # parties prealables dans le MEME demon (memes graines des deux cotes)
            play(sess, cfg, f"{seed}r{k}", min(horizon, 12), tap=tap, teacher_seed=100 + k)
        for k, wc in enumerate(warmup):                          # parties prealables sur d'AUTRES cartes (caches par carte, fuites entre cartes)
            play(sess, wc, f"{seed}w{k}", min(horizon, 12), tap=tap, teacher_seed=200 + k)
        tap.log = []; tap.inject = inject
        play(sess, cfg, seed, horizon, actions=actions, tap=tap, recs=recs, teacher_seed=TEACHER_SEED)          # recs rempli au fil de l'eau (conserve en cas d'exception)
        if info is not None: info["end_stats"] = tap.orig("fastinfo").get("boatStats")                     # compteurs de la voie rapide en fin de partie (hors comparaison)
    except Exception as e:
        recs = recs + [{"d": "exception", "error": repr(e)[:300], "calls": tap.log}]
    finally: sess.close()
    if info is not None: info.pop("id", None)
    return recs, time.perf_counter() - t0, info, tap.fired_at


def run_case(case, a, ref_daemon, ref_env, inject=None):
    parts = case.split(":"); cfg = parse_case(case, a.difficulty)
    seed = a.seed + "".join(c for c in parts[0] if c.isalnum())[:4]
    ref, t_ref, _, _ = run_lane(ref_daemon, ref_env, cfg, seed, a.horizon, a.decide_every, reuse=a.reuse)
    if ref and ref[-1].get("d") == "exception": return {"case": case, "seed": seed, "identical": False, "error_ref": ref[-1]["error"]}
    acts = [r["actions"] for r in ref if "actions" in r]
    fast_env = {"OFSI_FAST": a.fast}; fast_env.update(dict(kv.split("=", 1) for kv in a.fast_env))
    fst, t_fast, info, fired = run_lane(f"{a.fast_dir}/daemon.mts", fast_env, cfg, seed, a.horizon, a.decide_every, actions=acts, inject=inject, reuse=a.reuse if a.fast_reuse is None else a.fast_reuse,
                                         warmup=[parse_case(c, a.difficulty) for c in a.fast_warmup.split(",") if c])
    div = compare(ref, fst)
    cov = {"cands": {}, "alliance_info": 0, "allies_max": 0, "self_tiles_max": 0, "grid2": 0, "nonempty_cands": {}}       # ce que la partie a REELLEMENT exerce
    for r in ref:
        for cmd, kw, resp in r.get("calls", []):
            if cmd == "cands":
                k = kw.get("kind"); cov["cands"][k] = cov["cands"].get(k, 0) + 1
                c = resp.get("cands"); n = len(c) if isinstance(c, list) else sum(len(v) for v in (c or {}).values())
                cov["nonempty_cands"][k] = cov["nonempty_cands"].get(k, 0) + (n > 0)
            elif cmd == "grid2": cov["grid2"] += 1
            elif cmd == "census":
                for k, v in resp.get("units", {}).items(): cov.setdefault("units_max", {})[k] = max(cov.get("units_max", {}).get(k, 0), v)
                cov["waterVersion"] = resp.get("waterVersion"); cov["mirvs"] = resp.get("mirvs"); cov["alive_end"] = resp.get("alive")
                if resp.get("fallout", -1) >= 0: cov["fallout_tiles_end"] = resp["fallout"]
            elif cmd == "step_state" and "self" in resp.get("state", {}):
                s = resp["state"]; cov["allies_max"] = max(cov["allies_max"], len(s["self"]["allies"])); cov["self_tiles_max"] = max(cov["self_tiles_max"], s["self"]["tiles"])
                cov["alliance_info"] += sum(1 for p in s.get("players", []) if p.get("allianceInfo"))
    nd = sum(1 for r in ref if isinstance(r.get("d"), int)); ncalls = sum(len(r.get("calls", [])) for r in ref)
    last = [r for r in ref if isinstance(r.get("d"), int)]
    return {"case": case, "seed": seed, "decisions": nd, "daemon_calls": ncalls, "end": last[-1].get("end") if last else None, "tick": last[-1].get("tick") if last else None,
            "identical": div is None, "first_divergence": div, "coverage": cov, "fast_info": info, "injected_at": fired, "wall_s_ref": round(t_ref, 1), "wall_s_fast": round(t_fast, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="Europe:20,Iceland:100:compact")
    ap.add_argument("--horizon", type=int, default=40); ap.add_argument("--decide-every", type=int, default=20)
    ap.add_argument("--seed", default="dif"); ap.add_argument("--difficulty", default="Medium")
    ap.add_argument("--fast", default="1", help="valeur de OFSI_FAST pour la voie rapide")
    ap.add_argument("--fast-env", action="append", default=[], help="variable supplementaire pour la voie rapide, ex. OFSI_NATIVE=1")
    ap.add_argument("--ref-mode", choices=["frozen", "flag"], default="frozen"); ap.add_argument("--ref-rev", default="merge-base", help="revision git de l'adaptateur de reference (defaut : base commune HEAD/main-vl3jm6 = adaptateur d'origine)")
    ap.add_argument("--ref-env", action="append", default=[], help="variable supplementaire pour la voie de reference, ex. OFSI_MAPCACHE_LEGACY=1")
    ap.add_argument("--reuse", type=int, default=0); ap.add_argument("--fast-reuse", type=int, default=None, help="parties prealables cote rapide seulement (defaut = --reuse) : ex. reference neuve vs demon reutilise")
    ap.add_argument("--fast-warmup", default="", help="cote rapide seulement : parties prealables sur ces cas (ex. Iceland:20,Iceland:20:compact) dans le meme demon")
    ap.add_argument("--sync", action="store_true")
    ap.add_argument("--fast-dir", default="osi", help="dossier de l'adaptateur de la voie rapide dans vendor/openfront-engine (defaut osi ; ex. une copie de adapter/ d'un worktree, sans toucher osi/ pendant une collecte)")
    ap.add_argument("--snaphash", action="store_true", help="compare aussi l'empreinte du snapshot COMPLET du moteur a chaque decision (exige un adaptateur avec la commande snaphash des deux cotes, ex. --ref-mode flag ou --ref-rev recente)")
    ap.add_argument("--teacher-seed", type=int, default=1)
    ap.add_argument("--inject", default=None, help="KIND@D : divergence volontaire cote rapide (test negatif)")
    ap.add_argument("--selftest", action="store_true", help="toutes les injections doivent etre detectees")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    global SNAPHASH, TEACHER_SEED; SNAPHASH, TEACHER_SEED = a.snaphash, a.teacher_seed
    if a.sync: sync_adapter()
    if a.sync and a.fast_dir != "osi": sys.exit("--sync ne s'applique qu'a osi/")
    if tree_hash(ROOT / "adapter") != tree_hash(ENGINE / a.fast_dir): sys.exit(f"{a.fast_dir}/ (voie rapide) differe de adapter/ : relancer avec --sync (osi/) ou recopier adapter/")
    if a.ref_mode == "frozen": d, sha = export_ref(a.ref_rev); ref_daemon = f"{d.name}/daemon.mts"; ref_env = {"OFSI_FAST": None}
    else: sha = "osi(courant)"; ref_daemon = "osi/daemon.mts"; ref_env = {"OFSI_FAST": "0"}
    ref_env.setdefault("OFSI_TICKS", None)                      # la reference n'herite jamais des surcharges de ticks (adapter/ticks.mts) du shell
    ref_env.update(dict(kv.split("=", 1) for kv in a.ref_env))
    print(json.dumps({"reference": ref_daemon, "ref_rev": sha, "ref_env": ref_env, "fast": a.fast, "fast_env": a.fast_env, "horizon": a.horizon, "reuse": a.reuse, "fast_reuse": a.fast_reuse}), flush=True)
    results = []
    if a.selftest:
        case = a.cases.split(",")[0]; ok = True
        for kind, d in (("state", 3), ("order", 4), ("cands", 3), ("grid", 2), ("tick", 5), ("hash", 4), ("land", 0)) + ((("snap", 3),) if SNAPHASH else ()):
            r = run_case(case, a, ref_daemon, ref_env, inject=(kind, d)); detected = not r["identical"]; fired = r.get("injected_at")
            print(json.dumps({"inject": f"{kind}@{d}", "fired_at": fired, "detected": detected, "first_divergence": r.get("first_divergence")}), flush=True)
            ok &= detected and fired is not None; results.append(r)
        print(json.dumps({"selftest": "OK" if ok else "ECHEC"})); sys.exit(0 if ok else 1)
    inj = None
    if a.inject: k, d = a.inject.split("@"); inj = (k, int(d))
    for case in a.cases.split(","):
        r = run_case(case, a, ref_daemon, ref_env, inject=inj); results.append(r); print(json.dumps(r, default=str), flush=True)
    allok = all(r["identical"] for r in results)
    print(json.dumps({"summary": "IDENTIQUE" if allok else "DIVERGENCE", "cases": len(results), "identical": sum(r["identical"] for r in results)}), flush=True)
    if a.out: pathlib.Path(a.out).write_text(json.dumps(results, indent=1, default=str))
    sys.exit(0 if allok else 1)


if __name__ == "__main__":
    main()
