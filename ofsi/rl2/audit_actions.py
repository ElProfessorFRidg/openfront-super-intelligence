"""AUDIT TECHNIQUE des 32 types d'action (niveau 1 : couverture technique). Scenario de TEST (jamais d'entrainement/evaluation) : overrides infiniteGold + instantBuild du moteur officiel,
pour que les mecaniques couteuses (SAM 1,5 M, silo 1 M, bombes H 5 M / MIRV 25 M) deviennent atteignables. Un professeur de base joue la partie ; a chaque decision, si un type encore non teste a un masque
VRAI, on l'injecte avec un pointeur choisi parmi les emplacements autorises par le masque. Pour chaque type : decisions ou le masque etait vrai (disponibilite), tentatives, executions (decodage), acceptations
(effet d'etat mesure par `action_ledger`), tentatives necessaires. Resultat : benchmarks/audit_actions.json. N'affirme RIEN sur l'efficacite strategique (niveaux 2 et 3)."""
import sys, os, json, argparse, pathlib, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2.env2 import Session
from ofsi.rl2.league import make_agent
from ofsi.rl2 import space as S
from ofsi.rl2.action_ledger import Ledger


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--map", default="Europe"); ap.add_argument("--bots", type=int, default=20); ap.add_argument("--decisions", type=int, default=700); ap.add_argument("--seed", default="audit0001"); ap.add_argument("--out", default="benchmarks/audit_actions.json")
    ap.add_argument("--tries", type=int, default=3); a = ap.parse_args()
    ag = make_agent("teacher_threats", seed=1); sess = Session(20, a.decisions + 50); led = Ledger(); avail = collections.Counter(); tried = collections.Counter(); first = {}
    obs = sess.start({"map": a.map, "bots": a.bots, "difficulty": "Medium", "overtime": True, "overrides": {"infiniteGold": True, "instantBuild": True}}, a.seed); rng = np.random.default_rng(0); steps = 0
    while steps < a.decisions and obs is not None:
        st, costs, cands = sess.cur; was = bool(st.get("spawnPhase")); acts = ag.act(obs, st, costs, cands)
        if not was:
            tm = obs["type_mask"]
            for k, name in enumerate(S.TYPES):
                if tm[k] and name not in ("STOP", "SPAWN"): avail[name] += 1; first.setdefault(name, steps)
            todo = [k for k, name in enumerate(S.TYPES) if tm[k] and name not in ("STOP", "SPAWN") and tried[name] < a.tries and k not in {x[0] for x in acts}]
            if todo and len(acts) < S.M_SUB:
                k = int(rng.choice(todo)); sl = np.flatnonzero(obs["ptr_mask"][k]); ptr = int(rng.choice(sl)) if len(sl) else 0
                acts = list(acts) + [(k, ptr, int(rng.integers(0, len(S.FRACS))) if k in S.PARAM_TYPES else 0)]; tried[S.TYPES[k]] += 1
        r = sess.apply(acts); steps += 1
        if was: sess.spawn_wait(); obs = sess.observe(); continue
        if "self" in st and "self" in r["state"]: led.step(st, costs, cands, acts, r["state"])
        if r.get("winner") is not None or "self" not in r["state"] or not r["state"]["self"]["alive"]: break
        obs = sess.observe()
    rows = []
    for name in S.TYPES:
        c = led.summary().get(name, {}); rows.append({"type": name, "masque_vrai_decisions": int(avail[name]), "premiere_decision": first.get(name), "tentatives_injectees": int(tried[name]), "executees": c.get("executees", 0), "acceptees": c.get("acceptees", 0), "rejetees_ou_sans_effet": c.get("rejetees_ou_sans_effet", 0), "efficaces": c.get("efficaces", 0), "inefficaces": c.get("inefficaces", 0)})
    res = {"map": a.map, "bots": a.bots, "seed": a.seed, "decisions_jouees": steps, "invalid_exec_decodage": sess.invalid_exec, "exec_n": sess.exec_n, "types": rows}
    sess.close(); pathlib.Path(a.out).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{steps} decisions ; masque vrai pour {sum(1 for r in rows if r['masque_vrai_decisions'])}/{len(rows) - 2} types jouables ; acceptes : {sum(1 for r in rows if r['acceptees'])}")
    for r in rows:
        if r["tentatives_injectees"] or r["masque_vrai_decisions"]: print(f"  {r['type']:22s} masque={r['masque_vrai_decisions']:4d} injectees={r['tentatives_injectees']} exec={r['executees']} acceptees={r['acceptees']} rejetees={r['rejetees_ou_sans_effet']}")
    print("masque JAMAIS vrai :", [r["type"] for r in rows if not r["masque_vrai_decisions"] and r["type"] not in ("STOP", "SPAWN")])


if __name__ == "__main__":
    main()
