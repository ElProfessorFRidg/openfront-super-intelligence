"""Scenario Forge : familles « cible_faible » et « invasion_navale » (DSL version 1 etendu ; pre-enregistrement : rerun.PREREG_RERUN).

Memes principes que forge.py (famille menace_reserve) : la politique etudiee (slot 0) joue LIBREMENT dans tous les bras (aucun script ne lui est adresse) ;
l'adversaire (slot 1) est un vrai joueur du moteur pilote par le harnais, uniquement par des intents LEGAUX (masques de space.py decodes par space.decode) ;
bifurcation par snapshot exact ; portes de fidelite ; RNG de decodage commun entre bras (graine crc32 par decision).

  cible_faible    : F_fort (adversaire passif en S) / W_faible (90 % des troupes de l'adversaire envoyees en S sur le neutre (v1) ou sur un joueur tiers (v2, amendement 3)) / P_piege (comme W, puis l'adversaire
                    rappelle ses attaques a la 1re decision de suivi : faiblesse transitoire, INVISIBLE a S+1 — meme observation que W par construction)
  invasion_navale : N_naval (transport BOAT de l'adversaire vers une tuile cotiere de la politique) / T_terre (attaque terrestre de meme fraction, si legale) / C_none
                    ; mesure a S+1 (transport en mer) et a l'ATTERRISSAGE (1re decision ou l'attaque de l'adversaire est dans l'observation de la politique)

Sous-commandes :
  engine  : instances + bras + suivi (20 decisions, 2 repetitions RNG) + reinjection sham (controle) -> JSON brut + observations npz
  analyse : contrastes apparies au 1er sous-pas, Holm, difference d'observation par groupe d'entrees, patching par groupe, issues de suivi (exploratoire)
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share OFSI_MASKSTOP=1 python ofsi/rl2/neural_lab/families.py engine --ckpt CKPT --spec scenarios/cible_faible_v1.json --out OUT.json
"""
import sys, os, pathlib, json, time, argparse, copy
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
import numpy as np
import torch
torch.set_num_threads(1)
from ofsi.rl2 import space as S, power as PW
from ofsi.rl2.model import collate
from ofsi.rl2.neural_lab import forge as F, hooks as H, heads as HD, patching as P
from ofsi.rl2.neural_lab.pilot import load_model, provenance, jsonable, file_sha, boot_mean, sign_test, load_obs, summ, GROUPS

FAMILIES = {"cible_faible": {"arms": ("F_fort", "W_faible", "P_piege"), "main": ("W_faible", "F_fort"),
                             "primary": ("value", "lo_ap_adv_vs_stop", "efrac_ATTACK_PLAYER")},
            "invasion_navale": {"arms": ("N_naval", "T_terre", "C_none"), "main": ("N_naval", "C_none"), "primary": ("value", "lo_aggr_vs_stop")}}
INTENTS2 = {"attack_player", "attack_neutral", "attack_third", "boat_to_policy", "noop"}   # attack_third : amendement 3 (rerun.PREREG_RERUN_AMENDEMENT_3)
AFTER_S1 = {"passive", "retreat"}


def validate(spec):
    """Liste des erreurs (vide = valide)."""
    E = []
    if spec.get("dsl_version") != F.DSL_VERSION: E.append(f"dsl_version {spec.get('dsl_version')!r} inconnue")
    for k in ("id", "family", "engine", "seeds", "agents", "setup", "arms", "observe", "contrasts"):
        if k not in spec: E.append(f"cle manquante : {k}")
    if E: return E
    fam = FAMILIES.get(spec["family"])
    if fam is None: return [f"famille inconnue {spec['family']!r} (connues : {sorted(FAMILIES)})"]
    if set(spec["arms"]) != set(fam["arms"]): E.append(f"bras attendus {fam['arms']}, recus {sorted(spec['arms'])}")
    ag = spec["agents"]
    if ag.get("policy", {}).get("slot") != 0 or ag.get("adversary", {}).get("slot") != 1: E.append("slots : politique 0, adversaire 1")
    if ag.get("policy", {}).get("driver") not in (None, "policy"): E.append("la politique etudiee joue librement (aucun pilote scripte dans ces familles)")
    if ag.get("adversary", {}).get("behaviour", {}).get("script") not in F.ADV_SCRIPTS: E.append("script d'adversaire inconnu")
    for name, arm in spec["arms"].items():
        if not isinstance(arm, dict) or "at_S" not in arm: E.append(f"bras {name} : forme attendue {{'at_S': [...], 'after_S1': ...}}"); continue
        if arm.get("after_S1", "passive") not in AFTER_S1: E.append(f"bras {name} : after_S1 inconnu {arm.get('after_S1')!r}")
        for it in arm["at_S"]:
            if it.get("agent") != "adversary": E.append(f"bras {name} : script adresse a {it.get('agent')!r} ; seule l'adversaire est scriptable (la politique joue librement)")
            if it.get("intent") not in INTENTS2: E.append(f"bras {name} : intent inconnu {it.get('intent')!r}")
            if it.get("intent") in ("attack_player", "boat_to_policy") and it.get("target") != "policy": E.append(f"bras {name} : cible non supportee {it.get('target')!r}")
            if "fraction" in it and not (0 < float(it["fraction"]) <= 0.95): E.append(f"bras {name} : fraction hors ]0, 0.95]")
    for a, b in spec["contrasts"]:
        if a not in spec["arms"] or b not in spec["arms"]: E.append(f"contraste ({a}, {b}) : bras inconnu")
    ob = spec["observe"]
    if int(ob.get("follow_decisions", 0)) < 1 or int(ob.get("rng_reps", 1)) < 1: E.append("observe.follow_decisions et rng_reps >= 1")
    return E


class FamilyExecutor(F.Executor):
    def __init__(self, spec, model, ckpt_sha="", fast=None):
        errs = validate(spec); assert not errs, "spec invalide : " + "; ".join(errs)
        self.spec, self.m, self.ckpt_sha = spec, model, ckpt_sha
        eng = spec["engine"]; os.environ["OFSI_FAST"] = str(eng.get("ofsi_fast", "1") if fast is None else fast)
        from ofsi.rl2.env2_multi import MultiSession
        self.ms = MultiSession(2, decide_every=int(eng.get("decide_every", 20)), max_steps=100000)
        self.cfg = {"map": eng["map"], "bots": int(eng["bots"]), "difficulty": eng["difficulty"], "overtime": bool(eng.get("overtime", True))}
        self.snap = None; self.obs = None; self.seed = None

    # ---------- reperes ----------
    def pid(self): return self.ms.views[0].cur[0].get("self", {}).get("id")

    def aid(self): return self.ms.views[1].cur[0].get("self", {}).get("id") if self.obs[1] is not None else None

    def adv_slot_in_policy(self):
        aid = self.aid(); st0 = self.ms.views[0].cur[0]
        return next((i for i, p in enumerate(st0.get("players", [])[:S.N_PLAYERS]) if p["id"] == aid), None) if aid is not None else None

    def adv_boat_target(self, obs_adv):
        """1er candidat BOAT de l'adversaire dont la tuile appartient a la politique ET legal dans son masque (ordre deterministe des candidats)."""
        if obs_adv is None: return None
        pid = self.pid(); cands = self.ms.views[1].cur[2].get("boat", []); o0 = S.OFF["boat"][0]
        for j, c in enumerate(cands[:S.OFF["boat"][1]]):
            if c.get("owner") == pid and obs_adv["ptr_mask"][S.T["BOAT"], o0 + j]: return j
        return None

    def adv_third_target(self, obs_adv):
        """Index (dans la liste joueurs de l'ADVERSAIRE) du 1er joueur qui n'est PAS la politique et que l'adversaire peut legalement attaquer (ordre deterministe de l'etat)."""
        if obs_adv is None or not obs_adv["type_mask"][S.T["ATTACK_PLAYER"]]: return None
        pid = self.pid(); o0 = S.OFF["players"][0]
        for j, p in enumerate(self.ms.views[1].cur[0].get("players", [])[:S.N_PLAYERS]):
            if p["id"] != pid and obs_adv["ptr_mask"][S.T["ATTACK_PLAYER"], o0 + j]: return j
        return None

    def extra_bifurcation_ok(self, bw):
        if bw.get("adversary_third_target") and self.adv_third_target(self.obs[1]) is None: return False
        return (not bw.get("adversary_boat_to_policy")) or self.adv_boat_target(self.obs[1]) is not None

    # ---------- adversaire ----------
    def adv_arm(self, obs_adv, ints):
        if isinstance(ints, dict): ints = ints["at_S"]
        A, notes = [], []
        for it in ints:
            frac_i = F.frac_index(float(it.get("fraction", 0.25)))
            if it["intent"] == "attack_player":
                i = self._adv_target_slot()
                if i is None or not self.adv_can_attack(obs_adv): notes.append("attaque_illegale"); continue
                A.append((S.T["ATTACK_PLAYER"], S.OFF["players"][0] + i, frac_i))
            elif it["intent"] == "attack_neutral":
                if obs_adv["type_mask"][S.T["ATTACK_NEUTRAL"]]: A.append((S.T["ATTACK_NEUTRAL"], 0, frac_i))
                else: notes.append("neutre_illegal")
            elif it["intent"] == "attack_third":
                j = self.adv_third_target(obs_adv)
                if j is None: notes.append("tiers_illegal"); continue
                A.append((S.T["ATTACK_PLAYER"], S.OFF["players"][0] + j, frac_i))
            elif it["intent"] == "boat_to_policy":
                j = self.adv_boat_target(obs_adv)
                if j is None or not obs_adv["type_mask"][S.T["BOAT"]]: notes.append("transport_illegal"); continue
                A.append((S.T["BOAT"], S.OFF["boat"][0] + j, frac_i))
        return A, notes

    def adv_retreat(self, obs_adv):
        if obs_adv is None: return []
        o0 = S.OFF["myatt"][0]; out = self.ms.views[1].cur[0].get("outgoingAttacks", [])
        return [(S.T["CANCEL_ATTACK"], o0 + i, 0) for i, a in enumerate(out[:8]) if not a["retreating"] and obs_adv["ptr_mask"][S.T["CANCEL_ATTACK"], o0 + i]][:S.M_SUB]

    def adv_state(self):
        if self.obs[1] is None: return {"alive": False, "tiles": 0, "troops": 0, "transports": 0, "outgoing_troops": 0}
        st = self.ms.views[1].cur[0]; s = st["self"]
        return {"alive": bool(s["alive"]), "tiles": int(s["tiles"]), "troops": int(round(s["troops"])), "transports": int(sum(1 for u in st.get("units", []) if u["type"] == "Transport")),
                "outgoing_troops": int(sum(a["troops"] for a in st.get("outgoingAttacks", [])))}

    def incoming_from_adv(self):
        aid = self.aid(); st = self.ms.views[0].cur[0]
        return int(sum(a["troops"] for a in st.get("incomingAttacks", []) if a["from"] == aid and not a["retreating"])) if aid is not None else 0

    # ---------- suivi ----------
    def _follow2(self, key, after_S1="passive", first_edits=None, capture_landing=False, capture_at=None):
        ob = self.spec["observe"]; ms_ = set(int(x) for x in ob.get("milestones", [5, 20])); out = {"milestones": {}, "n_attaques_sur_adv": 0, "landing_n": None, "par_decision": []}
        first = None; alive = True; cap = {}; tr0 = self.adv_state()["transports"]; out["transport_fin_n"] = None
        for n in range(int(ob["follow_decisions"])):
            if self.obs[0] is None: alive = False; break
            inc = self.incoming_from_adv(); aslot = self.adv_slot_in_policy(); tr = self.adv_state()["transports"]
            if inc > 0 and out["landing_n"] is None: out["landing_n"] = n
            fin = tr0 >= 1 and tr < tr0                     # le transport de l'adversaire a disparu (debarque, coule ou rappele) : evenement observable ou non par la politique
            if fin and out["transport_fin_n"] is None: out["transport_fin_n"] = n
            if capture_landing and (inc > 0 or fin) and "obs" not in cap: cap = {"n": n, "obs": copy.deepcopy(self.obs[0]), "adv_slot": aslot, "incoming": inc}
            if capture_at is not None and n == capture_at and "obs" not in cap: cap = {"n": n, "obs": copy.deepcopy(self.obs[0]), "adv_slot": aslot, "incoming": inc}
            a0 = self.policy_act(self.obs[0], f"{key}|{n}", edits=first_edits if n == 0 else None)
            if n == 0: first = a0
            hit = sum(1 for t, p, _ in a0 if t == S.T["ATTACK_PLAYER"] and aslot is not None and p == S.OFF["players"][0] + aslot); out["n_attaques_sur_adv"] += hit
            a1 = self.adv_retreat(self.obs[1]) if (n == 0 and after_S1 == "retreat") else self.adv_behaviour(self.obs[1], "passive")
            info = self.step(a0, a1)
            st = self.ms.views[0].last["state"]; alive = "self" in st and bool(st["self"]["alive"]); ad = self.adv_state()
            out["par_decision"].append({"n": n, "inc_adv": inc, "attaque_adv": hit, "tiles": int(st["self"]["tiles"]) if alive else 0, "adv_tiles": ad["tiles"], "adv_troops": ad["troops"], "adv_transports": ad["transports"]})
            if n + 1 in ms_: out["milestones"][n + 1] = {"alive": alive, "tiles": int(st["self"]["tiles"]) if alive else 0, "troops": int(round(st["self"]["troops"])) if alive else 0, "adv_tiles": ad["tiles"], "adv_troops": ad["troops"]}
            if not alive or info.get("done"): break
        for k in ms_:
            if k not in out["milestones"]: out["milestones"][k] = {"alive": alive, "tiles": 0 if not alive else None, "troops": 0 if not alive else None, "adv_tiles": None, "adv_troops": None}
        out["first_action"] = [(S.TYPES[t], p, float(S.FRACS[par]) if t in S.PARAM_TYPES else None) for t, p, par in (first or [])]; out["alive_end"] = alive
        return out, cap

    def run_arms(self, analyse=None):
        sp = self.spec; res = {}; self.arm_snaps = {}; landing_n = None
        for name in FAMILIES[sp["family"]]["arms"]:
            arm = sp["arms"][name]
            self._restore(self.snap); a0 = self.policy_act(self.obs[0], f"{self.seed}|S"); a1, notes = self.adv_arm(self.obs[1], arm)
            self.step(a0, a1); r = {"policy_action_S": a0, "adv_actions": a1, "notes": notes, "joue": bool(a1) or not arm["at_S"]}
            if self.obs[0] is None: r["status"] = "politique_morte_a_S+1"; res[name] = r; continue
            st = self.ms.views[0].cur[0]
            r["adv_S1"] = self.adv_state(); r["inc_adv_S1"] = self.incoming_from_adv()
            r["policy_S1"] = {"tiles": int(st["self"]["tiles"]), "troops": int(round(st["self"]["troops"])), "maxTroops": int(round(st["self"]["maxTroops"]))}
            r["adv_slot"] = self.adv_slot_in_policy()
            r["obs"] = copy.deepcopy(self.obs[0]); r["obs_hash"] = F.obs_hash(self.obs[0])
            self.arm_snaps[name] = self._snap(); r["follow"] = []
            for rep in range(int(sp["observe"].get("rng_reps", 1))):
                self._restore(self.arm_snaps[name])
                capL = sp["family"] == "invasion_navale" and name == "N_naval" and rep == 0
                capA = landing_n if (sp["family"] == "invasion_navale" and name == "C_none" and rep == 0) else None
                fo, cap = self._follow2(f"{self.seed}|F{rep}", arm.get("after_S1", "passive"), capture_landing=capL, capture_at=capA)
                r["follow"].append(fo)
                if cap: r["obs_L"] = cap.pop("obs"); r["landing"] = cap
                if capL: landing_n = (r.get("landing") or {}).get("n")
            res[name] = r
        return res

    def reinject_sham(self, arm):
        out = []
        for rep in range(int(self.spec["observe"].get("rng_reps", 1))):
            self._restore(self.arm_snaps[arm]); fo, _ = self._follow2(f"{self.seed}|F{rep}", self.spec["arms"][arm].get("after_S1", "passive"), first_edits={"L3": H.identity_edit()}); out.append(fo)
        return out


def cmd_engine(a):
    spec = F.load_spec(a.spec); m = load_model(a.ckpt); prov = provenance(a.ckpt)
    from ofsi.rl2.neural_lab.rerun import PREREG_RERUN, PREREG_RERUN_AMENDEMENT_1, PREREG_RERUN_AMENDEMENT_2, PREREG_RERUN_AMENDEMENT_3
    seeds = [f"{spec['seeds']['prefix']}{i:03d}" for i in range(a.n_total or int(spec["seeds"]["n"]))][a.start:]
    if a.n: seeds = seeds[:a.n]
    out = {"prereg": {"PREREG_RERUN": PREREG_RERUN, "AMENDEMENT_1": PREREG_RERUN_AMENDEMENT_1, "AMENDEMENT_2": PREREG_RERUN_AMENDEMENT_2, "AMENDEMENT_3": PREREG_RERUN_AMENDEMENT_3}, "spec": spec, "spec_hash": F.spec_hash(spec), "provenance": prov, "instances": [], "extension": {"start": a.start, "n_total": a.n_total or None}}; npz = {}
    t0 = time.time(); main = FAMILIES[spec["family"]]["main"][0]
    for ii, seed in enumerate(seeds, start=a.start):
        ex = FamilyExecutor(spec, m, ckpt_sha=prov["ckpt_sha256"][:16], fast=a.fast)
        try:
            rec = ex.setup_instance(seed); rec["i"] = ii
            if rec["status"] == "bifurcation":
                fid = ex.fidelity_check(); rec["fidelite"] = fid
                if not fid["passe"]: rec["status"] = "fidelite_echouee"
            if rec["status"] == "bifurcation":
                arms = ex.run_arms(); rec["arms"] = {}
                for name, r in arms.items():
                    for key in ("obs", "obs_L"):
                        if key in r:
                            for k, v in r[key].items(): npz[f"{ii}|{name}{'' if key == 'obs' else '@L'}|{k}"] = v
                    rec["arms"][name] = {k: v for k, v in r.items() if k not in ("obs", "obs_L")}
                if "obs_hash" in arms.get(main, {}):
                    sham = ex.reinject_sham(main); nat = arms[main]["follow"]
                    rec["sham_identique"] = all(x["first_action"] == y["first_action"] and x["milestones"] == y["milestones"] for x, y in zip(sham, nat))
        except Exception as e:
            import traceback; rec = {"seed": seed, "i": ii, "status": "erreur", "erreur": repr(e)[:300], "trace": traceback.format_exc()[-800:]}
        finally: ex.close()
        out["instances"].append(rec); print(f"[{ii}] {seed} {rec['status']} dec={rec.get('decision')} {round(time.time() - t0)}s", flush=True)
    out["duree_s"] = round(time.time() - t0, 1)
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(a.out.replace(".json", "_obs.npz"), **npz)
    out["obs_npz"] = a.out.replace(".json", "_obs.npz"); out["obs_npz_sha256"] = file_sha(out["obs_npz"])
    json.dump(jsonable(out), open(a.out, "w"), indent=1); print("ecrit", a.out)


# ================================================================== ANALYSE
def lo_ap_adv(r, adv_slot):
    """log P(ATTACK_PLAYER et pointeur = adversaire) - log P(STOP) au 1er sous-pas ; None si illegal."""
    if adv_slot is None or "ptr_lp_ATTACK_PLAYER" not in r or not bool(r["legal_ATTACK_PLAYER"][0]): return None
    j = S.OFF["players"][0] + adv_slot
    if not bool(r["ptr_any_ATTACK_PLAYER"][0]) or not np.isfinite(float(r["ptr_lp_ATTACK_PLAYER"][0, j])) or float(r["ptr_lp_ATTACK_PLAYER"][0, j]) < -1e8: return None
    return float(r["lp_type"][0, S.T["ATTACK_PLAYER"]] + r["ptr_lp_ATTACK_PLAYER"][0, j] - r["lp_type"][0, S.T["STOP"]])


METRICS2 = ("value", "lo_aggr_vs_stop", "lo_ap_adv_vs_stop", "p_stop", "p_ATTACK_NEUTRAL", "p_ATTACK_PLAYER", "p_BOAT", "p_CANCEL_ATTACK", "p_BUILD_Defense Post",
            "efrac_ATTACK_NEUTRAL", "efrac_ATTACK_PLAYER", "p_ptr_adv_given_ATTACK_PLAYER")
OBS_GROUPS = {"self": ("self",), "joueurs": ("players", "pmask"), "attaques": ("atts", "amask"), "grille": ("grid",), "unites": ("units", "umask"), "banque": ("bank", "bmask"), "masques": ("type_mask", "ptr_mask")}


def metrics_of(m, o, adv_slot, edits=None):
    s, r = summ(m, o, adv_slot, edits); s["lo_ap_adv_vs_stop"] = lo_ap_adv(r, adv_slot); return s, r


def obs_diff_groups(oa, ob):
    """Groupes d'entrees dont le contenu differe entre deux observations (numpy)."""
    return {g: any(not np.array_equal(np.asarray(oa[k]), np.asarray(ob[k])) for k in ks if k in oa) for g, ks in OBS_GROUPS.items()}


def contrast_block(S1, pairs, xa, xb, metrics=METRICS2):
    c = {}
    for k in metrics:
        d = [(S1[i][xa][k] - S1[i][xb][k]) if (S1[i].get(xa, {}).get(k) is not None and S1[i].get(xb, {}).get(k) is not None) else None for i in pairs]
        c[k] = {**boot_mean(d), **sign_test(d)}
    return c


def cmd_analyse(a):
    raws = [json.load(open(p)) for p in a.raw]; raw = raws[0]; m = load_model(a.ckpt); spec = raw["spec"]; fam = FAMILIES[spec["family"]]
    insts = [r for rr in raws for r in rr["instances"]]
    class _NPZ:
        def __init__(self, zs): self.zs = zs; self.files = [k for z in zs for k in z.files]; self.where = {k: z for z in zs for k in z.files}
        def __getitem__(self, k): return self.where[k][k]
    npz = _NPZ([np.load(rr["obs_npz"]) for rr in raws])
    def onp(i, arm):
        pre = f"{i}|{arm}|"; return {k[len(pre):]: npz[k] for k in npz.files if k.startswith(pre)}
    res = {"famille": spec["family"], "n_instances_total": len(insts), "statuts": {}, "exclusions": [], "sham_identique": None}
    for r in insts: res["statuts"][r["status"]] = res["statuts"].get(r["status"], 0) + 1
    bif = [r for r in insts if r.get("status") == "bifurcation" and "arms" in r]
    res["sham_identique"] = f"{sum(1 for r in bif if r.get('sham_identique'))}/{sum(1 for r in bif if 'sham_identique' in r)}"
    res["fidelite"] = f"{sum(1 for r in insts if r.get('fidelite', {}).get('passe'))}/{sum(1 for r in insts if 'fidelite' in r)}"
    valid = []
    for r in bif:
        A = r["arms"]; i = r["i"]; ok = all(onp(i, arm) for arm in fam["main"]); why = None
        if spec["family"] == "cible_faible":
            W, Fo = A.get("W_faible", {}), A.get("F_fort", {})
            if not ok: why = "observation manquante"
            elif not W.get("adv_actions"): why = "manipulation W impossible (intent illegal : neutre ou tiers)"
            elif not (W["adv_S1"]["troops"] < 0.5 * max(1, Fo["adv_S1"]["troops"])): why = f"manipulation W non visible (troupes adv W {W['adv_S1']['troops']} vs F {Fo['adv_S1']['troops']})"
        else:
            Nn = A.get("N_naval", {})
            if not ok: why = "observation manquante"
            elif not Nn.get("adv_actions"): why = "transport illegal"
            elif Nn["adv_S1"]["transports"] < 1: why = "aucun transport en mer a S+1"
        if why: res["exclusions"].append({"i": i, "raison": why}); continue
        valid.append(r)
    res["n_paires_valides"] = len(valid)
    S1 = {}; Rr = {}
    for r in valid:
        i = r["i"]; S1[i] = {}; Rr[i] = {}
        for arm in fam["arms"]:
            o = onp(i, arm)
            if not o: continue
            s, rr = metrics_of(m, collate([o], "cpu"), r["arms"][arm].get("adv_slot")); S1[i][arm] = s; Rr[i][arm] = rr
        if spec["family"] == "invasion_navale":
            for arm in ("N_naval", "C_none"):
                o = onp(i, arm + "@L")
                if o: S1[i][arm + "@L"], _ = metrics_of(m, collate([o], "cpu"), r["arms"][arm].get("landing", {}).get("adv_slot"))
    ids = list(S1)
    contr = {}
    for xa, xb in spec["contrasts"]: contr[f"{xa}-{xb}"] = contrast_block(S1, ids, xa, xb)
    if spec["family"] == "invasion_navale":
        idsL = [i for i in ids if "N_naval@L" in S1[i] and "C_none@L" in S1[i]]
        contr["N_naval@L-C_none@L"] = {**contrast_block(S1, idsL, "N_naval@L", "C_none@L"), "n_atterrissages_apparies": len(idsL)}
        res["atterrissage"] = {"n_instances_valides": len(valid), "atterrissage_observe_rep0": sum(1 for r in valid if r["arms"]["N_naval"]["follow"][0]["landing_n"] is not None),
                               "decision_atterrissage": [r["arms"]["N_naval"]["follow"][0]["landing_n"] for r in valid],
                               "T_terre_jouable": sum(1 for r in valid if r["arms"]["T_terre"].get("adv_actions"))}
    xa, xb = fam["main"]; ps = [contr[f"{xa}-{xb}"][k]["p_exact_bilateral"] for k in fam["primary"]]
    tests = [(f"{xa}-{xb}", k, p) for k, p in zip(fam["primary"], ps)]
    if spec["family"] == "invasion_navale":
        for k in fam["primary"]: tests.append(("N_naval@L-C_none@L", k, contr["N_naval@L-C_none@L"][k]["p_exact_bilateral"]))
    res["tests_primaires"] = [{"contraste": c, "metrique": k, "p": p} for c, k, p in tests]
    hol = PW.holm([p if p is not None else 1.0 for _, _, p in tests], 0.05)
    for t, h in zip(res["tests_primaires"], hol): t.update(rejet_holm_famille=bool(h["rejet"]), p_ajuste_famille=h["p_ajuste"])
    res["contrastes"] = contr
    res["etats_S1"] = {str(i): S1[i] for i in ids}
    # difference d'observation par groupe (structure de ce que la politique PEUT voir)
    dif = {}
    for xa2, xb2 in spec["contrasts"] + ([["N_naval@L", "C_none@L"]] if spec["family"] == "invasion_navale" else []):
        cnt = {g: 0 for g in OBS_GROUPS}; n = 0
        for r in valid:
            oa, ob = onp(r["i"], xa2), onp(r["i"], xb2)
            if not oa or not ob: continue
            n += 1
            for g, v in obs_diff_groups(oa, ob).items(): cnt[g] += int(v)
        dif[f"{xa2}-{xb2}"] = {"n": n, **{g: f"{c}/{n}" for g, c in cnt.items()}}
    res["difference_observation_par_groupe"] = dif
    # patching par groupe d'entrees (contraste principal ; masques de la reference conserves)
    pk = "lo_ap_adv_vs_stop" if spec["family"] == "cible_faible" else "lo_aggr_vs_stop"
    patch = {}
    for g, keys in GROUPS.items():
        rv, rl = [], []
        for r in valid:
            i = r["i"]; oA, oB = onp(i, xa), onp(i, xb)
            if not oA or not oB: continue
            oP = dict(oB)
            for k in keys: oP[k] = oA[k]
            sn, _ = metrics_of(m, collate([oP], "cpu"), r["arms"][xb].get("adv_slot"))
            for key, lst in (("value", rv), (pk, rl)):
                den = None if (S1[i][xa][key] is None or S1[i][xb][key] is None) else S1[i][xa][key] - S1[i][xb][key]
                lst.append(None if (den is None or sn[key] is None or abs(den) < 1e-3) else (sn[key] - S1[i][xb][key]) / den)
        patch[g] = {"recup_value": boot_mean(rv), f"recup_{pk}": boot_mean(rl)}
    res["patching_groupes"] = {"contraste": f"{xa}-{xb}", "metrique": pk, "groupes": patch, "note": "part du contraste recuperee en copiant le groupe de xa dans xb ; masques de xb conserves"}
    # issues de suivi (EXPLORATOIRE)
    def mil(r, arm, k="20", rep=None):
        fs = r["arms"][arm]["follow"] if rep is None else [r["arms"][arm]["follow"][rep]]
        vals = [f["milestones"].get(k, f["milestones"].get(int(k), {})) for f in fs]; return vals
    out = {}
    for xa2, xb2 in spec["contrasts"]:
        dt, dat, da, natt, b10, b01 = [], [], [], [], 0, 0
        for r in valid:
            if "follow" not in r["arms"].get(xa2, {}) or "follow" not in r["arms"].get(xb2, {}): continue
            for fa, fb in zip(r["arms"][xa2]["follow"], r["arms"][xb2]["follow"]):
                ma = fa["milestones"].get("20", fa["milestones"].get(20, {})); mb = fb["milestones"].get("20", fb["milestones"].get(20, {}))
                dt.append((ma.get("tiles") or 0) - (mb.get("tiles") or 0))
                if ma.get("adv_tiles") is not None and mb.get("adv_tiles") is not None: dat.append(ma["adv_tiles"] - mb["adv_tiles"])
                natt.append(fa["n_attaques_sur_adv"] - fb["n_attaques_sur_adv"])
                xa_al, xb_al = bool(ma.get("alive")), bool(mb.get("alive")); b10 += xa_al and not xb_al; b01 += xb_al and not xa_al
        out[f"{xa2}-{xb2} @20"] = {"d_tuiles_politique": boot_mean(dt), "d_tuiles_adversaire": boot_mean(dat), "d_n_attaques_politique_sur_adv": boot_mean(natt),
                                   "vivant_discordants(a seul, b seul)": [b10, b01], "mcnemar_p": float(PW.mcnemar_exact_p(b10, b01)) if b10 + b01 else None}
    out["note"] = "EXPLORATOIRE ; paires = instances x repetitions RNG (non independantes : IC optimistes)"
    res["issues_suivi"] = out
    json.dump(jsonable(res), open(a.out, "w"), indent=1, ensure_ascii=False); print("ecrit", a.out)


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("engine"); e.add_argument("--ckpt", required=True); e.add_argument("--spec", required=True); e.add_argument("--out", required=True)
    e.add_argument("--n-total", type=int, default=0); e.add_argument("--start", type=int, default=0); e.add_argument("--n", type=int, default=0); e.add_argument("--fast", default=None)
    n = sub.add_parser("analyse"); n.add_argument("--ckpt", required=True); n.add_argument("--raw", required=True, nargs="+"); n.add_argument("--out", required=True)
    a = ap.parse_args(); {"engine": cmd_engine, "analyse": cmd_analyse}[a.cmd](a)


if __name__ == "__main__":
    main()
