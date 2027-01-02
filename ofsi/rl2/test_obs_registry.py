"""Tests du registre versionne des entrees d'observation (ofsi/rl2/obs_registry.py) : C01 (contrat JSON/tenseurs) sur le contrat EXISTANT, sans moteur.
Lancer : PYTHONPATH=. python ofsi/rl2/test_obs_registry.py      (rejoue chaque profil dans un sous-processus : v3, v3+sv5, v4, v4+escorte, v2)
Les observations sont produites par le VRAI space.build_obs (et spawn_view.build pour sv5) a partir d'etats synthetiques au format de adapter/state2.mts."""
import copy, json, os, pathlib, subprocess, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROFILES = {
    "v3": {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"},
    "v3_sv5": {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share", "OFSI_SPAWNVIEW": "v5"},
    "v4": {"OFSI_OBS": "v4", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"},
    "v4_escort": {"OFSI_OBS": "v4", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share", "OFSI_ESCORT": "1"},
    "v2": {"OFSI_OBS": "v2", "OFSI_FRACS": "v1", "OFSI_SPAWNFEAT": "legacy"},
}
IT3_ARCH = {"d": 128, "layers": 4, "heads": 4, "ff": 512, "n_players": 64, "agg": True, "n_fracs": 24, "spawnfeat": "share"}     # champ arch lu dans runs/_snap/spawn_it3_last.pt (c36498f1)


# ------------------------------------------------------------------ etats synthetiques (format adapter/state2.mts) ------------------------------------------------------------------
def _player(i, border=True):
    return {"id": f"p{i}", "type": ["BOT", "NATION", "HUMAN"][i % 3], "tiles": 100 + 10 * i, "troops": 5000 + 100 * i, "relation": 2, "allied": i == 1, "traitor": False, "immune": False,
            "border": border, "canAttack": i != 1, "canTrade": True, "embargoedByMe": False, "embargoesMe": False, "incomingRequest": i == 2, "canAlly": i != 1, "canDonateGold": i == 1,
            "canDonateTroops": i == 1, "canTarget": i != 1, "canBreak": i == 1, "canEmbargo": True, "canEmoji": True}


def post_state():
    me = {"id": "me", "alive": True, "spawned": True, "immune": False, "traitor": False, "decaying": False, "gold": 300000, "troops": 60000, "maxTroops": 100000, "tiles": 900, "borderTiles": 120,
          "tradeGold": 0, "trainGold": 0, "piracyGold": 0, "goldEarned": 0, "allies": ["p1"], "tradingPartners": 1, "canEmbargoAll": True, "boatsMax": 3, "boats": 0,
          "units": {"City": 1, "Port": 1, "Transport": 1}, "incomingAllianceRequests": ["p2"]}
    units = [{"id": 11, "type": "City", "x": 10, "y": 12, "level": 1, "upgradable": True}, {"id": 12, "type": "Port", "x": 30, "y": 5, "level": 1, "upgradable": False},
             {"id": 13, "type": "Transport", "x": 40, "y": 6, "level": 1, "upgradable": False}]
    return {"tick": 400, "spawnPhase": False, "map": {"w": 200, "h": 100}, "win": {"landTiles": 12000, "thresholdTenths": 800, "canDeleteUnit": True}, "self": me, "units": units,
            "outgoingAttacks": [{"id": "a1", "target": "p0", "troops": 3000, "retreating": False}], "incomingAttacks": [{"from": "p3", "troops": 2000, "retreating": False}],
            "players": [_player(i) for i in range(5)], "nOthersAlive": 7, "othersSummary": {"count": 2, "tiles": 50, "troops": 900, "maxTroops": 600, "maxTiles": 30, "nations": 1}}


def post_cands():
    boat = [{"x": 120, "y": 40, "tile": 40 * 200 + 120, "src": 6 * 200 + 40, "landmassSize": 3000, "owner": None, "ownerTiles": 0, "ownerTroops": 0, "ownerType": None}]
    tiles = [{"x": 0.1, "y": 0.2, "tile": 2410, "shore": False, "mag": 0.1, "border": True, "railOverlap": False, "cost": 125000}]
    return {"boat": boat, **{"tiles_" + k: tiles for k in ("City", "Port", "Defense Post", "Factory")}, "upgrade": [{"id": 11, "type": "City", "level": 1, "x": 10, "y": 12, "cost": [125000]}]}


COSTS = {"City": 125000, "Port": 125000, "Defense Post": 50000, "Factory": 125000, "SAM Launcher": 1500000, "Missile Silo": 1000000, "Warship": 250000, "Atom Bomb": 750000, "Hydrogen Bomb": 5000000, "MIRV": 35000000}


def spawn_state():
    z = {"id": "", "alive": True, "spawned": False, "immune": False, "traitor": False, "decaying": False, "gold": 0, "troops": 0, "maxTroops": 1, "tiles": 0, "borderTiles": 0, "tradeGold": 0,
         "trainGold": 0, "piracyGold": 0, "goldEarned": 0, "allies": [], "tradingPartners": 0, "canEmbargoAll": False, "boatsMax": 1, "boats": 0, "units": {}, "incomingAllianceRequests": []}
    return {"tick": 1, "spawnPhase": True, "map": {"w": 200, "h": 100}, "win": {"landTiles": 12000, "thresholdTenths": 800}, "self": z, "units": [], "outgoingAttacks": [], "incomingAttacks": [],
            "players": [], "nOthersAlive": 0}       # = env2.Session._blank_state


def spawn_cands(n=20):
    return {"spawn": [(10 + 7 * i, 5 + 4 * i, 0.3 + 0.01 * i, (5 + 4 * i) * 200 + 10 + 7 * i) for i in range(n)]}


def fake_sv5_view(n):
    from ofsi.rl2 import spawn_view as SV
    row = [1, 0, 1, 0, 3000, 4] + sum(([min(3000, (2 * r + 1) ** 2 // 3), (2 * r + 1) ** 2] for r in SV.R_WIN), []) + [2, 5000, 15000, 1]
    row += [0] * (3 * len(SV.R_WIN)) * 2 + [SV.BIG] * 3 + [0, SV.GEO_MAX + 1] + [min(SV._diamond(g), 700) for g in SV.G_DEPTH] + [min(SV._diamond(g), 600) for g in SV.G_DEPTH] + [100, 90, 80, 70]
    assert len(row) == SV.RAW_LEN
    gw, gh, blk = 29, 15, 7; ras = np.zeros((gh, gw, SV.NCH), np.int64); ras[..., 0] = blk * blk; ras[..., 1] = blk * blk // 2; ras[0, 0, SV.RCH.index("cand")] = n
    return {"version": SV.VERSION, "R_WIN": list(SV.R_WIN), "G_DEPTH": list(SV.G_DEPTH), "rch": list(SV.RCH), "W": 200, "H": 100, "landTotal": 12000, "tick": 1, "spawnPhase": True,
            "visible": [0, 0, 0], "expected": [3, 20, None], "rows": [list(row) for _ in range(n)], "raster": {"gw": gw, "gh": gh, "blk": blk, "data": ras.reshape(-1).tolist()}}


def make_obs(phase):
    from ofsi.rl2 import space as S, spawn_view as SV
    ctx = {"land_total": 12000, "n_start": 8, "grid": np.zeros((4, S.G, S.G), np.float32)}
    if phase == "spawn":
        c = spawn_cands(); o = S.build_obs(spawn_state(), COSTS, c, ctx)
        if SV.ON: o.update(SV.build(fake_sv5_view(len(c["spawn"])), len(c["spawn"])))
        return o
    g = np.zeros((4, S.G, S.G), np.float32); g[0, :16, :] = 0.5; g[1, 2:4, 2:4] = 0.25; g[3, 5:7, 5:7] = 0.25; ctx["grid"] = g
    return S.build_obs(post_state(), COSTS, post_cands(), ctx)


# ------------------------------------------------------------------ tests d'un profil (processus enfant) ------------------------------------------------------------------
def child(name):
    from ofsi.rl2 import obs_registry as R, space as S, spawn_view as SV
    res = []
    def ok(cond, msg): res.append((bool(cond), msg))
    reg = R.registry(); ok(R.registry()["hash"] == reg["hash"] and R.registry_hash(reg) == reg["hash"], "hash du registre deterministe")
    ok(reg["registry_version"] in R.KNOWN_REGISTRY, "version de registre connue")
    gch = next(t for t in reg["tensors"] if t["key"] == "grid")["channels"]
    ok(gch[:4] == list(R.V3_CH) and (gch[4:] == list(S.V4_CH) if S.V4 else len(gch) == 4), f"ordre des canaux de grid ({len(gch)})")
    ok(not R.ts_crosscheck(), "constantes TypeScript == Python (V4_CH, RCH, R_WIN, G_DEPTH, SV5_VERSION, COAST_MAX, GEO_MAX)")
    for phase in ("spawn", "post_spawn"):
        o = make_obs(phase); e = R.validate_obs(o, reg, phase); ok(not e, f"{phase} : observation build_obs valide {e[:3]}")
        ok(set(o) == {t["key"] for t in reg["tensors"] if t["phase"] in ("all", phase)}, f"{phase} : cles produites == registre")
        man, bufs = R.to_manifest(o, reg, match_id="fixture-" + name, tick=1 if phase == "spawn" else 400, phase=phase)
        ok(not R.schema_errors(man, R.load_schema()), f"{phase} : manifeste conforme au JSON Schema")
        ok(not R.validate_manifest(man, bufs, reg), f"{phase} : validation croisee du manifeste")
        back = R.from_manifest(man, bufs, reg)
        ok(set(back) == set(o) and all(np.array_equal(back[k], o[k]) and back[k].dtype == np.asarray(o[k]).dtype for k in o), f"{phase} : aller-retour tenseurs -> buffers -> tenseurs identique au bit")
        with tempfile.TemporaryDirectory() as d:
            R.write_manifest(d, man, bufs); m2, b2 = R.read_manifest(d); back2 = R.from_manifest(m2, b2, reg)
            ok(all(np.array_equal(back2[k], o[k]) for k in o), f"{phase} : aller-retour fichiers (manifest.json + .bin)")
        # ---- refus (C01 : versions inconnues, references, dimensions, ordre des canaux) ----
        def refused(mut, what, use_bufs=None):
            m = copy.deepcopy(man); b = dict(bufs); mut(m, b)
            try: R.from_manifest(m, b if use_bufs is None else use_bufs, reg); ok(False, f"{phase} : refus {what}")
            except ValueError: ok(True, f"{phase} : refus {what}")
        refused(lambda m, b: m.__setitem__("manifest_version", "ofsi.obsmanifest/9.9"), "version de manifeste inconnue")
        refused(lambda m, b: m.__setitem__("registry_version", "ofsi.obsreg/9.9"), "version de registre inconnue")
        refused(lambda m, b: m.__setitem__("registry_hash", "0" * 64), "registre d'un autre profil (hash)")
        gi = next(i for i, e in enumerate(man["tensors"]) if e["id"] == "grid")
        refused(lambda m, b: m["tensors"][gi].__setitem__("channels", list(reversed(m["tensors"][gi]["channels"]))), "ordre des canaux permute")
        refused(lambda m, b: m["tensors"][gi].__setitem__("shape", [m["tensors"][gi]["shape"][0], 16, 64]), "forme modifiee")
        refused(lambda m, b: m["tensors"][gi].__setitem__("nbytes", m["tensors"][gi]["nbytes"] - 4), "nbytes incoherent")
        refused(lambda m, b: b.__setitem__("grid.bin", b["grid.bin"][:-4] + b"\0\0\x80\x7f"), "buffer altere (sha256)")
        refused(lambda m, b: b.pop("bank.bin"), "buffer absent")
        refused(lambda m, b: m["tensors"].append(dict(m["tensors"][0])), "identifiants dupliques")
        refused(lambda m, b: m["tensors"][0].__setitem__("extra", 1), "champ non prevu (schema)")
        refused(lambda m, b: m.__setitem__("phase", "maybe"), "phase hors enum (schema)")
    # ---- detection d'observations invalides ----
    o = make_obs("post_spawn")
    def bad(mut, what):
        x = {k: np.array(v, copy=True) for k, v in o.items()}; mut(x); ok(bool(R.validate_obs(x, reg, "post_spawn")), f"detecte : {what}")
    bad(lambda x: x.__setitem__("grid", x["grid"][:, :16]), "forme de grid")
    bad(lambda x: x["self"].__setitem__(0, np.nan), "NaN dans self")
    bad(lambda x: x["grid"].__setitem__((0, 0, 0), 1.5), "fraction de trame > 1")
    bad(lambda x: x.__setitem__("intrus", np.zeros(3, np.float32)), "cle inconnue")
    bad(lambda x: x.pop("bank"), "cle manquante")
    bad(lambda x: x["ptr_mask"].__setitem__((S.T["ATTACK_PLAYER"], S.OFF["players"][0] + 60), True), "pointeur vers un candidat absent")
    bad(lambda x: x["type_mask"].__setitem__(S.T["NUKE_MIRV"], True), "type autorise sans pointeur")
    bad(lambda x: x["players"].__setitem__((S.N_PLAYERS - 1, 0), 0.5), "ligne de remplissage non nulle")
    bad(lambda x: x.__setitem__("bmask", x["bmask"].astype(np.float32)), "dtype de masque")
    # ---- checkpoints ----
    e = R.check_ckpt_arch(IT3_ARCH, reg)
    if name == "v3" or name == "v3_sv5": ok(not e, f"arch it3 compatible avec {name} {e}")
    else: ok(bool(e), f"arch it3 refusee par le profil {name}")
    ok(bool(R.check_ckpt_arch({**IT3_ARCH, "spawnfeat": "legacy"}, reg)), "spawnfeat different refuse")
    ok(bool(R.check_ckpt_arch({**IT3_ARCH, "obs_registry_hash": "0" * 64}, reg)), "hash de registre different refuse")
    try: R.schema_errors({}, {"type": "object", "oneOf": []}); ok(False, "mot-cle de schema non supporte -> erreur")
    except ValueError: ok(True, "mot-cle de schema non supporte -> erreur (jamais ignore)")
    return res, reg["hash"]


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--child":
        res, h = child(sys.argv[2]); print(json.dumps({"res": res, "hash": h})); return 0
    total = fail = 0; hashes = {}
    for name, env in PROFILES.items():
        e = {k: v for k, v in os.environ.items() if not k.startswith("OFSI_")}; e.update(env); e["PYTHONPATH"] = str(ROOT)
        r = subprocess.run([sys.executable, __file__, "--child", name], env=e, capture_output=True, text=True, cwd=ROOT)
        if r.returncode != 0: print(f"[{name}] ECHEC du processus :\n{r.stderr[-2000:]}"); fail += 1; total += 1; continue
        out = json.loads(r.stdout.strip().splitlines()[-1]); hashes[name] = out["hash"]
        for good, msg in out["res"]:
            total += 1; fail += not good
            if not good: print(f"[{name}] ECHEC : {msg}")
        print(f"[{name}] {sum(g for g, _ in out['res'])}/{len(out['res'])} PASS, registre {out['hash'][:12]}")
    total += 1
    if len(set(hashes.values())) != len(hashes): fail += 1; print("ECHEC : deux profils differents ont le meme hash de registre")
    # aucun chemin existant n'importe le registre (comportement par defaut inchange)
    users = [p for p in (ROOT / "ofsi").rglob("*.py") if "obs_registry" in p.read_text(encoding="utf-8", errors="ignore") and p.name not in ("obs_registry.py", "test_obs_registry.py")]
    total += 1
    if users: fail += 1; print("ECHEC : obs_registry importe par", users)
    print(f"TOTAL {total - fail}/{total} PASS, {fail} echec(s)")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
