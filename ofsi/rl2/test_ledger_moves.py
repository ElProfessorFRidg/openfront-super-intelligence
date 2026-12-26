"""Surestimation du ledger (JOURNAL 2026-12-03 : 46/46 deplacements « acceptes » contre 17 reels ; STR-035/036/074 : `efficaces` sans acceptation).
(1) synthetique : deux ordres de deplacement sur les MEMES navires dans une decision -> seul le dernier peut etre credite ; navires immobiles -> non credite ;
    `efficaces_acceptees` <= min(efficaces, acceptees) et absent quand l'attaque n'est pas acceptee ;
(2) moteur (FourIslands compacte, overrides de TEST infiniteGold/instantBuild comme test_escort.py) : ordres MOVE_WARSHIPS (parfois DEUX dans la meme decision, cibles differentes) ;
    oracle = cible de patrouille des navires relue dans le moteur (warships_info) juste apres l'ordre ; on compare les acceptations du ledger CORRIGE et de l'ANCIEN critere (position changee)
    a l'oracle : aucun ordre ecrase ne doit etre credite par le ledger corrige ; on rapporte les faux positifs/negatifs des deux criteres (chiffres MESURES sur cette partie, pas une generalisation).
Usage : OFSI_OBS=v3 OFSI_FRACS=fine PYTHONPATH=. nice -n 19 python ofsi/rl2/test_ledger_moves.py [--no-engine] [--n 160]"""
import sys, copy, random, pathlib, argparse, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2 import space as S
from ofsi.rl2.action_ledger import Ledger

W = 100
def st_of(units, tiles=100, atts=0):
    return {"map": {"w": W, "h": W}, "self": {"gold": 0, "troops": 1000, "tiles": tiles, "units": {"Warship": len(units)}}, "units": units, "outgoingAttacks": [{"id": f"a{i}", "retreating": False} for i in range(atts)], "players": []}

def synth():
    M = S.T["MOVE_WARSHIPS"]; ws = [{"id": 1, "type": "Warship", "x": 50, "y": 50}, {"id": 2, "type": "Warship", "x": 52, "y": 50}]
    cands = {"warship": [{"tile": 10 * W + 10}, {"tile": 90 * W + 90}]}; b = st_of(ws)
    a1 = copy.deepcopy(ws); a1[0].update(x=60, y=60); a1[1].update(x=61, y=60)       # vers (90,90) : le 2e ordre (dernier) est execute
    L = Ledger(); L.step(b, {}, cands, [(M, S.OFF["warship"][0] + 0, None), (M, S.OFF["warship"][0] + 1, None)], st_of(a1))
    for _ in range(4): L.step(st_of(a1), {}, {}, [], st_of(a1))
    s = L.summary()["MOVE_WARSHIPS"]; assert s["executees"] == 2 and s.get("acceptees") == 1, s        # ancien critere : 2 acceptees
    L2 = Ledger()                                                                                       # navires immobiles pendant toute la fenetre : non credite
    L2.step(b, {}, cands, [(M, S.OFF["warship"][0] + 0, None)], st_of(ws))
    for _ in range(4): L2.step(st_of(ws), {}, {}, [], st_of(ws))
    assert L2.summary()["MOVE_WARSHIPS"].get("acceptees", 0) == 0, L2.summary()
    A = S.T["ATTACK_PLAYER"]; pl = [{"id": "p1"}]
    def att(accepted):
        L3 = Ledger(); b0 = st_of([], 100, 0); b0["players"] = pl; a0 = st_of([], 150, 1 if accepted else 0); a0["players"] = pl
        L3.step(b0, {}, {}, [(A, S.OFF["players"][0], 3)], a0)
        for _ in range(13): L3.step(a0, {}, {}, [], a0)
        return L3.summary()["ATTACK_PLAYER"]
    acc, rej = att(True), att(False)
    assert acc.get("efficaces") == 1 and acc.get("efficaces_acceptees") == 1, acc
    assert rej.get("efficaces") == 1 and rej.get("efficaces_acceptees", 0) == 0, rej          # gain de tuiles sans acceptation : « efficace » historique, pas « efficace acceptee »
    print("PASS ledger synthetique : ordre ecrase non credite, navires immobiles non credites, efficaces_acceptees exige l'acceptation", flush=True)


def old_move_ok(b, after, ids):
    mv = lambda st: {u["id"]: (u["x"], u["y"]) for u in st["units"] if u["id"] in ids}; return mv(b) != mv(after)


def engine(n, seed):
    from ofsi.rl2.env2 import Session
    class TL(Ledger):                                     # journalise QUELS ordres le ledger credite (decision, tuile) pour les confronter un a un a l'oracle
        acc = set()
        def _accepted(self, p, after):
            ok = super()._accepted(p, after)
            if ok and p["name"] == "MOVE_WARSHIPS": self.acc.add((p["i"] - 1, p["it"]["tile"]))
            return ok
    rng = random.Random(5); sess = Session(20, n + 50); L = TL(); orders = []
    CFG = {"map": "FourIslands", "compact": True, "bots": 10, "difficulty": "Medium", "overtime": True, "overrides": {"infiniteGold": True, "instantBuild": True}}
    try:
        obs = sess.start(CFG, seed); pl = np.flatnonzero(obs["ptr_mask"][S.T["SPAWN"]]); sess.apply([(S.T["SPAWN"], int(pl[0]), 0)]); sess.spawn_wait(); obs = sess.observe()
        for d in range(n):
            st, costs, cands = sess.cur; tm = obs["type_mask"]; acts = []
            M = S.T["MOVE_WARSHIPS"]; new = []
            if tm[M] and len(cands.get("warship", [])) >= 2:                                    # ordres de deplacement EN PREMIER (Session.apply n'envoie que M_SUB ordres)
                p = list(np.flatnonzero(obs["ptr_mask"][M])); k2 = 2 if rng.random() < 0.5 else 1; pick = rng.sample(p, k2) if len(p) >= k2 else p[:1]
                for q in pick: acts.append((M, int(q), None)); new.append(S.decode(M, int(q), None, st, cands, st["units"]))
            if tm[S.T["ATTACK_NEUTRAL"]]: acts.append((S.T["ATTACK_NEUTRAL"], 0, 12))          # expansion vers la cote (sinon aucun port constructible)
            for k in ("BUILD_Port", "BUILD_Warship"):
                if tm[S.T[k]] and rng.random() < 0.8: p = np.flatnonzero(obs["ptr_mask"][S.T[k]]); acts.append((S.T[k], int(rng.choice(list(p))), 0))
            acts = acts[:S.M_SUB]
            r = sess.apply(acts)
            if "self" not in r["state"] or r.get("winner") is not None: break
            if new:
                pat = {w["id"]: w["patrol"] for w in sess.e.warships_info()}
                for j, it in enumerate(new):
                    ids = set(it["unitIds"]); later = set().union(*[set(x["unitIds"]) for x in new[j + 1:]]) if j + 1 < len(new) else set()
                    oracle = any(pat.get(u) == it["tile"] for u in ids - later)
                    orders.append({"d": d, "j": j, "n": len(new), "oracle": oracle, "old": old_move_ok(st, r["state"], ids), "tile": it["tile"]})
            L.step(st, costs, cands, acts, r["state"]); obs = sess.observe()
    finally: sess.close()
    led = L.summary().get("MOVE_WARSHIPS", {})
    for o in orders: o["new"] = (o["d"], o["tile"]) in L.acc
    return orders, led


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--no-engine", action="store_true"); ap.add_argument("--n", type=int, default=160); ap.add_argument("--seed", default="ledgermv-1"); a = ap.parse_args()
    synth()
    if a.no_engine: sys.exit(0)
    orders, led = engine(a.n, a.seed)
    real = sum(o["oracle"] for o in orders); old = sum(o["old"] for o in orders); overw = [o for o in orders if o["n"] == 2 and o["j"] == 0]
    br = collections.Counter((o["n"], o["j"], o["oracle"], o["old"], o["new"]) for o in orders); print("   (n ordres, rang, oracle, ancien critere, ledger corrige) :", dict(br), flush=True)
    fp_old = sum(o["old"] and not o["oracle"] for o in orders); fp_new = sum(o["new"] and not o["oracle"] for o in orders); fn_new = sum(o["oracle"] and not o["new"] for o in orders)
    print(f"   ordres MOVE_WARSHIPS envoyes : {len(orders)} (dont {len(overw)} ecrases par un 2e ordre) ; acceptes selon l'oracle moteur {real} ; ancien critere {old} (faux positifs {fp_old}) ; "
          f"ledger corrige {led.get('acceptees', 0)} (faux positifs {fp_new}, faux negatifs {fn_new}) / executees {led.get('executees', 0)}", flush=True)
    assert orders and overw, "la partie doit produire des ordres, dont des ordres ecrases"
    assert not any(o["oracle"] for o in overw), "oracle : un ordre ecrase par un ordre posterieur sur les memes navires n'est jamais applique"
    assert not any(o["new"] for o in overw), "ledger corrige : aucun ordre ecrase credite"
    assert sum(o["new"] for o in orders) == led.get("acceptees", 0), "journalisation du test coherente avec le ledger"
    assert fp_new < fp_old and fp_new <= len(orders) - len(overw) - sum(o["oracle"] for o in orders if o not in overw), (fp_new, fp_old)
    print(f"PASS ledger moteur : ordres ecrases credites 0/{len(overw)} (ancien critere {sum(o['old'] for o in overw)}/{len(overw)}) ; faux positifs {fp_old} -> {fp_new} sur cette partie", flush=True)
