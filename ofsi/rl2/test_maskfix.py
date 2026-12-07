"""OFSI_MASKFIX (opt-in, defaut OFF) : masques EXACTS de ATTACK_NEUTRAL (STR-002/085) et DELETE_UNIT, contre-verifies par le MOTEUR (oracle d'acceptation), pas par relecture du code.
1) adaptateur SANS le drapeau : state2 ne contient ni neutralFront ni delOk (sortie legacy inchangee) ;
2) partie reelle (FourIslands compacte, 10 bots, overrides de TEST infiniteGold/instantBuild comme test_escort.py) avec le drapeau : a chaque decision,
   - oracle ATTACK_NEUTRAL (decisions SANS attaque neutre en cours, sinon le moteur fusionne les deux) : attaque neutre de 1 % des troupes, UN tick ; acceptee <=> une attaque sortante SANS cible existe apres le tick.
     Exige : acceptee == neutralFront sur toutes les decisions, avec des cas des DEUX signes (terre neutre epuisee en fin d'expansion) ;
   - oracle DELETE_UNIT : quand une suppression est tentee, acceptee <=> win.canDeleteUnit passe a False (recordDeleteUnit n'est appele qu'apres toutes les gardes, cooldown 300 ticks).
     Exige : acceptee == (delOk ET canDeleteUnit) pour chaque tentative, y compris des tentatives REFUSEES (navire de guerre en mer) ;
3) build_obs : masque legacy inchange sans le drapeau ; avec le drapeau ATTACK_NEUTRAL/DELETE_UNIT suivent neutralFront/delOk/canDeleteUnit ; champ manquant -> RuntimeError (jamais de repli silencieux) ;
4) provenance : OFSI_MASKFIX absent du manifeste par defaut (manifestes existants identiques), present et effectif quand il est active.
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share PYTHONPATH=. nice -n 19 python ofsi/rl2/test_maskfix.py [--n 220] [--seed maskfix-1]"""
import os, sys, copy, random, argparse, pathlib, json, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
os.environ["OFSI_MASKFIX"] = "1"
import numpy as np
from ofsi.rl2 import space as S
from ofsi.rl2.env2 import Session

FAIL = []
def check(name, ok, info=""):
    print(("PASS " if ok else "ECHEC ") + name + (f" — {info}" if info else ""), flush=True)
    if not ok: FAIL.append(name)

CFG = {"map": "FourIslands", "compact": True, "bots": 10, "difficulty": "Medium", "overtime": True, "overrides": {"infiniteGold": True, "instantBuild": True}}


def legacy_adapter(seed):
    os.environ["OFSI_MASKFIX"] = "0"; S.MASKFIX = False
    try: s = Session(20, 10)
    finally: os.environ["OFSI_MASKFIX"] = "1"
    try:
        obs = s.start(CFG, seed); pl = np.flatnonzero(obs["ptr_mask"][S.T["SPAWN"]]); s.apply([(S.T["SPAWN"], int(pl[0]), 0)]); s.spawn_wait(); st = s.last["state"]
        return "neutralFront" not in st["self"] and all("delOk" not in u for u in st["units"])
    finally: s.close(); S.MASKFIX = True


def attack_count(st): return sum(1 for a in st["outgoingAttacks"] if a["target"] is None)


def game(n, seed):
    rng = random.Random(11); sess = Session(20, n + 50); an = collections.Counter(); dl = collections.Counter(); samples = []; mism_a, mism_d = [], []
    try:
        obs = sess.start(CFG, seed); pl = np.flatnonzero(obs["ptr_mask"][S.T["SPAWN"]]); sess.apply([(S.T["SPAWN"], int(pl[0]), 0)]); sess.spawn_wait(); obs = sess.observe()
        for d in range(n):
            st = sess.last["state"]
            if "self" not in st or not st["self"]["alive"] or sess.last.get("winner") is not None: break
            if not samples or (len(samples) < 3 and st["units"] and st["self"]["troops"] > 2000): samples.append(copy.deepcopy(st))
            nf = bool(st["self"]["neutralFront"]); s = st["self"]
            # --- oracle ATTACK_NEUTRAL (1 tick) ---
            if s["troops"] > 100 and attack_count(st) == 0:          # oracle EXACT seulement sans attaque neutre en cours (sinon le moteur FUSIONNE la nouvelle dans l'ancienne : compte inchange)
                a0 = 0; r = sess.e.step_state(1, [{"type": "attack", "targetID": None, "troops": max(1, int(s["troops"] * 0.01)), "clientID": sess.cid}])
                acc = attack_count(r["state"]) > a0 if "self" in r["state"] else None
                if acc is not None:
                    an[(nf, acc)] += 1
                    if acc != nf: mism_a.append((d, st["tick"], nf, acc))
                sess.last = r; st = r["state"]
                if "self" not in st or not st["self"]["alive"]: break
            obs = sess.observe(); st, costs, cands = sess.cur
            # --- oracle DELETE_UNIT : tenter de supprimer (a) un navire de guerre en mer si present, sinon (b) une structure, 1 decision sur 4 ---
            ws = [u for u in st["units"] if u["type"] == "Warship"]; structs = [u for u in st["units"] if u["type"] in ("City", "Defense Post", "Port", "Factory")]
            tgt = (ws[0] if ws and rng.random() < 0.6 else (structs[0] if structs and rng.random() < 0.5 else None)) if d % 4 == 0 else None
            acts = []
            tm = obs["type_mask"]
            for k in ("BUILD_Port", "BUILD_Warship", "BUILD_City", "ATTACK_NEUTRAL", "BOAT", "MOVE_WARSHIPS"):
                t = S.T[k]
                if tm[t] and len(acts) < S.M_SUB and rng.random() < 0.7:
                    p = np.flatnonzero(obs["ptr_mask"][t]); acts.append((t, int(rng.choice(list(p))) if len(p) else 0, 12 if k == "ATTACK_NEUTRAL" else 6))
            if tgt is not None:
                exp = bool(tgt["delOk"]) and bool(st["win"]["canDeleteUnit"]); j = st["units"].index(tgt)
                legal = bool(obs["ptr_mask"][S.T["DELETE_UNIT"], S.OFF["myunit"][0] + j]) if j < S.N_UNITS else None
                r = sess.e.step_state(1, [{"type": "delete_unit", "unitId": tgt["id"], "clientID": sess.cid}]); sess.last = r
                if "self" in r["state"]:
                    acc = bool(st["win"]["canDeleteUnit"]) and not bool(r["state"]["win"]["canDeleteUnit"])
                    dl[(tgt["type"], tgt["delOk"], acc)] += 1
                    if acc != exp or (legal is not None and legal != exp): mism_d.append((d, tgt["type"], tgt["delOk"], st["win"]["canDeleteUnit"], acc, legal))
                obs = sess.observe(); st, costs, cands = sess.cur
                acts = [a for a in acts if a[0] != S.T["DELETE_UNIT"]]
                acts = [a for a in acts if obs["type_mask"][a[0]] and (a[0] in S.NO_PTR or obs["ptr_mask"][a[0], a[1]])]
            sess.apply(acts); obs = sess.observe() if "self" in sess.last["state"] else None
            if obs is None: break
    finally: sess.close()
    return an, dl, mism_a, mism_d, samples, d + 1


def obs_checks(samples):
    st = copy.deepcopy(next((x for x in samples if x["units"] and x["self"]["troops"] > 2000), samples[-1])); costs = {}; cands = {}; ctx = {"land_total": 1000, "n_start": 11, "grid": np.zeros((4, S.G, S.G), np.float32)}
    A, D, o0 = S.T["ATTACK_NEUTRAL"], S.T["DELETE_UNIT"], S.OFF["myunit"][0]
    st["self"]["troops"] = max(st["self"]["troops"], 5000)
    def bo(x, flag): S.MASKFIX = flag; return S.build_obs(x, costs, cands, ctx)
    try:
        x = copy.deepcopy(st); x["self"]["neutralFront"] = False; leg = bo(x, False); fix = bo(x, True)
        check("legacy (drapeau OFF) : ATTACK_NEUTRAL legal sur troupes seules, champs ignores", bool(leg["type_mask"][A]))
        check("MASKFIX : ATTACK_NEUTRAL masque sans frontiere neutre", not fix["type_mask"][A])
        x["self"]["neutralFront"] = True; check("MASKFIX : ATTACK_NEUTRAL legal avec frontiere neutre", bool(bo(x, True)["type_mask"][A]))
        y = copy.deepcopy(st); [u.pop("delOk", None) for u in y["units"]]; y["self"].pop("neutralFront", None)
        same = all(np.array_equal(bo(y, False)[k], leg[k]) for k in ("type_mask", "ptr_mask", "self", "bank")) if True else False
        check("legacy : etat SANS les nouveaux champs -> observation identique (masques, self, banque)", same)
        try: bo(y, True); raised = False
        except RuntimeError: raised = True
        check("MASKFIX : champ absent -> RuntimeError (pas de repli silencieux)", raised)
        if st["units"]:
            z = copy.deepcopy(st); z["self"]["neutralFront"] = True
            for u in z["units"]: u["delOk"] = True
            z["win"]["canDeleteUnit"] = True; okrow = bo(z, True)["ptr_mask"][D, o0:o0 + S.N_UNITS].copy()
            exp = np.array([u["type"] not in ("Transport", "Trade Ship", "Train") for u in z["units"]][:S.N_UNITS] + [False] * (S.N_UNITS - min(S.N_UNITS, len(z["units"]))))
            check("MASKFIX : delOk + cooldown -> meme ligne que legacy (hors types exclus)", np.array_equal(okrow, exp))
            z["win"]["canDeleteUnit"] = False; check("MASKFIX : cooldown non expire -> DELETE_UNIT masque", not bo(z, True)["type_mask"][D])
            z["win"]["canDeleteUnit"] = True; z["units"][0]["delOk"] = False; check("MASKFIX : unite hors terre/territoire -> pointeur masque", not bo(z, True)["ptr_mask"][D, o0])
        else: check("etat avec unites pour le test DELETE_UNIT", False, "aucune unite")
    finally: S.MASKFIX = True


def prov_checks():
    from ofsi.rl2 import eval_resume as R
    os.environ["OFSI_MASKFIX"] = "0"; S.MASKFIX = False
    try: off = R.perf_provenance()
    finally: os.environ["OFSI_MASKFIX"] = "1"; S.MASKFIX = True
    on = R.perf_provenance()
    check("provenance par defaut : aucune cle OFSI_MASKFIX (manifestes existants inchanges)", "OFSI_MASKFIX" not in off["flags"] and "OFSI_MASKFIX" not in off["effective"])
    check("provenance MASKFIX=1 : demande ET effectif enregistres", on["flags"].get("OFSI_MASKFIX") == "1" and on["effective"].get("OFSI_MASKFIX") is True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=220); ap.add_argument("--seed", default="maskfix-1"); a = ap.parse_args()
    assert S.MASKFIX
    check("adaptateur sans OFSI_MASKFIX : state2 legacy (ni neutralFront ni delOk)", legacy_adapter(a.seed))
    an, dl, ma, md, samples, nd = game(a.n, a.seed)
    print("   ATTACK_NEUTRAL (neutralFront, acceptee) :", dict(an), "; DELETE_UNIT (type, delOk, acceptee) :", {str(k): v for k, v in dl.items()}, flush=True)
    check(f"ATTACK_NEUTRAL : neutralFront == acceptation moteur sur {sum(an.values())} decisions ({nd} jouees)", not ma and sum(an.values()) > 0, f"ecarts {ma[:5]}")
    check("ATTACK_NEUTRAL : cas des deux signes observes (frontiere neutre presente ET epuisee)", an[(True, True)] > 0 and an[(False, False)] > 0, json.dumps({str(k): v for k, v in an.items()}))
    check(f"DELETE_UNIT : (delOk ET cooldown) == acceptation moteur == masque sur {sum(dl.values())} tentatives", not md and sum(dl.values()) > 0, f"ecarts {md[:5]}")
    check("DELETE_UNIT : au moins une tentative acceptee et une refusee", any(k[2] for k in dl) and any(not k[2] for k in dl), json.dumps({str(k): v for k, v in dl.items()}))
    obs_checks(samples); prov_checks()
    print("test_maskfix :", "OK" if not FAIL else f"{len(FAIL)} ECHEC(S) : {FAIL}"); sys.exit(1 if FAIL else 0)
