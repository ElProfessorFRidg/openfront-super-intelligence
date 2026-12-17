"""Ligue locale : agents heterogenes dans le meme moteur (MultiSession), matrice de confrontations, classement Bradley-Terry avec IC par bootstrap,
et regle de promotion d'un champion fondee sur une borne statistique + absence de regression. Tout est mesure ; rien n'est suppose.
Agents : 'random' | 'teacher2' | 'teacher3' | <chemin de checkpoint .pt> (politique greedy)."""
import os
import sys, json, math, time, random, pathlib, argparse, itertools, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2 import space as S
from ofsi.rl2.env2_multi import MultiSession
from ofsi.rl2.teacher_v2 import TeacherV2
from ofsi.rl2.teacher_v3 import TeacherV3


class RandomAgent:
    def __init__(self, seed=0): self.rng = random.Random(seed)
    def act(self, obs, st, costs, cands):
        if st.get("spawnPhase"):                      # une seule decision de spawn : l'agent aleatoire doit SPAWN (sinon partie invalide)
            pl = np.flatnonzero(obs["ptr_mask"][S.T["SPAWN"]]); return [(S.T["SPAWN"], int(self.rng.choice(list(pl))), 0)] if len(pl) else []
        A = []
        for _ in range(self.rng.randint(0, 2)):
            tl = [t for t in np.flatnonzero(obs["type_mask"]) if t != S.T["STOP"]]
            if not tl: break
            t = self.rng.choice(tl); pl = np.flatnonzero(obs["ptr_mask"][t]); A.append((int(t), int(self.rng.choice(list(pl))) if len(pl) else 0, self.rng.randrange(len(S.FRACS))))
        return A


class TeacherAgent:
    def __init__(self, cls, seed=0, **kw): self.t = cls(seed=seed, **kw)
    def act(self, obs, st, costs, cands): return self.t.act(obs, st, costs, cands)


class IsolatedRNG:
    """Flux RNG PRIVE d'un agent (STR-010/015) : le RNG global de torch est partage ; plusieurs agents dans un processus (ligue) ou la construction/mise en cache du modele modifiaient le flux. Ici l'etat est sauvegarde/restaure
    autour de chaque decision : independant de l'ordre de creation, du cache chaud/froid et des autres agents."""
    def __init__(self, seed):
        import torch
        self.torch = torch; cur = torch.get_rng_state(); torch.manual_seed(seed); self.state = torch.get_rng_state(); torch.set_rng_state(cur)
    def __enter__(self): self._cur = self.torch.get_rng_state(); self.torch.set_rng_state(self.state); return self
    def __exit__(self, *a): self.state = self.torch.get_rng_state(); self.torch.set_rng_state(self._cur)


CAPS = {"ATTACK_NEUTRAL": 0.26, "BOAT": 0.30}      # maxima observes dans data/demos_v5 (0,259 et 0,85 pour le bateau mais 98,3 % <= 0,30) : voir docs/JOURNAL.md (STR-004)


class NeuralAgent:
    _cache = {}
    def __init__(self, ckpt, device=None, sample=True, seed=0, param_mode="sample", isolate_rng=False, spawn_greedy=False):
        self.spawn_greedy = spawn_greedy      # apparition : argmax du pointeur (le reste reste echantillonne) ; decision NEURONALE, sans professeur
        self.param_mode = param_mode      # "sample" (defaut) | "greedy" (fraction = mode, type/cible echantillonnes) | "cap" (fraction ECRETEE au support des demonstrations du professeur v5 : neutre <= 0,26, bateau <= 0,30)
        import torch
        self.isolate = IsolatedRNG(seed) if isolate_rng else None      # defaut False : comportement historique (RNG global) conserve pour reproduire les benchmarks/traces existants
        if not isolate_rng: torch.manual_seed(seed)
        self.sample = sample          # ECHANTILLONNE par defaut : le decodage glouton fausse les politiques PPO (cf. journal 2026-11-26)
        from ofsi.rl2 import devsel
        device = device or devsel.default_device(torch)          # worker distribue : OFSI_DEVICE (cpu | gpu) ; hors worker (variable absente) : inchange, CUDA si disponible
        from ofsi.rl2.model import PolicyV2, collate, infer_ctx
        from ofsi.rl2 import ckpt as C
        self.torch, self.collate, self.dev, self.infer_ctx = torch, collate, device, infer_ctx
        self.bf16 = device == "cuda" and torch.cuda.is_bf16_supported(including_emulation=False)
        key = (ckpt, device)
        if key not in NeuralAgent._cache:
            m = C.build_model(C.load(ckpt, device), device); m.eval(); NeuralAgent._cache[key] = m
            # defaut de reproductibilite (diagnostic des morts precoces) : la construction du modele consomme le RNG global APRES le seed -> la 1re partie de chaque processus
            # etait decodee avec un autre flux que les suivantes. On re-seede donc apres la construction ; OFSI_RNG_LEGACY=1 restitue l'ancien comportement (benchmarks existants).
            if not isolate_rng and os.environ.get("OFSI_RNG_LEGACY", "") != "1": torch.manual_seed(seed)
        self.m = NeuralAgent._cache[key]
    def act(self, obs, st, costs, cands):
        T = self.torch
        import contextlib
        with (self.isolate if self.isolate is not None else contextlib.nullcontext()), self.infer_ctx(), T.autocast(device_type="cuda", dtype=T.bfloat16, enabled=self.bf16): out = self.m.act(self.collate([obs], self.dev), greedy=not self.sample, greedy_params=(self.param_mode == "greedy"))
        self.last_diag = {"type_probs0": out["type_probs0"][0].float().cpu().numpy(), "entropy": float(out["entropy"][0]), "value": float(out["value"][0])}      # diagnostic (trace_game)
        A = []
        for k in range(S.M_SUB):
            t = int(out["types"][0, k])
            if t == S.T["STOP"]: break
            par = int(out["params"][0, k])
            if self.param_mode == "cap" and S.TYPES[t] in CAPS:                          # decodage a support restreint : jamais plus que le maximum OBSERVE chez le professeur v5 pour ce type
                ok = np.flatnonzero(S.FRACS <= CAPS[S.TYPES[t]]); par = min(par, int(ok.max()) if len(ok) else 0)
            ptr = int(out["ptrs"][0, k])
            if self.spawn_greedy and t == S.T["SPAWN"] and "ptr_scores" in out:
                sc = out["ptr_scores"][0, k].float().cpu().numpy(); o0, sz = S.OFF["spawn"]; ptr = o0 + int(np.argmax(sc[o0:o0 + sz]))
            A.append((t, ptr, par))
        return A


def stable_seed(x):
    """Graine STABLE entre processus (STR-010) : le hash() des chaines de Python est sale par processus (PYTHONHASHSEED), donc `hash(seed) % 1000` n'etait pas reproductible."""
    import zlib
    return zlib.crc32(str(x).encode("utf-8")) % 1000


def make_agent(spec, seed=0, *, device=None, isolate=False):
    if spec.startswith("ext:"):                                                   # references publiques reimplementees (ofsi/ext) : ext:alphafront[:v19b|:best][:greedy]
        from ofsi.ext import make_ext_agent
        return make_ext_agent(spec, seed=seed)
    if spec == "random": return RandomAgent(seed)
    if spec == "teacher2": return TeacherAgent(TeacherV2, seed, ally_mode="none")
    if spec == "teacher_threats": return TeacherAgent(TeacherV2, seed, ally_mode="threats")
    if spec == "teacher3": return TeacherAgent(TeacherV3, seed)
    if spec.startswith("pgreedy:"): return NeuralAgent(spec[8:], device=device, param_mode="greedy", seed=seed, isolate_rng=isolate)
    if spec.startswith("capped:"): return NeuralAgent(spec[7:], device=device, param_mode="cap", seed=seed, isolate_rng=isolate)
    if spec.startswith("sv5head:"):                                       # lot 2 perception (OPT-IN, exige OFSI_SPAWNVIEW=v5) : 'sv5head:<argmax|value>:<tete.pt>' ; base = reseau gele enregistre dans la tete
        from ofsi.rl2.sv5_head import SV5HeadAgent
        mode, _, path = spec[8:].partition(":")
        if mode not in ("argmax", "value") or not path: raise ValueError(f"specification sv5head invalide : {spec!r} (attendu sv5head:<argmax|value>:<tete.pt>)")
        return SV5HeadAgent(path, seed=seed, device=device or "cpu", isolate=isolate, spawn_mode=mode)
    if spec.startswith("spawngreedy:"): return NeuralAgent(spec[12:], device=device, seed=seed, isolate_rng=isolate, spawn_greedy=True)
    if spec.startswith("greedy:"): return NeuralAgent(spec[7:], device=device, sample=False, seed=seed, isolate_rng=isolate)           # decodage GLOUTON explicite (par defaut : echantillonne)
    return NeuralAgent(spec, device=device, seed=seed, isolate_rng=isolate)         # STR-014 : la graine est MAINTENANT propagee (defaut 0 : resultats d'eval_big inchanges)


def play(specs, cfg, seed, max_steps=1500):
    """Joue UNE partie avec len(specs) agents ; retourne par agent : victoire, tuiles finales, progression, vivant."""
    ms = MultiSession(len(specs), max_steps=max_steps); ag = [make_agent(s, seed=i + stable_seed(seed), isolate=True) for i, s in enumerate(specs)]
    try:
        obs = ms.start(cfg, seed); info = None
        while True:
            acts = [ag[i].act(obs[i], *ms.views[i].cur) if obs[i] is not None else [] for i in range(len(specs))]
            obs, info = ms.step(acts)
            if info["done"]: break
        st = info["status"]; fail = any(s["tiles"] == 0 and s["end"] != "win" and ms.views[i].last["state"].get("self", {}).get("spawned", True) is False for i, s in enumerate(st))
        return {"specs": specs, "cfg": cfg, "seed": seed, "tick": info["tick"], "timeout": info["timeout"], "status": st, "spawn_failed": bool(ms.spawn_missing), "spawn_missing": list(ms.spawn_missing)}   # PAS « un agent est mort » (defaut corrige le 2026-11-27 : excluait les parties decisives)
    finally:
        ms.close()


def pair_outcome(a, b):
    """1 si a bat b, 0 si b bat a, 0.5 sinon : victoire de partie d'abord, puis tuiles finales."""
    if a["win"] != b["win"]: return 1.0 if a["win"] else 0.0
    if a["tiles"] == b["tiles"]: return 0.5
    return 1.0 if a["tiles"] > b["tiles"] else 0.0


def bradley_terry(names, games, iters=500):
    """games : liste de (i, j, score_i in [0,1]). MM de Hunter ; retourne des forces log-normalisees (Elo-like, 400/ln10 x theta)."""
    n = len(names); w = np.ones(n); W = np.zeros((n, n))
    for i, j, s in games: W[i, j] += s; W[j, i] += 1 - s
    for i in range(n):                                   # a priori faible : 1 partie virtuelle nulle (0,5/0,5) par paire -> forces finies meme avec 100 % de victoires
        for j in range(n):
            if i != j: W[i, j] += 0.25
    N = W + W.T
    for _ in range(iters):
        for i in range(n):
            den = sum(N[i, j] / (w[i] + w[j]) for j in range(n) if j != i and N[i, j] > 0)
            if den > 0: w[i] = max(1e-9, W[i].sum() / den)
        w = w / np.exp(np.mean(np.log(w)))
    return 400 / math.log(10) * np.log(w)


def rate(names, games, boots=300, seed=0):
    base = bradley_terry(names, games); rng = np.random.default_rng(seed); bs = []
    for _ in range(boots):
        idx = rng.integers(0, len(games), len(games)); bs.append(bradley_terry(names, [games[k] for k in idx], iters=120))
    bs = np.array(bs); return base, np.percentile(bs, 2.5, axis=0), np.percentile(bs, 97.5, axis=0)


def wilson_lower(k, n, z=1.96):
    if n == 0: return 0.0
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)); return (c - r) / d


def promote(h2h_wins, h2h_n, regress_worse, regress_better, min_n=40, alpha_floor=0.5):
    """Regle de promotion : (1) assez de duels directs ; (2) borne basse de Wilson du taux de victoire du candidat > 0.5 ; (3) pas de regression apparentee significative sur la batterie
    (McNemar exact unilateral : parties perdues seulement par le candidat vs gagnees seulement par lui, p > 0.10)."""
    ok_n = h2h_n >= min_n; lb = wilson_lower(h2h_wins, h2h_n); n = regress_worse + regress_better
    p_reg = sum(math.comb(n, k) for k in range(regress_worse, n + 1)) / 2 ** n if n else 1.0       # P(>= regress_worse | H0 neutre) : petit => le candidat perd significativement plus qu'il ne gagne = regression
    ok_reg = p_reg > 0.10
    return {"promote": bool(ok_n and lb > alpha_floor and ok_reg), "duels": h2h_n, "wilson_lower": round(lb, 3), "p_regression": round(p_reg, 3), "raisons": {"assez_de_duels": ok_n, "borne_basse>0.5": lb > alpha_floor, "pas_de_regression": ok_reg}}


def league_manifest(names, a=None):
    """STR-085 : manifeste EXPLICITE d'une ligue (cle additive du JSON de sortie) : drapeaux d'integrite demandes ET effectifs (dont OFSI_NSTART_FIX, qui change self[19] en MultiSession),
    profil d'observation, SHA-256 des fichiers d'agents, code. Sans lui, deux ligues de meme code avec un drapeau oppose etaient indiscernables (resultats anterieurs a re-valider)."""
    import os, subprocess
    from ofsi.rl2.eval_resume import perf_provenance, agent_files, sha256_file
    root = pathlib.Path(__file__).resolve().parents[2]
    try: head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception: head = ""
    files = sorted({f for n in names for f in agent_files(n)})
    return {"schema": 1, "perf": perf_provenance(), "obs": S.OBS_PROFILE, "fracs": S.FRAC_PROFILE, "spawnfeat": S.SPAWNFEAT, "n_players": S.N_PLAYERS, "git_head": head,
            "agents_sha256": {f: sha256_file(f) for f in files}, "params": ({k: getattr(a, k) for k in ("rounds", "maps", "difficulty", "bots")} if a is not None else None)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--agents", required=True, help="liste separee par des virgules"); ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--maps", default="Onion,Pangaea,Caucasus"); ap.add_argument("--difficulty", default="Easy"); ap.add_argument("--bots", type=int, default=6); ap.add_argument("--out", default="benchmarks/league.json")
    a = ap.parse_args(); names = a.agents.split(","); maps = a.maps.split(","); games, matches = [], []; t0 = time.time(); seed = 0
    for (i, j) in itertools.combinations(range(len(names)), 2):
        for r in range(a.rounds):
            for mp in maps:
                for swap in (False, True):                                    # echange des sieges
                    seed += 1; order = [j, i] if swap else [i, j]; res = play([names[k] for k in order], {"map": mp, "bots": a.bots, "difficulty": a.difficulty}, f"lg{seed:08d}")
                    matches.append(res)
                    if res["spawn_failed"]: continue
                    sa, sb = res["status"][0], res["status"][1]; sc = pair_outcome(sa, sb); games.append((order[0], order[1], sc))
                    print(f"{names[order[0]][:28]:28s} vs {names[order[1]][:28]:28s} {mp:10s} -> {sc:.1f} (tuiles {sa['tiles']} / {sb['tiles']})", flush=True)
    if games:
        base, lo, hi = rate(names, games); table = [{"agent": n, "force_BT": round(float(b), 1), "ic95": [round(float(l), 1), round(float(h), 1)]} for n, b, l, h in zip(names, base, lo, hi)]
        W = np.zeros((len(names), len(names))); N = np.zeros_like(W)
        for i, j, s in games: W[i, j] += s; N[i, j] += 1; W[j, i] += 1 - s; N[j, i] += 1
        mat = [[(round(float(W[i, j] / N[i, j]), 2) if N[i, j] else None) for j in range(len(names))] for i in range(len(names))]
        print(json.dumps({"classement": sorted(table, key=lambda x: -x["force_BT"]), "matrice_taux_victoire_ligne_vs_colonne": mat}, ensure_ascii=False, indent=1))
        pathlib.Path(a.out).write_text(json.dumps({"agents": names, "matches": matches, "table": table, "matrice": mat, "secondes": round(time.time() - t0), "manifeste": league_manifest(names, a)}, indent=1), encoding="utf-8")
