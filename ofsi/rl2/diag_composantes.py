"""CONTREFACTUEL PAR COMPOSANTE (docs/DIAGNOSTIC_COMPOSANTES.md) : rejoue UNE partie d'eval_big a l'identique (meme fonction `play`, meme spec, memes drapeaux), e08 decide jusqu'a la decision K1,
puis, de K1+1 jusqu'a la fin du suivi, UNE SEULE composante de la decision d'e08 est remplacee (le reste de la decision reste celle d'e08, echantillonnee avec le meme flux RNG).
Lecture seule : aucune regle du jeu, aucun moteur, aucun generateur du jeu n'est modifie ; on filtre/ecrete seulement la LISTE D'ACTIONS que l'agent renvoie (comme le fait deja TeacherV5 sur la sienne).
Le RNG de decodage torch est re-initialise (graine --seed) a la decision K1+1 dans TOUS les bras, temoin compris -> les bras sont apparies par graine de decodage.
Comportement RNG de NeuralAgent : CORRIGE (defaut : re-seed apres construction du modele ; OFSI_RNG_LEGACY n'est pas defini).

Bras (--arm) :
  ctrl    : e08 sans changement (temoin ; la graine de decodage est reinitialisee a K1+1 comme dans les autres bras)
  capped  : decodage `capped:` TEL QUEL (league.CAPS : ATTACK_NEUTRAL <= 0,26 et BOAT <= 0,30 ; ATTACK_PLAYER NON plafonne) a partir de K1+1  (composante (a), version litterale)
  cap5    : fraction de TOUTE attaque (ATTACK_NEUTRAL, ATTACK_PLAYER, BOAT) plafonnee a la borne que TeacherV5 appliquerait (reserve = max(1,3 x menace entrante, 0,15 x maxTroops) ; montant <= 8 500 (neutre),
            1,67 x troupes du defenseur (joueur), max(8 500 ; 1,67 x defenseur) (bateau)). Type, cible et existence de l'ordre restent ceux d'e08 : on ne fait que REDUIRE la fraction (composante (a), version v5)
  hold    : retenue : ATTACK_PLAYER contre un joueur de type NATION dont les troupes > les troupes d'e08, et BOAT dont la cible appartient a une NATION plus forte, sont supprimes de la decision (composante (b))
  city    : economie : si BUILD_City est legal (masque de type du moteur : or suffisant ET tuile candidate) et qu'e08 n'en emet pas, on ajoute un BUILD_City (tuile choisie au hasard parmi les candidates
            legales, RNG PRIVE) ; si la decision a deja M_SUB=3 ordres, on remplace le dernier ordre qui n'est ni attaque, ni bateau, ni construction (sinon on s'abstient) (composante (c))
  all     : hold + cap5 + city (bras de controle de somme, NON demande par le protocole minimal)
  city2   : POST HOC (ajoute apres avoir constate que `city` ne s'applique presque jamais) : en plus de `city`, les BUILD_* autres que City et UPGRADE sont supprimes (l'or n'est depense qu'en villes)
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share python ofsi/rl2/diag_composantes.py --id 19 --k1 93 --arm hold --seed 1 --out reports/diag_composantes/runs/c_19_k93_hold_s1.json.gz"""
import sys, os, json, time, pathlib, argparse, gzip, random
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

E08 = "spawngreedy:runs/_snap/spawn_it1_e08.pt"
ARMS = ("ctrl", "capped", "cap5", "hold", "city", "all", "city2")
RESERVED_MAPS = ("GiantWorldMap", "Australia", "MiddleEast")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--id", type=int, required=True); ap.add_argument("--k1", type=int, required=True); ap.add_argument("--arm", required=True, choices=ARMS)
    ap.add_argument("--seed", type=int, required=True, help="graine du decodage torch reinitialisee a la decision K1+1 (temoins 1, 2, 3)"); ap.add_argument("--horizon", type=int, required=True, help="decisions de suivi = decisions de la mort d'origine + 150")
    ap.add_argument("--agent", default=E08); ap.add_argument("--maps", default="Europe,NorthAmerica,Asia"); ap.add_argument("--bots", default="20,100"); ap.add_argument("--games", type=int, default=5)
    ap.add_argument("--seed0", type=int, default=72000000); ap.add_argument("--out", required=True); a = ap.parse_args()
    if a.seed0 >= 82000000: sys.exit("graines reservees (>= 82 000 001) interdites")
    if os.environ.get("OFSI_RNG_LEGACY", "") == "1": sys.exit("ce protocole exige le comportement RNG CORRIGE (OFSI_RNG_LEGACY non defini)")
    import numpy as np
    from ofsi.rl2 import eval_big as EB, env2 as E2, eval_resume as ER, space as S
    from ofsi.rl2.diag_deaths import compact
    spec = next(s for s in EB.specs(a.maps.split(","), [int(x) for x in a.bots.split(",")], ["Medium"], a.games, a.seed0) if s["_id"] == a.id)
    if spec["map"] in RESERVED_MAPS: sys.exit("carte reservee")
    log = []; orig_apply = E2.Session.apply
    def apply(self, actions):
        r = orig_apply(self, actions)
        try:
            c = compact(r["state"])
            if c is not None: c.pop("top3", None); c["acts"] = [S.TYPES[x[0]] for x in actions]; c["d"] = sum(1 for x in log if "tick" in x); log.append(c)
        except Exception as e: log.append({"erreur_log": str(e)[:100]})
        return r
    E2.Session.apply = apply
    events = []; counts = {}; costs_vus = []
    def cnt(k, n=1): counts[k] = counts.get(k, 0) + n

    class Component:
        """A (e08) jusqu'a la decision K1 ; ensuite, selon le bras, UNE composante de la decision est remplacee. Le RNG torch est re-seede a K1+1 dans tous les bras."""
        def __init__(self, A, B, k):
            self.a, self.b, self.n, self.k1, self.arm = A, B, 0, a.k1, a.arm; self.rng = random.Random(1000 + a.id)
        def act(self, obs, st, costs, cands):
            self.n += 1
            if self.n <= self.k1: return self.a.act(obs, st, costs, cands)
            if self.n == self.k1 + 1:
                import torch; torch.manual_seed(a.seed)
            acts = list((self.b if self.arm == "capped" else self.a).act(obs, st, costs, cands)); cnt("decisions_suivies")
            if self.arm in ("ctrl", "capped") or "self" not in st: return acts
            return self.transform(acts, obs, st, costs, cands)
        def transform(self, acts, obs, st, costs, cands):
            s = st["self"]; troops = float(s["troops"]); mx = float(max(1, s["maxTroops"])); pl = st["players"]; po = S.OFF["players"][0]; bo = S.OFF["boat"][0]; arm = self.arm; out = list(acts)
            if arm in ("hold", "all"):
                keep = []
                for t, ptr, par in out:
                    nm = S.TYPES[t]
                    if nm == "ATTACK_PLAYER":
                        q = pl[ptr - po]
                        if str(q.get("type")).upper() == "NATION" and float(q["troops"]) > troops:
                            cnt("hold_ATTACK_PLAYER_supprime"); events.append({"n": self.n, "k": "hold_attack", "cible": q["id"], "troupes_cible": round(float(q["troops"])), "mes_troupes": round(troops)}); continue
                    elif nm == "BOAT":
                        c = cands["boat"][ptr - bo]
                        if str(c.get("ownerType")).upper() == "NATION" and float(c.get("ownerTroops") or 0) > troops:
                            cnt("hold_BOAT_supprime"); events.append({"n": self.n, "k": "hold_boat", "troupes_cible": round(float(c.get("ownerTroops") or 0)), "mes_troupes": round(troops)}); continue
                    keep.append((t, ptr, par))
                out = keep
            if arm in ("cap5", "all"):
                threat = sum(float(x["troops"]) for x in st["incomingAttacks"] if not x["retreating"]); avail = troops - max(1.3 * threat, 0.15 * mx); new = []
                for t, ptr, par in out:
                    nm = S.TYPES[t]
                    if nm in ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT"):
                        if nm == "ATTACK_NEUTRAL": amt = min(avail, 8500.0)
                        elif nm == "ATTACK_PLAYER": amt = min(avail, 1.67 * float(pl[ptr - po]["troops"]))
                        else: amt = min(avail, max(8500.0, 1.67 * float(cands["boat"][ptr - bo].get("ownerTroops") or 0)))
                        cap = max(0.0, amt) / max(1.0, troops); f0 = float(S.FRACS[int(par)])
                        if f0 > cap:
                            ok = np.flatnonzero(S.FRACS <= cap); p2 = int(ok.max()) if len(ok) else 0; cnt("cap5_" + nm + "_reduit")
                            events.append({"n": self.n, "k": "cap5", "type": nm, "frac_e08": round(f0, 4), "frac_apres": round(float(S.FRACS[p2]), 4), "borne": round(cap, 4)}); par = p2
                        else: cnt("cap5_" + nm + "_deja_sous_la_borne")
                    new.append((t, ptr, par))
                out = new
            if arm == "city2":                                                         # POST HOC (ajoute apres avoir vu que `city` ne s'applique presque jamais, l'or etant < au cout d'une ville) : l'or n'est plus depense qu'en villes
                keep = []
                for t, ptr, par in out:
                    if (S.TYPES[t].startswith("BUILD_") and S.TYPES[t] != "BUILD_City") or S.TYPES[t] == "UPGRADE": cnt("city2_depense_autre_supprimee_" + S.TYPES[t]); continue
                    keep.append((t, ptr, par))
                out = keep
            if arm in ("city", "all", "city2"):
                Tc = S.T["BUILD_City"]
                if obs["type_mask"][Tc] and not any(t == Tc for t, _, _ in out):
                    sl = [int(x) for x in np.flatnonzero(obs["ptr_mask"][Tc])]; ptr = self.rng.choice(sl); prot = {S.T["ATTACK_NEUTRAL"], S.T["ATTACK_PLAYER"], S.T["BOAT"]}
                    if len(out) < S.M_SUB: out.append((Tc, ptr, 0)); cnt("city_ajoute")
                    else:
                        j = max((i for i, (t, _, _) in enumerate(out) if t not in prot and not S.TYPES[t].startswith("BUILD_")), default=None)
                        if j is not None: out[j] = (Tc, ptr, 0); cnt("city_remplace")
                        else: cnt("city_impossible_decision_pleine")
                    events.append({"n": self.n, "k": "city", "or": round(float(s["gold"]))})
                elif not obs["type_mask"][Tc]:                                         # journalisation seule (aucun effet sur la decision) : pourquoi BUILD_City n'est pas legal
                    cnt("city_non_legal"); cost = costs.get("City")
                    if cost is None or float(s["gold"]) < float(cost): cnt("city_non_legal_or_insuffisant")
                    else: cnt("city_non_legal_sans_tuile")
                    if cost is not None: costs_vus.append(float(cost))
            return out
    ER.SwitchAgent = Component
    agent = f"switch:0:{a.agent}|{('capped:' + a.agent.split(':', 1)[1]) if a.arm == 'capped' else a.agent}"
    t0 = time.time(); r = EB.play((spec, agent, a.horizon)); dt = round(time.time() - t0)
    res = {"protocole": "diag_composantes", "id": a.id, "K1": a.k1, "bras": a.arm, "graine_decodage": a.seed, "horizon": a.horizon, "agent_demande": a.agent, "agent_eval": agent, "rng": "corrige (defaut)", "spec": spec, "secondes": dt,
           "resultat": {k: r.get(k) for k in ("end", "win", "steps", "tick", "spawn", "tuiles_hist", "tuiles_max_observees", "rang", "part_territoire", "ledger", "error")}, "integrite": r.get("integrite"),
           "composante": {"cout_city_vu_min_max": ([min(costs_vus), max(costs_vus)] if costs_vus else None), "compteurs": counts, "evenements": events[:200], "n_evenements": len(events)}, "trajectoire": log}
    p = pathlib.Path(a.out); p.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(res, default=lambda o: float(o) if hasattr(o, "__float__") else str(o)).encode()
    with (gzip.open(p, "wb") if p.suffix == ".gz" else open(p, "wb")) as f: f.write(data)
    print(a.arm, "id", a.id, "K1", a.k1, "seed", a.seed, spec["map"], spec["bots"], "->", r.get("end"), "decisions", r.get("steps"), "tick", r.get("tick"), "compteurs", counts, f"{dt}s", (r.get("error") or "")[:200], flush=True)


if __name__ == "__main__":
    main()
