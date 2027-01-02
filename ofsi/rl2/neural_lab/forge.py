"""Scenario Forge (STR-071B) : DSL JSON declaratif VERSIONNE + validateur + executeur sur le moteur officiel epingle (via le demon : reset multi-agents, step_state
avec intents, snapshot/restore, snaphash).

Principes :
  - la politique etudiee occupe le slot moteur 0 et joue LIBREMENT dans tous les bras (le DSL refuse tout script adresse a la politique) ;
  - l'adversaire est un VRAI joueur du moteur (slot 1) pilote par le harnais, uniquement par des intents legaux (masques du moteur) ; ses decisions ne passent jamais
    par l'observation de la politique (aucune information cachee transmise) ;
  - positions preparees par jeu LEGAL (aucune injection d'etat) ; bifurcation par snapshot exact ; portes de fidelite avant toute mesure
    (snaphash identique apres restore, observation identique, determinisme de deux branches identiques) ;
  - RNG de decodage de la politique : graine crc32(cle de decision) posee avant CHAQUE decision -> nombres aleatoires communs entre bras (comparaison appariee).
Limites : un seul adversaire pilote ; l'adversaire est « passif » apres la bifurcation (choix du DSL) ; la taille de l'attaque change aussi les troupes restantes
de l'adversaire (covariable non separable legalement) ; les bots/nations du moteur jouent normalement (deterministes par graine)."""
import os, json, zlib, copy, hashlib, pathlib
import numpy as np
import torch
from ofsi.rl2 import space as S
from ofsi.rl2.model import collate
from ofsi.rl2.neural_lab import hooks as H, heads as HD

DSL_VERSION = 1
DEFAULT_SPEC = str(pathlib.Path(__file__).resolve().parent / "scenarios" / "menace_reserve_v1.json")
INTENTS = {"attack_player": "ATTACK_PLAYER", "attack_neutral": "ATTACK_NEUTRAL", "noop": None}
ADV_SCRIPTS = ("expand_neutral", "passive")


def load_spec(path):
    return json.load(open(path, encoding="utf-8"))


def spec_hash(spec): return hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]


def validate(spec):
    """Liste des erreurs (vide = valide)."""
    E = []
    if spec.get("dsl_version") != DSL_VERSION: E.append(f"dsl_version {spec.get('dsl_version')!r} : version inconnue (attendu {DSL_VERSION})")
    for k in ("id", "family", "engine", "seeds", "agents", "setup", "arms", "observe"):
        if k not in spec: E.append(f"cle manquante : {k}")
    if E: return E
    eng = spec["engine"]
    for k in ("map", "bots", "difficulty"):
        if k not in eng: E.append(f"engine.{k} manquant")
    if str(eng.get("ofsi_fast", "1")) not in ("0", "1", ""): E.append("engine.ofsi_fast doit valoir '0', '1' ou ''")
    ag = spec["agents"]
    if ag.get("policy", {}).get("slot") != 0: E.append("agents.policy.slot doit valoir 0")
    if ag.get("adversary", {}).get("slot") != 1: E.append("agents.adversary.slot doit valoir 1 (slot distinct de la politique)")
    beh = ag.get("adversary", {}).get("behaviour", {})
    if beh.get("script") not in ADV_SCRIPTS: E.append(f"agents.adversary.behaviour.script inconnu : {beh.get('script')!r}")
    if not 0 < float(beh.get("fraction", 0.25)) <= 0.95: E.append("agents.adversary.behaviour.fraction hors ]0, 0.95]")
    if not spec["arms"] or len(spec["arms"]) < 2: E.append("au moins deux bras requis (comparaison appariee)")
    for name, ints in spec["arms"].items():
        for it in ints:
            if it.get("agent") != "adversary": E.append(f"bras {name} : script adresse a {it.get('agent')!r} ; seule l'adversaire est scriptable (la politique joue librement)")
            if it.get("intent") not in INTENTS: E.append(f"bras {name} : intent inconnu {it.get('intent')!r}")
            if it.get("intent") == "attack_player" and it.get("target") != "policy": E.append(f"bras {name} : cible non supportee {it.get('target')!r}")
            if "fraction" in it and not (0 < float(it["fraction"]) <= 0.95): E.append(f"bras {name} : fraction {it['fraction']} hors ]0, 0.95]")
    for a, b in spec.get("contrasts", []):
        if a not in spec["arms"] or b not in spec["arms"]: E.append(f"contraste ({a}, {b}) : bras inconnu")
    ob = spec["observe"]
    if int(ob.get("follow_decisions", 0)) < 1 or int(ob.get("rng_reps", 1)) < 1: E.append("observe.follow_decisions et rng_reps >= 1")
    return E


def seeds_of(spec):
    s = spec["seeds"]; return [f"{s['prefix']}{i:03d}" for i in range(int(s["n"]))]


def crc(key): return zlib.crc32(key.encode("utf-8")) & 0x7FFFFFFF


def obs_hash(o):
    h = hashlib.sha1()
    for k in sorted(o): h.update(k.encode()); h.update(np.ascontiguousarray(np.asarray(o[k])).tobytes())
    return h.hexdigest()[:16]


def frac_index(f): return int(np.abs(S.FRACS - f).argmin())


class Executor:
    def __init__(self, spec, model, ckpt_sha="", fast=None):
        errs = validate(spec); assert not errs, "spec invalide : " + "; ".join(errs)
        self.spec, self.m, self.ckpt_sha = spec, model, ckpt_sha
        eng = spec["engine"]; os.environ["OFSI_FAST"] = str(eng.get("ofsi_fast", "1") if fast is None else fast)      # herite par le demon Node au lancement
        from ofsi.rl2.env2_multi import MultiSession
        self.ms = MultiSession(2, decide_every=int(eng.get("decide_every", 20)), max_steps=100000)
        self.cfg = {"map": eng["map"], "bots": int(eng["bots"]), "difficulty": eng["difficulty"], "overtime": bool(eng.get("overtime", True))}
        self.snap = None; self.obs = None; self.seed = None

    def close(self): self.ms.close()

    # ---------- politique (libre) ----------
    def policy_act(self, obs, key, edits=None):
        """Decision de la politique sous graine crc32(key) ; edits = editions d'activations (experience explicite), None = politique naturelle."""
        o = collate([obs], "cpu"); torch.manual_seed(crc(key))
        with torch.inference_mode():
            if edits:
                with H.Recorder(self.m, capture=(), edits=edits, obs=o): out = self.m.act(o)
            else: out = self.m.act(o)
        A = []
        for k in range(S.M_SUB):
            t = int(out["types"][0, k])
            if t == S.T["STOP"]: break
            ptr = int(out["ptrs"][0, k])
            if t == S.T["SPAWN"] and self.spec["agents"]["policy"].get("spawn") == "greedy_ptr":
                sc = out["ptr_scores"][0, k].float().numpy(); o0, sz = S.OFF["spawn"]; ptr = o0 + int(np.argmax(sc[o0:o0 + sz]))
            A.append((t, ptr, int(out["params"][0, k])))
        return A

    # ---------- adversaire (harnais) ----------
    def _adv_target_slot(self):
        st = self.ms.views[1].cur[0]; pid = self.ms.views[0].cur[0].get("self", {}).get("id")
        for i, p in enumerate(st.get("players", [])[:S.N_PLAYERS]):
            if p["id"] == pid: return i
        return None

    def adv_can_attack(self, obs_adv):
        i = self._adv_target_slot()
        return i is not None and bool(obs_adv["ptr_mask"][S.T["ATTACK_PLAYER"], S.OFF["players"][0] + i])

    def adv_behaviour(self, obs_adv, mode):
        if obs_adv is None or mode == "passive": return []
        f = float(self.spec["agents"]["adversary"]["behaviour"].get("fraction", 0.25))
        return [(S.T["ATTACK_NEUTRAL"], 0, frac_index(f))] if obs_adv["type_mask"][S.T["ATTACK_NEUTRAL"]] else []

    def adv_arm(self, obs_adv, intents):
        A, notes = [], []
        for it in intents:
            if it["intent"] == "attack_player":
                i = self._adv_target_slot()
                if i is None or not self.adv_can_attack(obs_adv): notes.append("attaque_illegale"); continue
                A.append((S.T["ATTACK_PLAYER"], S.OFF["players"][0] + i, frac_index(float(it["fraction"]))))
            elif it["intent"] == "attack_neutral" and obs_adv["type_mask"][S.T["ATTACK_NEUTRAL"]]: A.append((S.T["ATTACK_NEUTRAL"], 0, frac_index(float(it.get("fraction", 0.25)))))
        return A, notes

    def adv_spawn(self, obs_adv, pol_actions):
        cands = self.ms.views[1].cur[2]["spawn"]; o0 = S.OFF["spawn"][0]
        pi = [p - o0 for t, p, _ in pol_actions if t == S.T["SPAWN"]]
        if not pi: return [], None
        px, py = cands[pi[0]][0], cands[pi[0]][1]; md = float(self.spec["agents"]["adversary"]["spawn"].get("min_dist", 20)); best = None
        for j, c in enumerate(cands[:64]):
            d = ((c[0] - px) ** 2 + (c[1] - py) ** 2) ** 0.5
            if d >= md and obs_adv["ptr_mask"][S.T["SPAWN"], o0 + j] and (best is None or d < best[0]): best = (d, j)
        return ([(S.T["SPAWN"], o0 + best[1], 0)], best[0]) if best else ([], None)

    # ---------- snapshot / restore ----------
    def _snap(self):
        ms = self.ms
        return {"snap": ms.e.snapshot(), "views": [(v.step_i, dict(v.cache), v.grid_at, v.last, v.cur, v.invalid_exec, v.exec_n, v.grid) for v in ms.views],
                "ms": (ms.steps, ms.tick, ms.winner, list(ms.spawn_missing)), "obs": copy.deepcopy(self.obs), "sha": self.snaphash()}

    def _restore(self, sn):
        ms = self.ms; ms.e.restore(sn["snap"])
        for v, s in zip(ms.views, sn["views"]): v.step_i, v.cache, v.grid_at, v.last, v.cur, v.invalid_exec, v.exec_n, v.grid = s; v.cache = dict(s[1])
        ms.steps, ms.tick, ms.winner, ms.spawn_missing = sn["ms"][0], sn["ms"][1], sn["ms"][2], list(sn["ms"][3]); self.obs = copy.deepcopy(sn["obs"])

    def snaphash(self): return self.ms.e.call("snaphash")["sha"]

    def extra_bifurcation_ok(self, bw): return True

    def embargo_count(self):
        """Lecture seule de l'etat deja retourne : (joueurs listes sous embargo DE la politique, joueurs listes, partenaires de commerce). None si la politique est morte."""
        st = (self.ms.views[0].last or {}).get("state", {})
        if "self" not in st: return None
        pl = st.get("players", []); return {"embargo_par_moi": int(sum(bool(p.get("embargoedByMe")) for p in pl)), "listes": len(pl), "partenaires": st["self"].get("tradingPartners")}

    def step(self, a0, a1):
        self.obs, info = self.ms.step([a0, a1]); return info

    # ---------- mise en place legale jusqu'a la bifurcation ----------
    def setup_instance(self, seed):
        sp = self.spec; self.seed = seed; self.obs = self.ms.start(self.cfg, seed); rec = {"seed": seed}
        a0 = self.policy_act(self.obs[0], f"{seed}|setup|spawn"); a1, d = self.adv_spawn(self.obs[1], a0); rec["spawn_dist"] = d
        rec["spawn_actions"] = [S.TYPES[t] for t, _, _ in a0]          # ENREGISTREMENT seul (rerun MASKSTOP) : ordres emis a la decision d'apparition (parasites si MASKSTOP=0)
        info = self.step(a0, a1)
        rec["embargo_apres_apparition"] = self.embargo_count()
        if self.ms.spawn_missing or not a1: rec["status"] = "spawn_echoue"; rec["spawn_missing"] = list(self.ms.spawn_missing); return rec
        bw = sp["setup"]["bifurcate_when"]; mind = int(sp["setup"].get("min_decision", 0))
        for dcs in range(int(sp["setup"]["max_setup_decisions"])):
            if self.obs[0] is None: rec.update(status="politique_morte_avant_bifurcation", decision=dcs); return rec
            if self.obs[1] is None: rec.update(status="adversaire_mort_avant_bifurcation", decision=dcs); return rec
            if info.get("done"): rec.update(status="partie_finie_avant_bifurcation", decision=dcs); return rec
            st0, st1 = self.ms.views[0].cur[0], self.ms.views[1].cur[0]
            ec = self.embargo_count()
            if ec is not None: rec["embargo_max_setup"] = max(rec.get("embargo_max_setup", 0), ec["embargo_par_moi"]); rec["embargo_dernier"] = ec
            ok = dcs >= mind and (not bw.get("adversary_can_attack_policy") or self.adv_can_attack(self.obs[1])) and st1["self"]["troops"] >= float(bw.get("adversary_min_troops_ratio", 0)) * max(1.0, st0["self"]["troops"])
            ok = ok and self.extra_bifurcation_ok(bw)            # critere supplementaire des familles derivees (families.py) ; toujours vrai ici
            if ok and bw.get("policy_not_engaging_adversary"):
                # critere PRE-TRAITEMENT (identique dans tous les bras) : la politique n'attaque pas deja l'adversaire et sa decision en S (graine fixe, calculee ici
                # sans etre jouee) ne le cible pas ; sinon les attaques opposees s'annulent dans le moteur et la manipulation n'est pas observable. Selection documentee.
                aid = st1["self"]["id"]; aslot = next((i for i, p in enumerate(st0["players"][:S.N_PLAYERS]) if p["id"] == aid), None)
                busy = any(a["target"] == aid for a in st0["outgoingAttacks"])
                nxt = self.policy_act(self.obs[0], f"{seed}|S"); hits = any(t in (S.T["ATTACK_PLAYER"], S.T["DONATE_TROOPS"], S.T["ALLY_REQUEST"]) and aslot is not None and p == S.OFF["players"][0] + aslot for t, p, _ in nxt)
                ok = not busy and not hits; rec["rejets_engagement"] = rec.get("rejets_engagement", 0) + (0 if ok else 1)
            if ok:
                self.snap = self._snap(); rec.update(status="bifurcation", decision=dcs, tick=self.ms.tick, snaphash=self.snap["sha"][:16], obs_hash_policy=obs_hash(self.obs[0]),
                                                     policy=dict(tiles=st0["self"]["tiles"], troops=round(st0["self"]["troops"])), adversary=dict(tiles=st1["self"]["tiles"], troops=round(st1["self"]["troops"])))
                return rec
            a0 = self.policy_act(self.obs[0], f"{seed}|setup|{dcs}"); a1 = self.adv_behaviour(self.obs[1], sp["agents"]["adversary"]["behaviour"]["script"])
            info = self.step(a0, a1)
        rec.update(status="pas_de_bifurcation", decision=int(sp["setup"]["max_setup_decisions"])); return rec

    # ---------- portes de fidelite ----------
    def fidelity_check(self):
        sn = self.snap; out = {}
        self._restore(sn); out["snaphash_identique"] = self.snaphash() == sn["sha"]
        obs_re = [v.observe() for v in self.ms.views]; out["obs_identique"] = all(obs_hash(a) == obs_hash(b) for a, b in zip(obs_re, sn["obs"]))
        arm0 = next(iter(self.spec["arms"].values())); res = []
        for _ in range(2):
            self._restore(sn); a0 = self.policy_act(self.obs[0], f"{self.seed}|S"); a1, _ = self.adv_arm(self.obs[1], arm0)
            self.step(a0, a1); res.append((self.snaphash(), obs_hash(self.obs[0]) if self.obs[0] is not None else None, a0))
        out["determinisme_branches"] = res[0] == res[1]; out["passe"] = all(out[k] for k in ("snaphash_identique", "obs_identique", "determinisme_branches"))
        return out

    # ---------- bras apparies ----------
    def _follow(self, key, first_edits=None):
        """Joue follow_decisions decisions de la politique depuis l'etat courant (S+1), adversaire passif apres bifurcation. first_edits : editions a la 1re decision seulement."""
        ob = self.spec["observe"]; ms_ = set(int(x) for x in ob.get("milestones", [5, 20])); out = {"milestones": {}}; first = None; alive = True
        mode = self.spec.get("after_bifurcation", {}).get("adversary", "passive")
        for n in range(int(ob["follow_decisions"])):
            if self.obs[0] is None: alive = False; break
            a0 = self.policy_act(self.obs[0], f"{key}|{n}", edits=first_edits if n == 0 else None)
            if n == 0: first = a0
            a1 = self.adv_behaviour(self.obs[1], mode); info = self.step(a0, a1)
            st = self.ms.views[0].last["state"]; alive = "self" in st and bool(st["self"]["alive"])
            if n + 1 in ms_: out["milestones"][n + 1] = {"alive": alive, "tiles": int(st["self"]["tiles"]) if alive else 0, "troops": int(round(st["self"]["troops"])) if alive else 0}
            if not alive or info.get("done"): break
        for k in ms_:                                      # jalons non atteints (mort) : etat final = mort
            if k not in out["milestones"]: out["milestones"][k] = {"alive": alive, "tiles": 0 if not alive else None, "troops": 0 if not alive else None}
        out["first_action"] = [(S.TYPES[t], p, float(S.FRACS[par]) if t in S.PARAM_TYPES else None) for t, p, par in (first or [])]; out["alive_end"] = alive
        return out

    def run_arms(self, analyse=None):
        """Pour chaque bras : restore S, politique libre (meme graine), adversaire scripte ; mesures a S+1 ; snapshot S+1 ; suivi rng_reps fois (graines communes)."""
        sp = self.spec; res = {}; self.arm_snaps = {}
        for name, ints in sp["arms"].items():
            self._restore(self.snap); a0 = self.policy_act(self.obs[0], f"{self.seed}|S"); a1, notes = self.adv_arm(self.obs[1], ints)
            self.step(a0, a1); r = {"policy_action_S": a0, "adv_actions": a1, "notes": notes}
            if self.obs[0] is None: r["status"] = "politique_morte_a_S+1"; res[name] = r; continue
            st = self.ms.views[0].cur[0]; aid = self.ms.views[1].cur[0].get("self", {}).get("id") if self.obs[1] is not None else None
            inc = [a for a in st["incomingAttacks"] if a["from"] == aid and not a["retreating"]]
            r["assert"] = {"adv_attack_seen": bool(inc), "adv_attack_troops": int(sum(a["troops"] for a in inc)), "incoming_total": int(sum(a["troops"] for a in st["incomingAttacks"] if not a["retreating"]))}
            r["policy_S1"] = {"tiles": int(st["self"]["tiles"]), "troops": int(round(st["self"]["troops"])), "maxTroops": int(round(st["self"]["maxTroops"]))}
            r["adv_slot"] = next((i for i, p in enumerate(st["players"][:S.N_PLAYERS]) if p["id"] == aid), None)
            r["obs"] = copy.deepcopy(self.obs[0]); r["obs_keys"] = sorted(self.obs[0].keys()); r["obs_hash"] = obs_hash(self.obs[0])
            if analyse is not None: r["analyse"] = analyse(r["obs"], r["adv_slot"])
            self.arm_snaps[name] = self._snap()
            r["follow"] = []
            for rep in range(int(sp["observe"].get("rng_reps", 1))):
                self._restore(self.arm_snaps[name]); r["follow"].append(self._follow(f"{self.seed}|F{rep}"))
            res[name] = r
        return res

    def reinject(self, arm, edits, rep_keys=None):
        """Reinjection dans le moteur reel : depuis le snapshot S+1 du bras `arm`, la 1re decision est prise avec les EDITIONS, la suite par la politique naturelle,
        memes graines que le bras naturel (comparaison appariee)."""
        out = []
        for rep in range(int(self.spec["observe"].get("rng_reps", 1))):
            self._restore(self.arm_snaps[arm]); out.append(self._follow(f"{self.seed}|F{rep}", first_edits=edits))
        return out
