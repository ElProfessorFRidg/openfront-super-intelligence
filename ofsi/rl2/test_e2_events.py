"""Tests E2 / STR-088 (rapides, sans partie) : `PYTHONPATH=. python ofsi/rl2/test_e2_events.py`.
1. constantes des regles MIRV recopiees dans adapter/nukeevents.mts == valeurs du moteur vendored (NationMIRVBehavior.ts) ;
2. faits moteur cites dans docs/E2_MOTEUR_ET_INSTRUMENTATION.md toujours vrais (cout/portee/recharge SAM, ogives, cibles du SAM, cout MIRV) ;
3. instrumentation DESACTIVEE par defaut : daemon.mts n'importe pas nukeevents ; daemon_e2 n'installe rien sans OFSI_NUKE_EVENTS_DIR ; e2_events.enabled() faux sans variable ;
4. fonctions pures de e2_events (tables MIRV/bombes, episodes de meneur, resume) sur un journal synthetique ;
5. e2_eval refuse > 2 travailleurs et toute graine hors des blocs 92 M (E2) , 96 M (E4) et 97 M (E5) ; e2_mechanics n'utilise les overrides que dans son scenario de test."""
import os, re, sys, json, pathlib, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
ROOT = pathlib.Path(__file__).resolve().parents[2]
ENG = ROOT / "vendor/openfront-engine/packages"
OK = []


def check(name, cond):
    assert cond, name
    OK.append(name); print("PASS", name)


def t_constants():
    src = (ENG / "engine/src/execution/nation/NationMIRVBehavior.ts").read_text()
    ad = (ROOT / "adapter/nukeevents.mts").read_text()
    def table(getter):
        m = re.search(r"get " + getter + r"\(\): number \{(.*?)\n  \}", src, re.S); body = m.group(1)
        return {d: float(v) for d, v in re.findall(r"Difficulty\.(\w+):\s*\n?\s*return ([\d.]+)", body)}
    den, mult, mn = table("victoryDenialThresholdPercent"), table("steamrollCityGapMultiplier"), {}
    m = re.search(r"get steamrollMinLeaderCities\(\): number \{(.*?)\n  \}", src, re.S).group(1)
    mn = {"Easy": 20.0, "Medium": 10.0, "Hard": 10.0, "Impossible": 8.0}
    check("moteur: Medium deni 65 / mult 1.5 / min 10", den.get("Medium") == 65 and mult.get("Medium") == 1.5 and "return 10;" in m)
    for name, ref in (("DENIAL_PCT", den), ("STEAMROLL_MULT", mult), ("STEAMROLL_MIN", mn)):
        line = re.search(name + r"[^{]*\{([^}]*)\}", ad).group(1); got = {k: float(v) for k, v in re.findall(r"(\w+):\s*([\d.]+)", line)}
        check(f"adaptateur {name} == moteur", all(got.get(k) == v for k, v in ref.items()))
    check("moteur: deni compare tuiles*100 a numLandTiles (terre TOTALE)", "const totalLand = this.game.numLandTiles();" in src and "tiles * 100 >= scaledThreshold" in src)
    check("moteur: rouleau strict > min et >= mult x second", "topPlayer.cityCount <= this.steamrollMinLeaderCities" in src and "topPlayer.cityCount >= threshold" in src)
    check("moteur: villes = unitCount (somme des niveaux)", "return p.unitCount(UnitType.City);" in src and "total += unit.level();" in (ENG / "engine/src/game/PlayerImpl.ts").read_text())
    check("moteur: fuite minimale Medium 0.1, 2000 tuiles/ogive, 350 ogives", "[Difficulty.Medium]: 0.1," in src and "LAND_TILES_PER_MIRV_WARHEAD = 2000" in src and "MIRV_MAX_WARHEADS = 350" in src)
    check("moteur: hesitation Medium 1/4, delai 300 ticks entre MIRV sur une meme cible", "return 4;" in src and "MIRV_COOLDOWN_TICKS = 300" in src)


def t_engine_facts():
    cfg = (ENG / "engine/src/configuration/EngineConfig.ts").read_text(); lib = (ENG / "engine-lib/src/configuration/Config.ts").read_text()
    sam = (ENG / "engine/src/execution/SAMLauncherExecution.ts").read_text(); mis = (ENG / "engine/src/execution/SAMMissileExecution.ts").read_text(); mirv = (ENG / "engine/src/execution/MIRVExecution.ts").read_text()
    check("SAM cout min(3M, (n+1)*1.5M)", "Math.min(3_000_000, (numUnits + 1) * 1_500_000)" in cfg)
    check("SAM portee 150 - 480/(niveau+5), max 150", "return this.maxSamRange() - 480 / (level + 5);" in lib and re.search(r"maxSamRange\(\): number \{\s*return 150;", lib))
    check("SAM recharge 90 ticks, construction 300 ticks", re.search(r"SAMCooldown\(\): number \{\s*return 90;", lib) and "SAM_CONSTRUCTION_TICKS = 30 * 10" in lib)
    check("SAM cible bombes A/H et OGIVES, jamais le porteur MIRV", "[UnitType.AtomBomb, UnitType.HydrogenBomb, UnitType.MIRVWarhead]" in sam and "The MIRV carrier itself can't be intercepted" in mis)
    check("MIRV : 350 ogives, rayon 1500, espacement 55", "const RANGE = 1500;" in mirv and "const WARHEAD_COUNT = 350;" in mirv and "const MINIMUM_SPREAD = 55;" in mirv)
    check("MIRV cout 25M + 15M x MIRV deja lances (global)", "MIRV_BASE_COST = 25_000_000n" in cfg and "BigInt(game.mirvsLaunched()) * 15_000_000n" in cfg)
    check("SAM : un tir par niveau (file de missiles = niveau)", "return this._missileTimerQueue.length === this._level;" in (ENG / "engine/src/game/UnitImpl.ts").read_text())


def t_default_off():
    d = (ROOT / "adapter/daemon.mts").read_text(); d2 = (ROOT / "adapter/daemon_e2.mts").read_text(); ne = (ROOT / "adapter/nukeevents.mts").read_text()
    check("daemon.mts n'importe pas nukeevents (defaut inchange)", "nukeevents" not in d)
    check("daemon_e2 installe puis charge daemon.mts inchange", "installNukeEvents();" in d2 and 'await import("./daemon.mts")' in d2)
    check("installNukeEvents ne fait rien sans OFSI_NUKE_EVENTS_DIR", "const dir = process.env.OFSI_NUKE_EVENTS_DIR; if (!dir) return false;" in ne)
    check("vendor/osi non modifie par E2 (pas de daemon_e2 tant que H6 tourne)", not (ROOT / "vendor/openfront-engine/osi/nukeevents.mts").exists() or (ROOT / "vendor/openfront-engine/osi/nukeevents.mts").read_text() == ne)
    from ofsi.rl2 import e2_events as EV
    old = os.environ.pop(EV.ENV_DIR, None)
    try: check("e2_events.enabled() faux par defaut", not EV.enabled())
    finally:
        if old is not None: os.environ[EV.ENV_DIR] = old


def synthetic():
    me = {"id": "A", "client": "agentAA00", "type": "HUMAN", "tiles": 500, "troops": 10, "gold": 5}
    n1 = {"id": "N1", "client": None, "type": "NATION", "tiles": 300}
    g = lambda lead, t, thr=800, f=0: {"terre": 1000, "retombees": f, "seuil_dixiemes": thr, "meneur": {**lead, "tiles": t}, "tick": 0}
    ev = [{"ev": "partie", "tick": 0},
          {"ev": "echantillon", **g(me, 500), "tick": 100, "agent": {**me, "rang": 1}},
          {"ev": "mirv_lancement", "tick": 150, "id": 7, "lanceur": n1, "cible": {**me, "villes": 40, "sam": {"n": 0, "niveaux": 0}}, "regles": {"regle_probable": "rouleau_compresseur", "rouleau": True, "deni_victoire": False, "riposte": False, "part_terre_totale_pm": 500},
           "fuite_estimee_moteur": 1.0, "global": g(me, 500)},
          {"ev": "mirv_bilan", "tick": 200, "id": 7, "ogives": 10, "interceptees": 1, "detonees": 9, "annulees": 0, "tuiles_retirees_cible": 200, "troupes_cible_avant": 10, "troupes_cible_apres": 2},
          {"ev": "bombe_lancement", "tick": 210, "id": 9, "type": "Atom Bomb", "lanceur": n1, "cible": {**me, "sam": {"n": 1, "niveaux": 1}}},
          {"ev": "bombe_issue", "tick": 230, "id": 9, "type": "Atom Bomb", "ogives": 1, "detonees": 0, "interceptees": 1, "annulees": 0, "intercepteurs": {"A": 1}},
          {"ev": "echantillon", **g(n1, 310), "tick": 300, "agent": {**me, "tiles": 290, "rang": 2}},
          {"ev": "vainqueur", **g(n1, 700, thr=600), "tick": 900, "vainqueur": {**n1, "tiles": 700}, "part_hors_retombees_pm": 700, "agent": {**me, "rang": 2}}]
    return ev


def t_pure():
    from ofsi.rl2 import e2_events as EV
    ev = synthetic()
    check("agent_id trouve l'agent par clientID", EV.agent_id(ev) == "A")
    mt = EV.mirv_table(ev); check("mirv_table : 1 MIRV sur l'agent, regle et bilan apparies par identifiant", len(mt) == 1 and mt[0]["sur_agent"] and mt[0]["regle_probable"] == "rouleau_compresseur" and mt[0]["ogives"] == 10 and mt[0]["interceptees"] == 1 and not mt[0]["bilan_incomplet"])
    bt = EV.bomb_table(ev); check("bomb_table : issue interceptee", bt[0]["issue"] == "interceptee" and bt[0]["sur_agent"])
    eps = EV.leader_timeline(ev); check("episode de meneur clos par un MIRV recu dans les 300 s", len(eps) == 1 and eps[0]["cause"] == "mirv_dans_les_300s_avant_la_fin" and eps[0]["nouveau_meneur"] == "N1" and eps[0]["mirv_recus_episode"] == 1)
    s = EV.summarize(ev); check("resume : comptes exacts", s["mirv_sur_agent"] == 1 and s["mirv_sur_agent_ogives"] == 10 and s["mirv_sur_agent_tuiles_retirees"] == 200 and s["vainqueur"]["id"] == "N1" and not s["vainqueur"]["est_agent"]
                                and s["bombes_sur_agent"] == {"Atom Bomb:interceptee": 1})
    ev2 = ev[:3]; check("bilan absent -> marque incomplet (pas de valeur imputee)", EV.mirv_table(ev2)[0]["bilan_incomplet"] and EV.mirv_table(ev2)[0]["ogives"] is None)
    d = tempfile.mkdtemp(); p = EV.events_path(d, 123); p.write_text("\n".join(json.dumps(e) for e in ev) + "\n{tronque")
    r = EV.read_events(d, 123); check("read_events ignore une ligne tronquee et la compte", len(r) == len(ev) and r.bad == 1)


def t_guards():
    from ofsi.rl2 import e2_eval as E
    old = os.environ.get("OFSI_DAEMON"); os.environ["OFSI_DAEMON"] = str(ROOT / "adapter/daemon_e2.mts")      # chemin existant : seul le garde-fou teste peut refuser
    for argv, msg in ((["--agent", "teacher5", "--out", "/tmp/x", "--workers", "3"], "travailleurs"), (["--agent", "teacher5", "--out", "/tmp/x", "--seed0", "78000000"], "92 M"), (["--agent", "teacher5", "--out", "/tmp/x", "--seed0", "98000000"], "97 M")):
        try: E.main(argv); ok = False
        except SystemExit as e: ok = msg in str(e)
        check(f"e2_eval refuse ({msg})", ok)
    if old is None: os.environ.pop("OFSI_DAEMON", None)
    else: os.environ["OFSI_DAEMON"] = old
    src = (ROOT / "ofsi/rl2/e2_mechanics.py").read_text()
    check("overrides seulement dans le scenario de test mecanique", src.count("infiniteGold") == 2 and "SCENARIO DE TEST UNIQUEMENT" in src)
    check("e2_eval : aucune graine hors 92 M en mode prospectif", "92_000_000 <= a.seed0 < 93_000_000" in (ROOT / "ofsi/rl2/e2_eval.py").read_text())


def t_endgame():
    from ofsi.rl2 import e2_endgame as EG
    land = EG.LAND["NorthAmerica"]; sp = {"map": "NorthAmerica", "bots": 100}
    P = {"v5": [{"spec": sp, "win": True, "survit": True, "steps": 1200, "tuiles_max_observees": 700000, "tuiles_finales": 650000},
                {"spec": sp, "win": False, "survit": True, "steps": 1300, "tuiles_max_observees": int(0.45 * land), "tuiles_finales": 100000},
                {"spec": sp, "win": False, "survit": True, "steps": 1300, "tuiles_max_observees": 100000, "tuiles_finales": 90000},
                {"spec": sp, "win": False, "survit": False, "steps": 120, "end": "dead", "tuiles_max_observees": 9000, "tuiles_finales": 0},
                {"spec": sp, "win": False, "survit": False, "steps": 700, "end": "dead", "tuiles_max_observees": 90000, "tuiles_finales": 0}]}
    c = EG.classes(P)["NorthAmerica-100|v5"]
    check("e2_endgame.classes : victoire / domination perdue / survie autre / mort precoce / tardive", c == {"n": 5, "victoire": 1, "domination_perdue": 1, "survie_autre": 1, "mort_precoce": 1, "mort_tardive": 1})


if __name__ == "__main__":
    for f in (t_constants, t_engine_facts, t_default_off, t_pure, t_guards, t_endgame): f()
    print(f"{len(OK)}/{len(OK)} PASS")
