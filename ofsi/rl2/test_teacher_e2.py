"""Tests du professeur E2 (STR-088) sur des etats SYNTHETIQUES (aucune partie) : `PYTHONPATH=. python ofsi/rl2/test_teacher_e2.py`.
1. e2_mode="none" : actions STRICTEMENT identiques a TeacherV5 (meme graine) sur 400 etats aleatoires enchaines, y compris quand le declencheur est vrai ;
2. hors declenchement (pas meneur, ou part < seuil), TOUS les modes == v5 ;
3. hold : retire BUILD_City et UPGRADE d'une ville, rien d'autre ; cap : retire l'expansion seulement au-dela de cap_pct % de la terre TOTALE et sous le seuil de victoire ;
   sam : n'ajoute un SAM que sous declenchement, jamais au-dela de sam_max_levels, et jamais en mode none (aucun SAM force) ;
4. la terre totale est la terre hors retombees maximale OBSERVEE (pas d'information omnisciente)."""
import sys, random, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2 import space as S
from ofsi.rl2.teacher_v5 import TeacherV5
from ofsi.rl2.teacher_e2 import TeacherV5E2
OK = []


def check(name, cond):
    assert cond, name
    OK.append(name); print("PASS", name)


def synth(rng, lead=True, share=0.5, land=1_000_000, thr=800, fallout=0, n_city=40, gold=3_000_000, sams=0):
    W, H = 2000, 1000; mine = int(share * (land - fallout)); troops = rng.randint(50_000, 2_000_000); mx = troops * 2
    pl = []
    for i in range(rng.randint(3, 20)):
        t = rng.randint(1000, max(1001, mine - 1 if lead else mine * 2))
        pl.append({"id": f"p{i}", "type": rng.choice(["NATION", "BOT", "HUMAN"]), "tiles": t, "troops": rng.randint(1000, 3_000_000), "relation": rng.randint(0, 3), "allied": rng.random() < 0.2,
                   "traitor": False, "immune": False, "theirRelation": 2, "border": rng.random() < 0.6, "canAttack": True, "canTrade": True, "embargoedByMe": False, "embargoesMe": False,
                   "incomingRequest": rng.random() < 0.1, "canAlly": rng.random() < 0.5, "canEmoji": True, "canDonateGold": True, "canDonateTroops": True, "canTarget": True, "canBreak": False, "canEmbargo": True, "allianceInfo": None})
    if not lead: pl[0]["tiles"] = mine + 10
    units = [{"id": 100 + k, "type": "City", "x": rng.randint(0, W - 1), "y": rng.randint(0, H - 1), "level": rng.randint(1, 3), "upgradable": True} for k in range(n_city)]
    units += [{"id": 900 + k, "type": "SAM Launcher", "x": rng.randint(0, W - 1), "y": rng.randint(0, H - 1), "level": 1, "upgradable": True} for k in range(sams)]
    units += [{"id": 500, "type": "Port", "x": 10, "y": 10, "level": 1, "upgradable": True}]
    ucount = {}
    for u in units: ucount[u["type"]] = ucount.get(u["type"], 0) + 1
    self_ = {"id": "me", "alive": True, "spawned": True, "immune": False, "traitor": False, "decaying": False, "gold": gold, "troops": troops, "maxTroops": mx, "tiles": mine, "borderTiles": 500,
             "tradeGold": 0, "trainGold": 0, "piracyGold": 0, "goldEarned": 0, "allies": [], "targets": [], "tradingPartners": 0, "canEmbargoAll": True, "boatsMax": 3, "boats": 0, "units": ucount, "incomingAllianceRequests": []}
    st = {"tick": rng.randint(5000, 30000), "spawnPhase": False, "map": {"w": W, "h": H}, "win": {"landTiles": land - fallout, "thresholdTenths": thr, "canDeleteUnit": True}, "self": self_, "units": units,
          "outgoingAttacks": [], "incomingAttacks": [{"from": "p0", "troops": rng.randint(0, 500_000), "retreating": False}] if rng.random() < 0.5 else [], "players": pl, "nOthersAlive": len(pl),
          "othersSummary": {"count": 0, "tiles": 0, "troops": 0, "maxTroops": 0, "maxTiles": 0, "nations": 0}}
    costs = {"City": 1_000_000, "Port": 1_000_000, "Defense Post": 250_000, "Factory": 1_000_000, "SAM Launcher": 1_500_000 if not sams else 3_000_000, "Missile Silo": 1_000_000, "Warship": 500_000,
             "Atom Bomb": 750_000, "Hydrogen Bomb": 5_000_000, "MIRV": 25_000_000}
    tiles = lambda: [{"tile": rng.randint(0, W * H - 1), "x": rng.random(), "y": rng.random(), "shore": rng.random() < 0.3, "mag": rng.random(), "border": rng.random() < 0.3, "railOverlap": False, "cost": 1_000_000} for _ in range(8)]
    cands = {"tiles_" + k: tiles() for k in S.BUILD_KINDS}
    cands["upgrade"] = [{"id": u["id"], "type": u["type"], "level": u["level"], "x": u["x"], "y": u["y"], "cost": [rng.choice([125_000, 1_000_000, 3_000_000])]} for u in units[:16]]
    cands["boat"] = [{"tile": 5, "x": 1, "y": 1, "landmassSize": 1000, "owner": None, "ownerType": None, "ownerTiles": 0, "ownerTroops": 0}]
    ctx = {"land_total": land, "n_start": 100, "grid": np.zeros((4, S.G, S.G), np.float32)}
    return S.build_obs(st, costs, cands, ctx), st, costs, cands


def first_state(t, land=1_000_000):
    """Premiere observation (sans retombees) : memorise la terre totale comme le ferait une partie reelle."""
    rng = random.Random(0); o, st, c, ca = synth(rng, lead=False, share=0.01, land=land); t.act(o, st, c, ca)


def t_none_identical():
    a, b = TeacherV5(seed=7), TeacherV5E2(seed=7); rng_a, rng_b = random.Random(3), random.Random(3); same = True; trig = 0
    for i in range(400):
        lead = rng_a.random() < 0.6; share = rng_a.random(); rng_b.random(); rng_b.random()
        oa = synth(rng_a, lead=lead, share=share); ob = synth(rng_b, lead=lead, share=share)
        xa, xb = a.act(*oa), b.act(*ob); same &= (xa == xb); trig += b.trigger(ob[1])[0]
    check(f"mode none == v5 sur 400 etats (dont {trig} declenches)", same and trig > 50)
    check("mode none : rien retire/ajoute", not b.e2["retirees"] and not b.e2["ajoutees"])
    check("mode none : declenchements « fantomes » COMPTES (selection des graines des bras)", b.e2["decisions_declenchees"] == trig and b.e2["premiere_decision_declenchee"] is not None)


def t_off_trigger_identical():
    for mode in ("hold", "cap", "hold_cap", "sam", "pression", "sam_pression"):
        a, b = TeacherV5(seed=11), TeacherV5E2(seed=11, e2_mode=mode); first_state(a); first_state(b); same = True
        for i in range(150):
            rng1, rng2 = random.Random(100 + i), random.Random(100 + i); lead = i % 2 == 0; share = 0.1 + 0.25 * random.Random(i).random()      # meneur mais part < 0,40, ou pas meneur
            o1 = synth(rng1, lead=lead, share=share if lead else 0.6); o2 = synth(rng2, lead=lead, share=share if lead else 0.6)
            same &= (a.act(*o1) == b.act(*o2))
        check(f"{mode} : hors declenchement == v5", same and b.e2["decisions_declenchees"] == 0)


def names(acts): return [S.TYPES[a[0]] for a in acts]


def t_modes():
    v5, h = TeacherV5(seed=5), TeacherV5E2(seed=5, e2_mode="hold"); first_state(v5); first_state(h); removed_ok = True; any_removed = False
    for i in range(200):
        o1 = synth(random.Random(i), share=0.55); o2 = synth(random.Random(i), share=0.55); x1, x2 = v5.act(*o1), h.act(*o2)
        ca = o1[3]; uo = S.OFF["upgrade"][0]
        drop = [a for a in x1 if S.TYPES[a[0]] == "BUILD_City" or (S.TYPES[a[0]] == "UPGRADE" and ca["upgrade"][a[1] - uo]["type"] == "City")]
        removed_ok &= (x2 == [a for a in x1 if a not in drop]); any_removed |= bool(drop)
    check("hold : retire exactement BUILD_City et UPGRADE(City) sous declenchement", removed_ok and any_removed)
    v5, c = TeacherV5(seed=9), TeacherV5E2(seed=9, e2_mode="cap", cap_pct=63); first_state(v5); first_state(c); ok_below = ok_above = ok_win = True
    for i in range(200):
        for share, thr, key in ((0.55, 800, "below"), (0.66, 800, "above"), (0.66, 600, "win")):
            o1 = synth(random.Random(i), share=share, thr=thr); o2 = synth(random.Random(i), share=share, thr=thr); x1, x2 = v5.act(*o1), c.act(*o2)
            if key == "below": ok_below &= (x1 == x2)
            elif key == "above": ok_above &= (x2 == [a for a in x1 if S.TYPES[a[0]] not in ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT")])
            else: ok_win &= (x1 == x2)
    check("cap : inchange sous 63 % de la terre totale", ok_below)
    check("cap : expansion retiree au-dela de 63 % et sous le seuil", ok_above and c.e2["retirees"])
    check("cap : rien retire si deja au-dessus du seuil de victoire", ok_win)
    # terre totale = maximum observe : avec retombees, la part totale est calculee sur la terre initiale
    c2 = TeacherV5E2(seed=1, e2_mode="cap", cap_pct=63); first_state(c2); o = synth(random.Random(1), share=0.66, fallout=200_000)       # 0,66 x 800k = 528k < 63 % de 1M
    x_ref = TeacherV5(seed=1); first_state(x_ref); o_ref = synth(random.Random(1), share=0.66, fallout=200_000)
    check("cap : denominateur = terre TOTALE observee (retombees comprises)", c2.land_all == 1_000_000 and c2.act(*o) == x_ref.act(*o_ref))
    s, n = TeacherV5E2(seed=4, e2_mode="sam", sam_max_levels=3), TeacherV5E2(seed=4); first_state(s); first_state(n); added = 0; capped = True
    for i in range(200):
        o = synth(random.Random(i), share=0.6, sams=i % 5); x = s.act(*o); k = sum(1 for a in x if S.TYPES[a[0]] == "BUILD_SAM Launcher")
        added += k; capped &= not (k and (i % 5) >= 3)
        xn = n.act(*synth(random.Random(i), share=0.6, sams=0)); check_none = not any(S.TYPES[a[0]] == "BUILD_SAM Launcher" for a in xn)
        if not check_none: break
    check("sam : SAM ajoutes sous declenchement, plafond de niveaux respecte", added > 0 and capped)
    check("mode none : jamais de SAM ajoute (aucun SAM force)", check_none)


def t_sam_many_candidates():
    """Amendement A1 (2026-12-09) : plus de 208 candidats d'amelioration faisaient sortir l'index de la ligne de masque (IndexError, bras sam).
    Le masque UPGRADE n'est vrai que dans son bloc de 16 pointeurs : borner la boucle au bloc ne change AUCUN choix quand l'ancien code ne plantait pas."""
    uo, usz = S.OFF["upgrade"]; ok_eq = True; ok_run = True; ok_ptr = True
    for i, n_up in enumerate((20, 60, 150, 208, 209, 300)):
        rng = random.Random(100 + i); o, st, c, ca = synth(rng, share=0.6, sams=4)
        c = dict(c, **{"SAM Launcher": 10 ** 18})  # force la branche UPGRADE (pas de construction de SAM)
        ca["upgrade"] = [{"id": 900 + k, "type": "SAM Launcher", "level": 1, "x": 0.5, "y": 0.5, "cost": [125_000]} for k in range(n_up)]
        row = o["ptr_mask"][S.T["UPGRADE"]]
        ok_ptr &= not row[:uo].any() and not row[uo + usz:].any()
        new = [j for j in range(uo, uo + min(n_up, usz)) if row[j]]
        old = [j for j in range(uo, min(uo + n_up, len(row))) if row[j]]
        ok_eq &= new == old
        t = TeacherV5E2(seed=4, e2_mode="sam", sam_max_levels=50); first_state(t)
        try:
            x = t.act(o, st, c, ca); ok_run &= all(uo <= a[1] < uo + usz for a in x if S.TYPES[a[0]] == "UPGRADE")
        except IndexError: ok_run = False
    check("A1 : masque UPGRADE nul hors de son bloc", ok_ptr)
    check("A1 : choix bornes identiques a l'ancien code sur toute la zone ou il ne plantait pas", ok_eq)
    check("A1 : sam ne plante plus avec > 208 candidats, pointeurs UPGRADE dans le bloc", ok_run)


def t_pression():
    """E5 : pression n'agit que sous declenchement ET troupes/max >= seuil ; au plus une ATTACK_PLAYER, legale, dosee <= 0,95 ; sam_pression = sam + au plus une attaque."""
    po, sz = S.OFF["players"]; ap = S.T["ATTACK_PLAYER"]
    v, h = TeacherV5(seed=21), TeacherV5E2(seed=21, e2_mode="pression", trig_share=0.25, pression_seuil=0.60); first_state(v); first_state(h); same_hi = True
    lo = TeacherV5E2(seed=21, e2_mode="pression", trig_share=0.25, pression_seuil=0.40); first_state(lo); ok = True; added = 0
    sm, sp = TeacherV5E2(seed=21, e2_mode="sam", trig_share=0.25), TeacherV5E2(seed=21, e2_mode="sam_pression", trig_share=0.25, pression_seuil=0.40); first_state(sm); first_state(sp); sup = True
    for i in range(200):
        args = [synth(random.Random(500 + i), lead=True, share=0.3 + 0.3 * random.Random(i).random()) for _ in range(5)]   # troupes/max = 0,5 dans synth
        xv, xh, xl, xs, xp = v.act(*args[0]), h.act(*args[1]), lo.act(*args[2]), sm.act(*args[3]), sp.act(*args[4])
        same_hi &= xv == xh
        extra = [a for a in xl if a not in xv]; added += len(extra)
        ok &= len(extra) <= 1 and len(xl) <= max(S.M_SUB, len(xv)) and (not extra or not any(S.TYPES[a[0]] == "ATTACK_PLAYER" for a in xv))
        for a in extra: ok &= a[0] == ap and po <= a[1] < po + sz and bool(args[2][0]["ptr_mask"][ap][a[1]]) and 0 < a[2] <= 0.95
        sup &= xp[:len(xs)] == xs and len(xp) - len(xs) <= 1
    dl = TeacherV5E2(seed=21, e2_mode="pression", trig_share=0.25, pression_seuil=0.40); first_state(dl)   # instance separee : ses compteurs ne faussent pas ceux de lo
    direct = 0; ok_d = True                                    # en partie reelle v5 n'emet que 0,76 action/decision (E4) ; les etats synthetiques saturent M_SUB : on teste aussi _pression directement
    for i in range(200):
        o, st, c, ca = synth(random.Random(900 + i), lead=True, share=0.5)
        for p in st["players"]: p["troops"] = min(p["troops"], 20_000)
        o = S.build_obs(st, c, ca, {"land_total": 1_000_000, "n_start": 100, "grid": np.zeros((4, S.G, S.G), np.float32)})
        x = dl._pression([], o, st)
        if x:
            direct += 1; a = x[0]; D = st["players"][a[1] - po]["troops"]
            ok_d &= len(x) == 1 and a[0] == ap and bool(o["ptr_mask"][ap][a[1]]) and 0 < a[2] <= 0.95 and D == min(st["players"][j - po]["troops"] for j in range(po, po + min(len(st["players"]), sz)) if o["ptr_mask"][ap][j])
    check(f"_pression direct : cible = voisin attaquable le plus faible, attaque legale ({direct}/200)", ok_d and direct > 50)
    check("_pression : rien si deja une ATTACK_PLAYER", dl._pression([(ap, po, 0.5)], o, st) == [(ap, po, 0.5)])
    check("pression : seuil 0,60 > troupes/max 0,5 => identique a v5 sous declenchement", same_hi and h.e2["decisions_declenchees"] > 100 and not h.e2["ajoutees"])
    check(f"pression : seuil 0,40 => au plus une ATTACK_PLAYER legale, dosee <= 0,95 ({added} ajoutees)", ok and lo.e2["ajoutees"].get("ATTACK_PLAYER_pression", 0) == added)
    check("sam_pression = actions de sam + au plus une attaque", sup)


def t_pression_bateau_rupture():
    """Extensions de la pression (desactivees par defaut) : bateau si aucun joueur frontalier ; rupture si tous les voisins frontaliers sont allies."""
    ctx = lambda: {"land_total": 1_000_000, "n_start": 100, "grid": np.zeros((4, S.G, S.G), np.float32)}
    bo, bsz = S.OFF["boat"]; po, psz = S.OFF["players"]
    on = TeacherV5E2(seed=31, e2_mode="pression", pression_seuil=0.40, pression_bateau=True, pression_rupture=True); off = TeacherV5E2(seed=31, e2_mode="pression", pression_seuil=0.40)
    nb = nr = 0; ok_b = ok_r = ok_off = True
    for i in range(100):
        o, st, c, ca = synth(random.Random(1300 + i), lead=True, share=0.5)
        for p in st["players"]: p["border"] = False; p["troops"] = min(p["troops"], 20_000)
        ca["boat"] = [{"tile": 5 + k, "x": k, "y": k, "landmassSize": 1000, "owner": (None if k == 0 else st["players"][k % len(st["players"])]["id"]), "ownerType": "NATION", "ownerTiles": 1000, "ownerTroops": (0 if k == 0 else 1000 * k)} for k in range(6)]
        o = S.build_obs(st, c, ca, ctx())
        x = on._pression([], o, st, ca); y = off._pression([], o, st, ca); ok_off &= y == []
        if x:
            nb += 1; a = x[0]; tgt = ca["boat"][a[1] - bo]
            ok_b &= len(x) == 1 and a[0] == S.T["BOAT"] and bool(o["ptr_mask"][S.T["BOAT"]][a[1]]) and tgt["owner"] is not None and 0 < a[2] <= 0.95 and tgt["ownerTroops"] == min(b["ownerTroops"] for k, b in enumerate(ca["boat"]) if b["owner"] is not None and o["ptr_mask"][S.T["BOAT"]][bo + k])
        o, st, c, ca = synth(random.Random(1500 + i), lead=True, share=0.5)
        for p in st["players"]: p["border"] = True; p["allied"] = True; p["canBreak"] = True
        o = S.build_obs(st, c, ca, ctx())
        x = on._pression([], o, st, ca); y = off._pression([], o, st, ca); ok_off &= y == []
        if x:
            nr += 1; a = x[0]
            ok_r &= len(x) == 1 and a[0] == S.T["ALLY_BREAK"] and bool(o["ptr_mask"][S.T["ALLY_BREAK"]][a[1]]) and st["players"][a[1] - po]["troops"] == min(p["troops"] for k, p in enumerate(st["players"][:psz]) if o["ptr_mask"][S.T["ALLY_BREAK"]][po + k])
    check(f"pression_bateau : bateau vers le joueur atteignable le plus faible, jamais la terre neutre ({nb}/100)", ok_b and nb > 50)
    check(f"pression_rupture : rompt avec l'allie frontalier le plus faible ({nr}/100)", ok_r and nr > 50)
    check("extensions desactivees par defaut : aucune action", ok_off)


if __name__ == "__main__":
    for f in (t_none_identical, t_off_trigger_identical, t_modes, t_sam_many_candidates, t_pression, t_pression_bateau_rupture): f()
    print(f"{len(OK)}/{len(OK)} PASS")
