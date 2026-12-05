"""E2 / STR-088 — TEST MECANIQUE DETERMINISTE (etape 1 du pre-enregistrement docs/PREREGISTRATION_E2.md) : efficacite REELLE des SAM du moteur contre chaque projectile.

SCENARIO DE TEST UNIQUEMENT (overrides infiniteGold / infiniteTroops / instantBuild : interdits en evaluation, autorises ici par ResetOptions.overrides) :
deux agents pilotes directement (aucune politique), carte Iceland (cartes finales et carte d'evaluation exclues), 0 bot, 0 nation. Apres expansion, l'etat S0 est sauvegarde (snapshot moteur),
puis chaque CONDITION repart EXACTEMENT de S0 (restore) : agent 0 = cible (SAM a k emplacements x niveau L, ou aucun), agent 1 = tireur (silo, puis MIRV / bombe H / bombe A).
Mesure par EVENEMENT (adapter/nukeevents.mts) : ogives lancees, interceptees, detonees, tuiles retirees a la cible. Determinisme : la condition de reference est jouee deux fois et doit etre identique.

Usage (basse priorite) : perf/e2_overlay.sh <dir>  puis
  OFSI_DAEMON=<dir>/osi/daemon_e2.mts nice -n 15 env PYTHONPATH=. python ofsi/rl2/e2_mechanics.py --out reports/e2/mecanique.json"""
import os, sys, json, time, pathlib, argparse, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
ROOT = pathlib.Path(__file__).resolve().parents[2]

A0, A1 = "agentAA00", "agentAA01"


def run(map_name="Iceland", expand_steps=90, seed="e2mech01", out=None):
    from ofsi.client import OFEnvProc
    from ofsi.rl2 import e2_events as EV
    assert "daemon_e2" in os.environ.get("OFSI_DAEMON", ""), "OFSI_DAEMON doit pointer vers daemon_e2.mts (perf/e2_overlay.sh)"
    evdir = os.path.abspath(os.environ.setdefault(EV.ENV_DIR, tempfile.mkdtemp(prefix="e2mech_"))); os.environ[EV.ENV_DIR] = evdir      # ABSOLU (le demon tourne dans vendor/)
    e = OFEnvProc(); pid = e.p.pid; t0 = time.time()
    try:
        r = e.reset(map=map_name, seed=seed, agents=2, bots=0, nations="disabled", difficulty="Medium", overtime=False,
                    overrides={"infiniteGold": True, "infiniteTroops": True, "instantBuild": True})
        W = r["mapW"]
        c = e.spawn_candidates(stride=10, min_tiles=40); sizes, of = e.landmasses(c)
        big = max(set(of), key=lambda k: sizes[k]); cc = [t for t, k in zip(c, of) if k == big]
        xy = lambda t: (t % W, t // W); d2 = lambda a, b: (xy(a)[0] - xy(b)[0]) ** 2 + (xy(a)[1] - xy(b)[1]) ** 2
        s0 = cc[0]; s1 = max(cc, key=lambda t: d2(t, s0))                    # deux apparitions les plus eloignees sur la plus grande masse
        e.step(1, [{"type": "spawn", "tile": s0, "clientID": A0}, {"type": "spawn", "tile": s1, "clientID": A1}])
        k = 0
        while e.step(1)["spawnPhase"] and k < 2000: k += 1
        for i in range(expand_steps):                                          # expansion (troupes infinies) : 50 % des troupes en territoire neutre toutes les 20 ticks
            st0 = e.state2(agent=0)["state"]; st1 = e.state2(agent=1)["state"]
            its = [{"type": "attack", "targetID": None, "troops": int(st0["self"]["troops"] * 0.5), "clientID": A0}, {"type": "attack", "targetID": None, "troops": int(st1["self"]["troops"] * 0.5), "clientID": A1}]
            e.step(20, its)
        snap = e.snapshot(); base_tiles = e.state2(agent=0)["state"]["self"]["tiles"]
        res = {"carte": map_name, "graine": seed, "apparitions": [xy(s0), xy(s1)], "tuiles_cible_S0": base_tiles, "tuiles_tireur_S0": e.state2(agent=1)["state"]["self"]["tiles"], "conditions": []}

        # emplacements LEGAUX de SAM proposes par le moteur : proches de l'apparition (sondage dense) + repartis sur tout le territoire (sondage clairseme)
        near_c = e.cands("build", agent=0, unit="SAM Launcher", max=64, probe=4000); spread_c = e.cands("build", agent=0, unit="SAM Launcher", max=64, probe=48)
        allc = {c_["tile"]: c_ for c_ in near_c + spread_c}
        far_aim = max(allc, key=lambda t: d2(t, s0))                           # tuile de la cible la plus eloignee de l'apparition (controle hors portee : SAM pres de s0, tir sur far_aim)
        res["controle_hors_portee"] = {"tuile_visee": xy(far_aim), "distance_a_l_apparition": d2(far_aim, s0) ** 0.5}

        def condition(name, n_sam, level, weapon, sam_near=True, aim=None, spread=False):
            e.restore(snap); p = EV.events_path(evdir, pid); off = p.stat().st_size if p.exists() else 0
            target = aim if aim is not None else s0
            # (1) SAM de la cible : k emplacements legaux les plus proches de l'apparition s0 (ou repartis sur le territoire si spread=True)
            placed = []
            if n_sam:
                pool = sorted(allc, key=lambda t: d2(t, s0))
                if spread: pool = [c_["tile"] for c_ in spread_c]
                for t_ in pool:
                    if len(placed) >= n_sam: break
                    if all(d2(t_, q) >= 15 * 15 for q in placed): placed.append(t_)
                e.step(1, [{"type": "build_unit", "unit": "SAM Launcher", "tile": t, "clientID": A0} for t in placed]); e.step(2)
                if level > 1:
                    ids = [u["id"] for u in e.state2(agent=0)["state"]["units"] if u["type"] == "SAM Launcher"]
                    e.step(1, [{"type": "upgrade_structure", "unit": "SAM Launcher", "unitId": u, "amount": level - 1, "clientID": A0} for u in ids])
                e.step(120)                                                    # recharge (90 ticks) et fin d'amelioration (45 ticks) avant le tir
            sam_before = [u for u in e.state2(agent=0)["state"]["units"] if u["type"] == "SAM Launcher"]
            # (2) silo du tireur (emplacement legal le plus proche de son apparition), puis tir sur la tuile visee
            sc = e.cands("build", agent=1, unit="Missile Silo", max=16, probe=400); sc.sort(key=lambda c: d2(c["tile"], s1))
            e.step(1, [{"type": "build_unit", "unit": "Missile Silo", "tile": sc[0]["tile"], "clientID": A1}]); e.step(3)
            e.step(1, [{"type": "build_unit", "unit": weapon, "tile": target, "clientID": A1}])
            for _ in range(60):                                               # au plus 1 200 ticks : vol + separation + ogives
                e.step(20)
                ev = _read_from(p, off)
                if any(x.get("ev") in ("mirv_bilan", "bombe_issue") and not x.get("incomplet") for x in ev): break
            ev = _read_from(p, off); sams = [u for u in e.state2(agent=0)["state"]["units"] if u["type"] == "SAM Launcher"]
            if not n_sam: sam_before = []
            row = {"condition": name, "arme": weapon, "sam_n": len(placed), "sam_niveau": level, "sam_repartis": spread, "point_vise": xy(target),
                   "sam_dist_min_au_point_vise": (min(d2(t, target) for t in placed) ** 0.5) if placed else None,
                   "sam_niveaux_avant_tir": sum(u["level"] for u in sam_before), "sam_niveaux_apres": sum(u["level"] for u in sams), "mirv": EV.mirv_table(ev), "bombes": EV.bomb_table(ev),
                   "tuiles_cible_apres": e.state2(agent=0)["state"]["self"]["tiles"], "evenements": len(ev)}
            res["conditions"].append(row); print(json.dumps({k: row[k] for k in ("condition", "sam_n", "sam_niveau", "tuiles_cible_apres")}),
                                                 [(m.get("ogives"), m.get("interceptees"), m.get("tuiles_retirees_cible")) for m in row["mirv"]], [(b.get("type"), b.get("issue")) for b in row["bombes"]], flush=True)
            return row

        a = condition("MIRV_sans_SAM", 0, 1, "MIRV"); a2 = condition("MIRV_sans_SAM_repetition", 0, 1, "MIRV")
        res["determinisme_reference_identique"] = (a["mirv"] == a2["mirv"] and a["tuiles_cible_apres"] == a2["tuiles_cible_apres"])
        condition("MIRV_1SAM_n1", 1, 1, "MIRV"); condition("MIRV_5SAM_n1", 5, 1, "MIRV"); condition("MIRV_5SAM_n5", 5, 5, "MIRV")
        condition("MIRV_10SAM_n5", 10, 5, "MIRV"); condition("MIRV_10SAM_n5_repartis", 10, 5, "MIRV", spread=True)
        condition("ATOM_sans_SAM", 0, 1, "Atom Bomb"); condition("ATOM_1SAM_n1_en_portee", 1, 1, "Atom Bomb")
        condition("ATOM_sans_SAM_loin", 0, 1, "Atom Bomb", aim=far_aim); condition("ATOM_1SAM_n1_hors_portee", 1, 1, "Atom Bomb", aim=far_aim)
        condition("HBOMB_sans_SAM", 0, 1, "Hydrogen Bomb"); condition("HBOMB_1SAM_n1_en_portee", 1, 1, "Hydrogen Bomb")
        condition("HBOMB_sans_SAM_loin", 0, 1, "Hydrogen Bomb", aim=far_aim); condition("HBOMB_1SAM_n1_hors_portee", 1, 1, "Hydrogen Bomb", aim=far_aim)
        res["secondes"] = round(time.time() - t0, 1)
        if out: pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True); pathlib.Path(out).write_text(json.dumps(res, indent=1))
        return res
    finally:
        e.close()


def _read_from(p, off):
    if not p.exists(): return []
    with p.open("rb") as f:
        f.seek(off); data = f.read().decode("utf-8")
    out = []
    for l in data.splitlines():
        try: out.append(json.loads(l))
        except json.JSONDecodeError: pass
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--map", default="Iceland"); ap.add_argument("--expand", type=int, default=90); ap.add_argument("--out", default="reports/e2/mecanique.json"); a = ap.parse_args()
    r = run(a.map, a.expand, out=ROOT / a.out)
    print("determinisme_reference_identique", r["determinisme_reference_identique"], "secondes", r["secondes"])
