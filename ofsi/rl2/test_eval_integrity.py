"""Integrite des mesures d'evaluation (eval_big / compare_big), SANS moteur : classification de fin de partie (STR-041), journal d'integrite par partie (STR-049 : tuile choisie/acceptee),
trace de decision optionnelle (STR-002/051 : aucun effet sur les resultats ni sur les generateurs aleatoires), refus de comparaison entre profils (compare_big).
La boucle REELLE `eval_big.play` est executee sur une Session simulee (moteur factice scripte) ; la comparaison a l'ancienne version de `play` (commit 22a6f33) verifie le comportement inchange."""
import sys, os, io, json, random, pathlib, tempfile, subprocess, contextlib, types, importlib.util
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
BASE_REF = "22a6f33"                       # version de eval_big.py AVANT l'extraction de classify_step et le journal d'integrite


# ---------------- moteur / session / agent simules ----------------
def alive(tick, tiles=50, ok=True):
    return {"spawnPhase": False, "tick": tick, "self": {"id": "P1", "alive": ok, "tiles": tiles, "troops": 5000, "maxTroops": 10000, "gold": 0, "units": {}},
            "units": [], "players": [{"id": "P2"}], "incomingAttacks": [], "outgoingAttacks": [], "nOthersAlive": 1}


def scenario(kind, accepted=430, exposed=True):
    sp = {"state": {"spawnPhase": True, "tick": 1}}                          # resultat de l'apply du SPAWN (agent pas encore present)
    post = {"state": alive(100)}                                            # apres spawn_wait
    body = {"win": [{"state": alive(120)}, {"state": alive(140), "winner": "P1"}],
            "loss_winner_other": [{"state": alive(120)}, {"state": alive(140), "winner": "P2"}],
            "dead": [{"state": alive(120)}, {"state": alive(140, ok=False)}],
            "dead_obs_none": [{"state": alive(120)}, {"state": {"spawnPhase": False, "tick": 140}}],
            "spawn_failed": [], "horizon": []}[kind]
    if kind == "spawn_failed": post = {"state": {"spawnPhase": False, "tick": 100}}
    pl = [{"id": "P1", "clientID": "CID", "type": "HUMAN", "alive": kind not in ("dead", "spawn_failed"), "tiles": 50, "troops": 1, "gold": 0},
          {"id": "P2", "clientID": None, "type": "BOT", "alive": True, "tiles": 30, "troops": 1, "gold": 0}]
    if exposed: pl[0]["spawnTile"] = accepted
    return {"script": [sp, post] + body, "players": pl}


SCEN = {}


class FakeEngine:
    def __init__(self, sc): self.script = [json.loads(json.dumps(x)) for x in sc["script"]]; self.players = sc["players"]; self.tick = 0
    def step_state(self, ticks=1, intents=None):
        self.tick += ticks; r = self.script.pop(0) if self.script else {"state": alive(self.tick)}; r["state"]["tick"] = self.tick; return r
    def step(self, n): self.tick += n; return {"spawnPhase": False}
    def result(self): return {"tick": self.tick, "players": self.players, "winner": None}
    def close(self): pass


def make_fake_session_cls():
    from ofsi.rl2.env2 import Session
    from ofsi.rl2 import space as S

    class FakeSession(Session):                 # apply / spawn_wait REELS ; moteur, start et observe simules
        def __init__(self, decide_every=20, max_steps=1500):
            self.de, self.max_steps = decide_every, max_steps; self.invalid_exec = 0; self.exec_n = 0; self.step_i = 0; self.cid = "CID"; self.W, self.H = 100, 50; self.land_total = 1000; self.e = FakeEngine(scenario("horizon"))
        def start(self, cfg, seed): self.e = FakeEngine(SCEN[seed]); self.last = {"state": {"spawnPhase": True, "tick": 0}, "costs": {}}; return self.observe()
        def observe(self):
            st = self.last["state"]; tm = np.zeros(S.NT, bool); pm = np.zeros((S.NT, S.NB), bool)
            if "self" not in st:
                if not st.get("spawnPhase"): return None
                st = self._blank_state(st); cands = {"spawn": [(10, 2, 0.5, 210), (30, 4, 0.9, 430)]}; tm[S.T["SPAWN"]] = True; pm[S.T["SPAWN"], S.OFF["spawn"][0]:S.OFF["spawn"][0] + 2] = True
            else: cands = {}; tm[[S.T["STOP"], S.T["ATTACK_NEUTRAL"]]] = True
            self.cur = (st, {}, cands); return {"type_mask": tm, "ptr_mask": pm}
        def close(self): pass
    return FakeSession


class FakeAgent:
    """Agent qui CONSOMME les trois generateurs globaux (random, numpy, torch) a chaque decision : toute consommation supplementaire par la trace decalerait ses tirages."""
    def __init__(self): self.draws = []
    def act(self, obs, st, costs, cands):
        import torch
        from ofsi.rl2 import space as S
        self.draws.append((random.random(), float(np.random.random()), float(torch.rand(1))))
        if st.get("spawnPhase"): return [(S.T["SPAWN"], S.OFF["spawn"][0] + 1, None)]
        return [(S.T["ATTACK_NEUTRAL"], 0, 3), (S.T["ATTACK_PLAYER"], S.OFF["players"][0] + 5, 2), (S.T["STOP"], 0, None), (S.T["STOP"], 0, None)]      # 2e : cible hors liste -> invalide ; 4e : au-dela de M_SUB -> tronque


@contextlib.contextmanager
def patched():
    from ofsi.rl2 import env2, league
    old_s, old_m = env2.Session, league.make_agent; agents = []
    env2.Session = make_fake_session_cls(); league.make_agent = lambda spec, *a, **k: (agents.append(FakeAgent()), agents[-1])[1]
    try: yield agents
    finally: env2.Session, league.make_agent = old_s, old_m


def run(play, kind, horizon=6, trace=0, **kw):
    seed = f"fake_{kind}_{kw.get('accepted', 430)}_{kw.get('exposed', True)}"; SCEN[seed] = scenario(kind, **kw)
    spec = {"map": "Iceland", "bots": 20, "difficulty": "Medium", "overtime": True, "_seed": seed, "_id": 7}
    with patched() as agents:
        r = play((spec, "fake", horizon) + (({"trace_decisions": trace},) if trace else ()))
    assert "error" not in r, r.get("error"); return r, agents[0]


# ---------------- tests ----------------
def test_classify_step_table():
    """STR-041 : table d'entrees minimales -> issue (fonction pure, sans moteur)."""
    from ofsi.rl2.eval_big import classify_step as C
    me = lambda ok=True: {"id": "A", "alive": ok}
    table = [  # (r, after_spawn, attendu)
        ({"state": {"spawnPhase": False}}, True, ("spawn_failed", False)),
        ({"state": {"spawnPhase": False, "self": me()}}, True, (None, False)),
        ({"state": {"self": me()}, "winner": "A"}, False, ("win", True)),
        ({"state": {"self": me()}, "winner": "B"}, False, ("loss_winner_other", False)),
        ({"state": {}, "winner": "B"}, False, ("loss_winner_other", False)),                 # vainqueur declare, agent absent de l'etat
        ({"state": {"self": me(False)}, "winner": "B"}, False, ("loss_winner_other", False)),  # le vainqueur prime sur la mort (ordre historique)
        ({"state": {"self": me(False), "spawnPhase": False}}, False, ("dead", False)),
        ({"state": {"self": me(False), "spawnPhase": True}}, False, (None, False)),            # pas de mort en phase d'apparition
        ({"state": {"self": me()}, "winner": None}, False, (None, False)),                     # continue ; « horizon » si la boucle s'epuise
        ({"state": {"spawnPhase": False}}, False, (None, False)),                               # agent absent hors spawn : « dead » decide par observe() -> None au tour suivant
    ]
    for r, af, exp in table: assert C(r, after_spawn=af) == exp, (r, af, C(r, after_spawn=af), exp)


def test_play_end_classification_fixture():
    """STR-041 : boucle REELLE de play sur session simulee : win / loss_winner_other / dead (x2) / horizon / spawn_failed."""
    from ofsi.rl2.eval_big import play
    exp = {"win": ("win", True, 3), "loss_winner_other": ("loss_winner_other", False, 3), "dead": ("dead", False, 3), "dead_obs_none": ("dead", False, 3), "horizon": ("horizon", False, 6), "spawn_failed": ("spawn_failed", False, 1)}
    for kind, (end, win, steps) in exp.items():
        r, _ = run(play, kind); assert (r["end"], r["win"], r["steps"]) == (end, win, steps), (kind, r["end"], r["win"], r["steps"])
        assert r["integrite"]["fin"] == end and r["integrite"]["tick_fin"] == r["tick"] and r["integrite"]["decisions"] == steps


def _old_play():
    try: src = subprocess.run(["git", "show", f"{BASE_REF}:ofsi/rl2/eval_big.py"], cwd=ROOT, capture_output=True, text=True, timeout=30, check=True).stdout
    except Exception: return None
    m = types.ModuleType("eval_big_old"); m.__file__ = str(ROOT / "ofsi/rl2/eval_big.py"); exec(compile(src, "eval_big_old", "exec"), m.__dict__); return m.play


def test_behavior_identical_to_previous_version():
    """Comportement INCHANGE : memes sorties (hors champs additifs et duree) que la version d'avant le refactoring, pour chaque issue."""
    from ofsi.rl2.eval_big import play
    old = _old_play()
    if old is None: print("  (ignore : git show indisponible)"); return
    for kind in ("win", "loss_winner_other", "dead", "dead_obs_none", "horizon", "spawn_failed"):
        a, ag_a = run(play, kind); b, ag_b = run(old, kind)
        strip = lambda d: {k: v for k, v in d.items() if k not in ("secondes", "integrite", "_trace_decisions", "mask_viol_param")}
        assert strip(a) == strip(b), (kind, {k for k in strip(a) if strip(a)[k] != strip(b).get(k)})
        assert set(a) - set(b) == {"integrite", "mask_viol_param"}, set(a) - set(b)      # champs ADDITIFS (mask_viol_param : STR-082, 2026-12-07)
        assert a["mask_viol_param"] == 0


def test_integrity_block_spawn_tiles_and_identity():
    """STR-049 : tuile CHOISIE (avant apply) et tuile ACCEPTEE (spawnTile du moteur) ; absence explicite si l'adaptateur ne l'expose pas ; graine, config, code, profil."""
    from ofsi.rl2.eval_big import play
    from ofsi.rl2 import space as S
    r, _ = run(play, "horizon"); g = r["integrite"]
    assert g["spawn_choisie"] == {"tile": 430, "x": 30, "y": 4} and g["spawn_acceptee"] == {"tile": 430, "x": 30, "y": 4} and g["spawn_identique"] is True and g["spawn_acceptee_source"].startswith("moteur")
    assert g["graine_moteur"] == r["spec"]["_seed"] and g["cfg_moteur"] == {"map": "Iceland", "bots": 20, "difficulty": "Medium", "overtime": True, "agents": 1, "nations": "default"}
    assert g["session"] == {"decide_every": 20, "max_steps": 56} and g["horizon"] == 6 and g["agent"] == "fake"
    assert g["profil"]["obs"] == S.OBS_PROFILE and g["profil"]["fracs"] == S.FRAC_PROFILE and g["profil"]["spawnfeat"] == S.SPAWNFEAT and g["profil"]["compact"] is False
    assert set(g["code"]) == {"git_head", "git_dirty", "engine_commit", "adapter_sha256"} and g["code"]["git_head"] and len(g["code"]["git_head"]) == 40
    r2, _ = run(play, "horizon", accepted=431); assert r2["integrite"]["spawn_acceptee"]["tile"] == 431 and r2["integrite"]["spawn_identique"] is False
    r3, _ = run(play, "horizon", exposed=False); g3 = r3["integrite"]
    assert g3["spawn_acceptee"] is None and g3["spawn_acceptee_source"] == "non_expose" and g3["spawn_identique"] is None and g3["spawn_choisie"]["tile"] == 430
    assert r["spawn"] == {"x": 30, "y": 4, "masse": 0.9, "masse_max": 0.9, "n_cand": 2}     # champ historique INCHANGE
    json.dumps(r)


def _rng_state():
    import torch
    return (random.getstate(), repr(np.random.get_state()), torch.get_rng_state().tolist())


def test_trace_no_effect_on_results_or_rng():
    """STR-002/051 : --trace-decisions ne change ni les resultats ni la sequence des generateurs aleatoires (globaux random/numpy/torch)."""
    import torch
    from ofsi.rl2.eval_big import play
    out = []
    for n in (0, 3, 50):
        random.seed(123); np.random.seed(123); torch.manual_seed(123)
        r, ag = run(play, "horizon", trace=n); out.append((r, ag.draws, _rng_state()))
    base = {k: v for k, v in out[0][0].items() if k != "secondes"}
    for r, draws, st in out[1:]:
        assert {k: v for k, v in r.items() if k not in ("secondes", "_trace_decisions")} == base
        assert draws == out[0][1] and st == out[0][2], "la trace a consomme un generateur aleatoire"
    assert "_trace_decisions" not in out[0][0]
    tr = out[1][0]["_trace_decisions"]; assert len(tr) == 3; assert len(out[2][0]["_trace_decisions"]) == 6      # plafonne par la duree de la partie
    from ofsi.rl2 import space as S
    t0, t1 = tr[0], tr[1]
    assert t0["spawnPhase"] and t0["types_disponibles"] == [S.T["SPAWN"]] and t0["actions"][0]["statut"] == "execute" and t0["actions"][0]["intent"] == {"type": "spawn", "tile": 430} and t0["actions"][0]["domaine"] == "spawn" and t0["actions"][0]["indice"] == 1 and t0["actions"][0]["ptr_disponibles"] == 2
    st_ = [a["statut"] for a in t1["actions"]]; assert st_ == ["execute", "invalide", "aucun_intent", "tronque"], st_
    assert t1["invalid_exec_delta"] == 1 and t1["types_disponibles_n"] == 2 and abs(t1["actions"][0]["fraction"] - float(S.FRACS[3])) < 1e-9 and t1["actions"][1]["domaine"] == "players" and t1["actions"][1]["indice"] == 5
    json.dumps(tr)


def test_compare_big_refuses_profile_mismatch():
    from ofsi.rl2 import compare_big as CB
    d = tempfile.mkdtemp(); part = lambda w: {"spec": {"map": "Iceland", "_id": 1, "_seed": "x"}, "survit": True, "win": w, "end": "win" if w else "horizon", "tick": 10, "part_territoire": 0.5}
    def wr(name, **top):
        p = os.path.join(d, name); json.dump({"agent": name, "horizon": 6, "parties": [part(True)], **top}, open(p, "w")); return p
    old = wr("old.json", obs_profile="v3"); leg = wr("leg.json", obs_profile="v3", spawnfeat="legacy"); share = wr("share.json", obs_profile="v3", spawnfeat="share"); v2 = wr("v2.json", obs_profile="v2", spawnfeat="legacy")
    def go(*argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            try: CB.main(list(argv)); code = 0
            except SystemExit as e: code = e.code
        return code, buf.getvalue()
    c, o = go(old, leg); assert c == 0 and "1 parties appariees" in o, o                                 # ancien JSON sans spawnfeat = legacy
    c, o = go(old, share); assert c == 5 and "COMPARAISON REFUSEE" in o and "spawnfeat" in o and "parties appariees" not in o, o
    c, o = go(leg, v2); assert c == 5 and "obs_profile" in o, o
    c, o = go(old, share, "--allow-profile-mismatch"); assert c == 0 and "ATTENTION" in o and "1 parties appariees" in o, o


def test_engine_spawn_tile_and_trace_identity():
    """MOTEUR REEL (court : 8 decisions, Iceland 20 bots, professeur v5) : la tuile ACCEPTEE est exposee par l'adaptateur (result().players[].spawnTile) ; resultats identiques avec et sans trace."""
    if not (ROOT / "vendor/openfront-engine/osi/daemon.mts").exists(): print("  (ignore : moteur absent)"); return
    from ofsi.rl2.eval_big import play
    spec = {"map": "Iceland", "bots": 20, "difficulty": "Medium", "overtime": True, "_seed": "bg_integrity_test", "_id": 1}
    a = play((spec, "teacher5", 8)); b = play((spec, "teacher5", 8, {"trace_decisions": 8}))
    assert "error" not in a and "error" not in b, (a.get("error"), b.get("error"))
    g = a["integrite"]; print("  spawn choisie", g["spawn_choisie"], "acceptee", g["spawn_acceptee"], "source", g["spawn_acceptee_source"], "code", g["code"])
    if (ROOT / "vendor/openfront-engine/osi/daemon.mts").read_text().count("spawnTile"): assert g["spawn_acceptee_source"] != "non_expose" and g["spawn_acceptee"] is not None
    strip = lambda d: {k: v for k, v in d.items() if k not in ("secondes", "_trace_decisions")}
    assert strip(a) == strip(b), {k for k in strip(a) if strip(a)[k] != strip(b).get(k)}
    assert len(b["_trace_decisions"]) == a["steps"] and sum(t["invalid_exec_delta"] for t in b["_trace_decisions"]) == b["invalid_exec"]; json.dumps(b)


if __name__ == "__main__":
    for _n in [x for x in list(globals()) if x.startswith("test_")]: globals()[_n](); print("ok", _n)
