"""DIAGNOSTIC des morts precoces (docs/DIAGNOSTIC_MORTS_PRECOCES.md) : rejoue UNE partie d'eval_big a l'identique (meme fonction `play`, meme spec, memes drapeaux)
et journalise en plus, EN LECTURE SEULE, l'etat compact de l'agent apres CHAQUE decision (tuiles, troupes, or, unites, attaques entrantes/sortantes, actions emises).
Aucune regle de jeu, aucun generateur aleatoire ni aucune decision n'est modifie : on enveloppe seulement Session.apply pour copier quelques champs de l'etat retourne.

Agents : ceux d'eval_big (ex. "spawngreedy:runs/_snap/spawn_it1_e08.pt", "teacher5", "switch:K:A|B") + "relay:K1:K2:A|B" = A jusqu'a la decision K1, B de K1+1 a K2, puis A de nouveau
(contrefactuel « v5 pendant K decisions » ; B est cree une seule fois et garde son etat interne pendant sa fenetre ; A reprend avec son flux RNG global courant).
--warm : construit le modele une fois AVANT la partie (cache chaud du processus de travail d'eval_big : l'initialisation du modele ne consomme alors plus le RNG torch apres torch.manual_seed).
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share .venv/bin/python ofsi/rl2/diag_deaths.py --agent spawngreedy:runs/_snap/spawn_it1_e08.pt --id 19 --warm --out reports/diag_morts/e08_19.json"""
import sys, os, json, time, pathlib, argparse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))


def compact(st, acts=None):
    me = st.get("self")
    if me is None: return None
    byid = {q["id"]: q for q in st.get("players", [])}; inc = [a for a in st.get("incomingAttacks", []) if not a.get("retreating")]
    out = {"tick": st.get("tick"), "tiles": me["tiles"], "troops": round(me["troops"]), "maxTroops": round(me["maxTroops"]), "gold": round(me["gold"]), "alive": me["alive"], "units": dict(me["units"]),
           "inc": [[a["from"], round(a["troops"]), str((byid.get(a["from"]) or {}).get("type")), round((byid.get(a["from"]) or {}).get("troops") or 0), (byid.get(a["from"]) or {}).get("tiles")] for a in sorted(inc, key=lambda a: -a["troops"])[:4]],
           "out": [[a.get("to") or a.get("target"), round(a["troops"])] for a in st.get("outgoingAttacks", [])][:6], "nalive": st.get("nOthersAlive")}
    others = sorted((q for q in st.get("players", []) if q.get("id") != me.get("id") and q.get("alive", True)), key=lambda q: -(q.get("tiles") or 0))[:3]
    out["top3"] = [[q["id"], str(q.get("type")), q.get("tiles"), round(q.get("troops") or 0)] for q in others]
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--agent", required=True); ap.add_argument("--id", type=int, required=True); ap.add_argument("--maps", default="Europe,NorthAmerica,Asia"); ap.add_argument("--bots", default="20,100")
    ap.add_argument("--games", type=int, default=5); ap.add_argument("--seed0", type=int, default=72000000); ap.add_argument("--horizon", type=int, default=2500); ap.add_argument("--warm", action="store_true"); ap.add_argument("--out", required=True)
    ap.add_argument("--trace-decisions", type=int, default=0); ap.add_argument("--decode-seed", type=int, default=None, help="graine torch du decodage de l'agent neuronal (defaut : celle d'eval_big, 0) ; pour mesurer la variance due au seul echantillonnage")
    ap.add_argument("--teacher-seed", type=int, default=None, help="graine du professeur v5 (defaut : spec _id comme eval_big)")
    ap.add_argument("--spawn-at", default=None, help="X,Y : force l'apparition sur le candidat le plus proche (contrefactuel d'apparition)"); a = ap.parse_args()
    if a.seed0 >= 82000000: sys.exit("graines reservees (>= 82 000 001) interdites")
    from ofsi.rl2 import eval_big as EB, env2 as E2, eval_resume as ER
    spec = next(s for s in EB.specs(a.maps.split(","), [int(x) for x in a.bots.split(",")], ["Medium"], a.games, a.seed0) if s["_id"] == a.id)
    if spec["map"] in ("GiantWorldMap", "Australia", "MiddleEast"): sys.exit("carte reservee")
    log = []; orig_apply = E2.Session.apply
    def apply(self, actions):
        if a.spawn_at:                                           # CONTREFACTUEL d'apparition : l'ordre SPAWN de l'agent est redirige vers le candidat le plus proche de (X,Y) (memes candidats que ceux offerts a l'agent)
            from ofsi.rl2 import space as S
            sx, sy = (int(v) for v in a.spawn_at.split(",")); cands = self.cur[2].get("spawn") or []; o0 = S.OFF["spawn"][0]
            if cands and any(x[0] == S.T["SPAWN"] for x in actions):
                j = min(range(len(cands)), key=lambda j: (cands[j][0] - sx) ** 2 + (cands[j][1] - sy) ** 2)
                actions = [((t, o0 + j, par) if t == S.T["SPAWN"] else (t, p, par)) for t, p, par in actions]; log.append({"spawn_force": [cands[j][0], cands[j][1]], "demande": [sx, sy]})
        r = orig_apply(self, actions)
        try:
            from ofsi.rl2 import space as S
            c = compact(r["state"]);
            if c is not None: c["acts"] = [S.TYPES[x[0]] for x in actions]; c["d"] = sum(1 for x in log if "tick" in x); log.append(c)
        except Exception as e: log.append({"erreur_log": str(e)[:100]})
        return r
    E2.Session.apply = apply
    agent = a.agent
    if a.decode_seed is not None:
        from ofsi.rl2 import league as L; _mk0 = L.make_agent
        L.make_agent = lambda spec_, seed=0, **kw: _mk0(spec_, seed=a.decode_seed, **kw)
    if a.teacher_seed is not None:
        _sp = dict(spec); spec_seed = a.teacher_seed
        from ofsi.rl2 import league as L; _TA = L.TeacherAgent
        class _TAs(_TA):
            def __init__(self, cls, seed=0, **kw): super().__init__(cls, spec_seed, **kw)
        L.TeacherAgent = _TAs
    if agent.startswith("relay:"):
        k1, k2, ab = agent[6:].split(":", 2); _A, _B = ab.split("|", 1); reseed = int(_B[6:]) if _B.startswith("reseed") else None
        class Relay:
            """A jusqu'a K1, B de K1+1 a K2, puis A. B = "reseed<N>" : TEMOIN de perturbation = A continue mais le RNG global torch est reinitialise (graine N) a la decision K1+1."""
            def __init__(self, A, B, k): self.a, self.b, self.n, self.k1, self.k2 = A, B, 0, int(k1), int(k2)
            def act(self, obs, st, costs, cands):
                self.n += 1
                if reseed is not None:
                    if self.n == self.k1 + 1: import torch; torch.manual_seed(reseed)
                    return self.a.act(obs, st, costs, cands)
                ag = self.b if self.k1 < self.n <= self.k2 else self.a; return ag.act(obs, st, costs, cands)
        ER.SwitchAgent = Relay; agent = f"switch:0:{_A}|{_A if reseed is not None else _B}"
    if a.warm:
        from ofsi.rl2.league import make_agent
        for part in agent.replace("switch:", "").split("|"):
            p = part.split(":", 1)[1] if part[:1].isdigit() else part
            if p.endswith(".pt"): make_agent(p)
    t0 = time.time(); job = (spec, agent, a.horizon) + (({"trace_decisions": a.trace_decisions},) if a.trace_decisions else ())
    r = EB.play(job); dt = round(time.time() - t0)
    r.pop("_trace_decisions", None) if not a.trace_decisions else None
    res = {"agent_demande": a.agent, "warm": a.warm, "spec": spec, "secondes": dt, "resultat": {k: r.get(k) for k in ("end", "win", "steps", "tick", "spawn", "tuiles_hist", "tuiles_max_observees", "rang", "part_territoire", "ledger", "error")},
           "integrite": r.get("integrite"), "trajectoire": log, **({"decisions": r.get("_trace_decisions")} if a.trace_decisions else {})}
    p = pathlib.Path(a.out); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(res, default=lambda o: float(o) if hasattr(o, "__float__") else str(o)), encoding="utf-8")
    print(a.agent, "id", a.id, spec["map"], spec["bots"], "->", r.get("end"), "decisions", r.get("steps"), "tick", r.get("tick"), "tuiles_hist", r.get("tuiles_hist"), f"{dt}s", r.get("error", "")[:300] if r.get("error") else "", flush=True)


if __name__ == "__main__":
    main()
