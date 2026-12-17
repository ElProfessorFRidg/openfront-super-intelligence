"""Debit de parties en direct (parties par heure) : comptage par le worker SANS toucher au jeu, calcul par le coordinateur, adresse publique.

Unitaires : sortie « [k/N] » d'eval_big (reprise « deja n » comprise), league, fin d'etape d'eval ; fenetres 15 / 60 min ; somme de plusieurs taches
d'une machine ; machine hors ligne ; liste blanche STRICTE et recursive de /api/v1/public/live ; 404 sans OFSI_PUBLIC_LIVE ; cache et 429 ;
persistance apres redemarrage du coordinateur ; minuit a Paris (zoneinfo et repli). Plus : device_mode cpu par defaut des scripts d'evaluation,
sessions simultanees d'une identite, verrou d'instance du worker, incident « applied sans committed ».
Integration : un coordinateur, un VRAI worker et un script synthetique (a la place d'eval_big.py dans la version signee) qui imprime « [k/N] »
toutes les 5 s : le debit apparait dans /api/v1/public/live ; le delai est mesure et affiche."""
import datetime, json, os, pathlib, shutil, subprocess, sys, tempfile, time, unittest, urllib.request, urllib.error
from distributed.coordinator.server import App
from distributed.coordinator import ext_gph as G, instances as INST, ext_agent as EA
from distributed.common import device_mode as DM
from distributed.worker import games as GM, runners as R
from distributed.tests.harness import Cluster, make_code_repo, git, ADMIN

T0 = 1797500000.0            # 2026-12-17 (hiver, UTC+1)


def mkapp(d):
    return App(pathlib.Path(d) / "c", "t" * 32)


def add_worker(app, wid, name, online=1, last_seen=None):
    with app.store.tx() as db:
        db.execute("INSERT INTO workers(id,name,token_hash,created,online,last_seen,agent) VALUES(?,?,?,?,?,?,?)", (wid, name, "h_" + wid, T0, online, last_seen or T0, "3.4"))


def add_task(app, tid, wid, lease, kind="script", script="ofsi/rl2/eval_big.py", exp="d2", status="running"):
    with app.store.tx() as db:
        if not db.execute("SELECT 1 FROM experiments WHERE id=?", (exp,)).fetchone(): db.execute("INSERT INTO experiments(id,title,created) VALUES(?,?,?)", (exp, exp, T0))
        db.execute("INSERT INTO tasks(id,experiment_id,name,kind,params,req,status,lease_id,lease_worker,fingerprint,created,started) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                   (tid, exp, tid, kind, json.dumps({"script": script, "args": ["--workers", "4"]} if kind == "script" else {}), "{}", status, lease, wid, "fp_" + tid, T0, T0))


EVAL_BIG_OUT = """deja 3 ; a jouer 5
[4/8] NorthAmerica 20 timeout depart 21 fin 9 rang 4 part 0.05
[5/8] NorthAmerica 20 dead depart 21 fin 9 rang 11 part 0.0
"""


class WorkerCounting(unittest.TestCase):
    def test_eval_big_lines_and_resume(self):
        c = GM.Counter({"kind": "script", "params": {"script": "ofsi/rl2/eval_big.py", "args": ["--workers", "4", "--games", "2"]}})
        self.assertTrue(c.feed(EVAL_BIG_OUT.splitlines(), now=10))
        self.assertEqual(c.snapshot(), {"done": 2, "total": 5, "running": 3, "t_last_game": 10}, "les 3 parties reprises (deja 3) ne comptent pas")
        c.feed(["[6/8] x", "[7/8] x", "[8/8] x", "ATTENTION : rien", "carte  bots"], now=20)
        self.assertEqual(c.snapshot(alive=False), {"done": 5, "total": 5, "running": 0, "t_last_game": 20})

    def test_running_is_bounded_by_what_remains(self):
        c = GM.Counter({"kind": "script", "params": {"script": "ofsi/rl2/eval_big.py", "args": ["--workers", "12"]}})
        c.feed(["deja 0 ; a jouer 4"]); self.assertEqual(c.snapshot()["running"], 4); c.feed(["[1/4] a", "[2/4] b", "[3/4] c"]); self.assertEqual(c.snapshot()["running"], 1)

    def test_outcome_fields_are_never_parsed(self):
        """Deux sorties identiques au compte pres mais d'issues opposees donnent le MEME instantane."""
        a, b = (GM.Counter({"kind": "script", "params": {"script": "ofsi/rl2/eval_big.py"}}) for _ in range(2))
        a.feed(["deja 0 ; a jouer 1", "[1/1] World 50 win depart 51 fin 1 rang 1 part 1.0"], now=5)
        b.feed(["deja 0 ; a jouer 1", "[1/1] World 50 dead depart 51 fin 40 rang 40 part 0.0"], now=5)
        self.assertEqual(a.snapshot(), b.snapshot()); self.assertEqual(set(a.snapshot()), {"done", "total", "running", "t_last_game"})

    def test_league_and_non_game_tasks(self):
        c = GM.Counter({"kind": "script", "params": {"script": "ofsi/rl2/league.py", "args": ["--agents", "a,b,c", "--rounds", "1", "--maps", "Onion"]}})
        self.assertEqual(c.total, 6)
        c.feed([f"{'a':28s} vs {'b':28s} {'Onion':10s} -> 1.0 (tuiles 5 / 0)", '{"classement": []}']); self.assertEqual(c.done, 1)
        self.assertIsNone(GM.script_name({"kind": "script", "params": {"script": "ofsi/rl2/collect_v2.py"}}))
        self.assertIsNone(GM.script_name({"kind": "ppo_train", "params": {}}))
        self.assertEqual(GM.script_name({"kind": "paired_eval", "params": {}}), "paired_eval")

    def test_script_runner_counts_from_real_process_output(self):
        """runners.Script (vrai processus) : la sortie va dans le journal de la tache ; games() la lit sans rien changer a la tache."""
        d = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_gph_")); self.addCleanup(shutil.rmtree, d, True)
        (d / "distributed").mkdir(); (d / "distributed/allowed_scripts.json").write_text(json.dumps({"scripts": ["ofsi/rl2/eval_big.py"]}))
        (d / "ofsi/rl2").mkdir(parents=True)
        (d / "ofsi/rl2/eval_big.py").write_text("import time\nprint('deja 1 ; a jouer 3', flush=True)\nfor k in range(2, 5):\n    time.sleep(0.2); print(f'[{k}/4] M 20 win', flush=True)\n")
        log = d / "t.log"; log.write_text("=== tentative precedente\n[1/4] ancienne ligne\n")
        t = {"id": "t1", "kind": "script", "params": {"script": "ofsi/rl2/eval_big.py", "args": ["--workers", "2"]}, "lease_id": "l_abcd1234"}
        run = R.Script(t, d, sys.executable, dict(os.environ), log); run.build(); run.start()
        while run.poll() is None: run.games(); time.sleep(0.05)
        g = run.games(); self.assertEqual((g["done"], g["total"], g["running"]), (3, 3, 0), g)
        self.assertIn("[4/4] M 20 win", log.read_text(), "la sortie de la tache est intacte")

    def test_eval_step_count_from_output_json(self):
        d = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_gph_")); self.addCleanup(shutil.rmtree, d, True)
        t = {"id": "e1", "kind": "paired_eval", "params": {"envs": 4}, "lease_id": "l_abcd1234"}
        run = R.Eval(t, d, sys.executable, dict(os.environ), d / "e.log"); run.outs = [("agent_a", d / "a.json"), ("agent_b", d / "b.json")]
        run.steps = [[sys.executable, "-c", f"import json; json.dump({{'parties': [{{'win': True}}, {{'win': False}}]}}, open({str(d / 'a.json')!r}, 'w'))"],
                     [sys.executable, "-c", f"import json; json.dump({{'parties': [{{}}, {{}}]}}, open({str(d / 'b.json')!r}, 'w'))"]]
        run.start()
        while run.poll() is None: time.sleep(0.05)
        self.assertEqual(run.games()["done"], 4); self.assertEqual(run.games()["running"], 0)


class Coordinator(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="ofsi_gphc_"); self.addCleanup(shutil.rmtree, self.d, True); self.app = mkapp(self.d)
        self.addCleanup(lambda: self.app.store.close())
        add_worker(self.app, "w_a", "MSI"); add_worker(self.app, "w_b", "cloud"); add_worker(self.app, "w_off", "vieux", online=0, last_seen=T0 - 7200)
        add_task(self.app, "t1", "w_a", "l_1"); add_task(self.app, "t2", "w_a", "l_2", kind="eval", exp="d3"); add_task(self.app, "t3", "w_b", "l_3")

    def feed(self, tid, lease, wid, done, now, running=2):
        return G.ingest(self.app, wid, tid, lease, {"done": done, "total": 100, "running": running}, now=now)

    def test_cumulative_counts_are_idempotent_and_lease_checked(self):
        self.assertEqual(self.feed("t1", "l_1", "w_a", 3, T0), 3); self.assertEqual(self.feed("t1", "l_1", "w_a", 3, T0 + 5), 0, "renvoi : rien de plus")
        self.assertEqual(self.feed("t1", "l_1", "w_a", 5, T0 + 10), 2)
        self.assertEqual(self.feed("t1", "l_bad", "w_a", 50, T0 + 10), 0, "bail perime ignore"); self.assertEqual(self.feed("t1", "l_1", "w_b", 50, T0 + 10), 0, "autre machine ignoree")

    def test_windows_15_and_60_minutes(self):
        now = T0 + 7200
        self.feed("t1", "l_1", "w_a", 30, now - 50 * 60)        # 30 parties il y a 50 min
        self.feed("t1", "l_1", "w_a", 40, now - 10 * 60)        # 10 parties il y a 10 min
        self.feed("t1", "l_1", "w_a", 42, now - 90 * 60 + 1)    # (ignore : compte cumulatif deja depasse)
        st = G.stats(self.app, now)["w_a"]
        self.assertEqual((st["gph"], st["last_h"], st["gph15"]), (40.0, 40, 40.0), st)
        st = G.stats(self.app, now + 6 * 60)["w_a"]; self.assertEqual(st["gph15"], 0.0); self.assertEqual(st["gph"], 40.0)
        st = G.stats(self.app, now + 55 * 60)["w_a"]; self.assertEqual(st["gph"], 0.0); self.assertEqual(st["last_h"], 0)

    def test_partial_minute_prorata(self):
        m0 = int(T0 // 60) * 60; self.feed("t1", "l_1", "w_a", 60, m0 + 1)
        st = G.stats(self.app, m0 + 3600 + 30)["w_a"]
        self.assertEqual(st["gph"], 30.0, "minute a cheval sur le debut de la fenetre : moitie"); self.assertEqual(st["last_h"], 0, "entier : minutes entieres seulement")

    def test_several_tasks_on_one_machine_are_summed(self):
        now = T0 + 100
        self.feed("t1", "l_1", "w_a", 5, now, running=4); self.feed("t2", "l_2", "w_a", 7, now, running=8); self.feed("t3", "l_3", "w_b", 2, now, running=1)
        st = G.stats(self.app, now + 1)
        self.assertEqual((st["w_a"]["gph"], st["w_a"]["running"]), (12.0, 12)); self.assertEqual((st["*"]["gph"], st["*"]["running"], st["*"]["today"]), (14.0, 13, 14))

    def test_offline_machine_and_idle_machine_have_zeros(self):
        p = G.public_payload(self.app, T0 + 60)
        off = next(m for m in p["machines"] if m["name"] == "vieux")
        self.assertEqual((off["online"], off["busy"], off["gph"], off["running"], off["task"], off["exp"]), (False, False, 0.0, 0, None, None))
        self.assertEqual(p["machines"][-1]["name"], "vieux", "machines en ligne d'abord")
        ws = [{"id": "w_off"}]; G.decorate_workers(self.app, ws); self.assertEqual(ws[0]["gph"], 0.0); self.assertEqual(ws[0]["today"], 0)

    def test_public_payload_exact_format_and_strict_whitelist(self):
        now = T0 + 300; self.feed("t1", "l_1", "w_a", 4, now - 30); self.feed("t3", "l_3", "w_b", 9, now - 20)
        p = G.public_payload(self.app, now)
        self.assertEqual(G.whitelist_violations(p), []); self.assertEqual(set(p), {"t", "total", "machines"})
        self.assertEqual(set(p["total"]), set(G.TOTAL_KEYS)); self.assertTrue(all(set(m) == set(G.MACHINE_KEYS) for m in p["machines"]))
        a = next(m for m in p["machines"] if m["name"] == "MSI"); self.assertEqual((a["task"], a["exp"], a["busy"]), ("eval_big", "d2", True))
        self.assertEqual(p["machines"][0]["name"], "cloud", "trie par gph parmi les machines en ligne")
        txt = json.dumps(p)
        for bad in ("w_a", "w_b", "l_1", "h_w_a", "win", "hw", "127.0.0.1"): self.assertNotIn(bad, txt)
        for extra in ({"x": 1}, {"total": {**p["total"], "ip": "1.2.3.4"}}, {"machines": [{**p["machines"][0], "id": "w_a"}]}, {"machines": [{**p["machines"][0], "gph": {"win": 1}}]}):
            self.assertTrue(G.whitelist_violations({**p, **extra}), f"un champ hors liste doit etre detecte : {extra}")

    def test_at_most_12_machines(self):
        for i in range(15): add_worker(self.app, f"w_x{i}", f"pc{i:02d}")
        self.assertEqual(len(G.public_payload(self.app, T0)["machines"]), 12)

    def test_cache_and_rate_limits(self):
        pl = G.PublicLive(per_ip=3, global_=5)
        self.assertEqual([pl.allow("1.1.1.1", T0) for _ in range(4)], [True, True, True, False])
        self.assertTrue(pl.allow("2.2.2.2", T0)); self.assertTrue(pl.allow("3.3.3.3", T0)); self.assertFalse(pl.allow("4.4.4.4", T0), "limite globale")
        self.assertTrue(pl.allow("1.1.1.1", T0 + 61), "fenetre glissante d'une minute")
        b1 = pl.body(self.app, T0); self.feed("t1", "l_1", "w_a", 9, T0 + 1)
        self.assertEqual(pl.body(self.app, T0 + 5), b1, "cache 10 s"); self.assertNotEqual(pl.body(self.app, T0 + 11), b1)

    def test_persistence_after_restart(self):
        now = time.time(); self.feed("t1", "l_1", "w_a", 6, now - 120); before = G.stats(self.app, now)["w_a"]
        self.app.store.close(); self.app = mkapp(self.d)
        self.assertEqual(G.stats(self.app, now)["w_a"], before); self.assertEqual(self.feed("t1", "l_1", "w_a", 6, now), 0, "pas de double compte apres redemarrage")

    def test_legacy_agent_eval_counted_at_completion(self):
        self.assertEqual(G.legacy_complete(self.app, "w_a", {"task_id": "t2", "lease_id": "l_2", "outcome": "succeeded", "result": {"n": 24, "wins": 3}}, T0), 24)
        self.assertEqual(G.legacy_complete(self.app, "w_a", {"task_id": "t2", "lease_id": "l_2", "outcome": "succeeded", "result": {"n": 24}}, T0), 0)
        self.assertEqual(G.legacy_complete(self.app, "w_a", {"task_id": "t1", "lease_id": "l_1", "outcome": "succeeded", "result": {"n": 5}}, T0), 0, "script : pas de compte de fin")

    def test_purge_is_bounded(self):
        self.feed("t1", "l_1", "w_a", 1, time.time() - 30 * 3600)
        G.tick(self.app); self.assertEqual(self.app.store.q1("SELECT COUNT(*) n FROM games_min")["n"], 0); self.assertEqual(self.app.store.q1("SELECT COUNT(*) n FROM games_lease")["n"], 0)

    def test_today_starts_at_paris_midnight(self):
        mid = G.paris_midnight(T0); self.assertEqual(datetime.datetime.fromtimestamp(mid, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"), "2026-12-16 23:00")
        self.feed("t1", "l_1", "w_a", 5, mid - 120); self.feed("t1", "l_1", "w_a", 8, mid + 60)
        self.assertEqual(G.stats(self.app, mid + 600)["w_a"]["today"], 3)


class ParisMidnight(unittest.TestCase):
    def test_summer_and_winter(self):
        f = lambda s: datetime.datetime.fromtimestamp(G.paris_midnight(datetime.datetime.fromisoformat(s).timestamp()), datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")
        self.assertEqual(f("2026-07-01T12:00:00+00:00"), "2026-06-30 22:00"); self.assertEqual(f("2026-12-17T23:30:00+00:00"), "2026-12-17 23:00")
        self.assertEqual(f("2026-03-29T12:00:00+00:00"), "2026-03-28 23:00", "jour du passage a l'heure d'ete : minuit encore en UTC+1")
        self.assertEqual(f("2026-10-25T12:00:00+00:00"), "2026-10-24 22:00", "jour du passage a l'heure d'hiver : minuit encore en UTC+2")

    def test_fallback_matches_zoneinfo_all_year(self):
        try:
            from zoneinfo import ZoneInfo; ZoneInfo("Europe/Paris")
        except Exception: self.skipTest("base des fuseaux absente")
        t = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc).timestamp()
        for i in range(0, 366 * 24, 1):
            ts = t + i * 3600 + 1234
            self.assertEqual(G.paris_midnight_fallback(ts), G.paris_midnight(ts), datetime.datetime.fromtimestamp(ts, datetime.timezone.utc))


class EvalOutcomes(unittest.TestCase):
    """STR-120 : parties COUPEES (timeout) visibles par bras et en apparie ; plafond de securite 6000 au lieu de 1500."""
    def mk(self, kind, arms):
        d = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d, True)
        run = R.Eval({"id": "e", "kind": kind, "params": {}, "lease_id": "l_abcd1234"}, d, sys.executable, {}, d / "l.log"); run.outs = []
        for name, ends in arms:
            f = d / f"{name}.json"; f.write_text(json.dumps({"parties": [{"cfg": {"_id": i}, "end": e, "win": e == "win"} for i, e in enumerate(ends)]})); run.outs.append((name, f))
        return run

    def test_paired_with_timeout_in_one_arm(self):
        r = self.mk("paired_eval", [("agent_a", ["win", "dead", "loss_winner_other", "win"]), ("agent_b", ["win", "win", "timeout", "dead"])]).result()
        self.assertEqual(r["outcomes"]["A"], {"win": 2, "loss_winner_other": 1, "dead": 1, "timeout": 0})
        self.assertEqual(r["outcomes"]["B"], {"win": 2, "loss_winner_other": 0, "dead": 1, "timeout": 1})
        self.assertIn("ATTENTION : parties COUPEES (timeout) A 0, B 1 (1 paire(s))", r["summary"]); self.assertEqual(r["paired"]["pairs_with_timeout"], 1)
        self.assertEqual(r["paired"]["n_without_timeout"], 3); self.assertEqual((r["b_only"], r["a_only"]), (1, 1)); self.assertEqual((r["paired"]["b_only_without_timeout"], r["paired"]["a_only_without_timeout"]), (1, 1))

    def test_no_timeout_no_warning_and_eval_counts(self):
        r = self.mk("paired_eval", [("agent_a", ["win", "dead"]), ("agent_b", ["win", "loss_winner_other"])]).result(); self.assertNotIn("ATTENTION", r["summary"])
        r = self.mk("eval", [("agent", ["win", "timeout", "timeout", "dead"])]).result()
        self.assertEqual(r["outcomes"], {"win": 1, "loss_winner_other": 0, "dead": 1, "timeout": 2}); self.assertIn("2 partie(s) COUPEE(S)", r["summary"])

    def test_safety_cap_6000(self):
        from distributed.coordinator import manual; from distributed.common import strategy_spec as SS
        self.assertEqual(next(f["default"] for f in manual.EVAL if f["key"] == "max_steps"), 6000); self.assertEqual(SS.BASE_PROTOCOL["max_steps"], 6000)
        d = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d, True)
        run = R.Eval({"id": "e", "kind": "paired_eval", "params": {"agent_a": "teacher", "agent_b": "random"}, "lease_id": "l_abcd1234"}, d, "py", {}, d / "l.log"); run.build()
        for st in run.steps: self.assertEqual(st[st.index("--max-steps") + 1], "6000")
        run = R.Eval({"id": "e2", "kind": "eval", "params": {"agent": "teacher", "max_steps": 300}, "lease_id": "l_abcd1234"}, d, "py", {}, d / "l.log"); run.build()
        self.assertEqual(run.steps[0].count("--max-steps"), 1); self.assertEqual(run.steps[0][run.steps[0].index("--max-steps") + 1], "300", "valeur explicite gardee")


class Misc(unittest.TestCase):
    def test_eval_scripts_default_to_cpu_others_unchanged(self):
        self.assertEqual(DM.default_for({"kind": "script", "params": {"script": "ofsi/rl2/eval_big.py"}}), "cpu")
        self.assertEqual(DM.default_for({"kind": "script", "params": {"script": "ofsi/rl2/league.py", "device": "cpu"}}), "cpu")
        for t in ({"kind": "script", "params": {"script": "ofsi/rl2/collect_v2.py"}}, {"kind": "script", "params": {"script": "ofsi/rl2/eval_big.py", "device": "auto"}},
                  {"kind": "script", "params": {"script": "ofsi/rl2/eval_big.py"}, "req": {"gpu": True}}, {"kind": "script", "params": {"script": "ofsi/rl2/eval_big.py"}, "device_mode": "gpu"},
                  {"kind": "eval", "params": {}}, {"kind": "ppo_train", "params": {}}, {"kind": "script", "params": {"script": "distributed/worker/self_update.py"}}):
            self.assertIsNone(DM.default_for(t), t)

    def test_eval_script_submitted_gets_cpu_and_legacy_tasks_unchanged(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); app = mkapp(d); self.addCleanup(app.store.close)
        r = app.planner.submit({"experiment": {"id": "x"}, "tasks": [{"id": "eb", "kind": "script", "params": {"script": "ofsi/rl2/eval_big.py", "args": ["--games", "2"]}},
                                                                    {"id": "co", "kind": "script", "params": {"script": "ofsi/rl2/collect_v2.py"}},
                                                                    {"id": "ev", "kind": "eval", "params": {"agent": "teacher"}}]})
        self.assertEqual(sorted(r["created"]), ["co", "eb", "ev"])
        dm = {t["id"]: t["device_mode"] for t in app.store.q("SELECT id, device_mode FROM tasks")}
        self.assertEqual(dm, {"eb": "cpu", "co": "", "ev": ""})

    def test_second_live_session_refused_relay_accepted(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); app = mkapp(d); self.addCleanup(app.store.close); add_worker(app, "w_a", "MSI")
        a, b, c = "a" * 16, "b" * 16, "c" * 16
        self.assertEqual(INST.seen(app, "w_a", {"session": a, "agent": "3.4"}, claim=True, now=100), "")
        self.assertEqual(INST.seen(app, "w_a", {"session": b, "prev_session": a, "agent": "3.4"}, claim=True, now=110), "", "redemarrage du MEME dossier : relais, pas un doublon")
        self.assertEqual(app.store.q1("SELECT COUNT(*) n FROM events WHERE type='duplicate_worker_session'")["n"], 0)
        r = INST.seen(app, "w_a", {"session": c, "agent": "3.3"}, claim=True, now=120)
        self.assertIn("deuxieme session vivante", r, "autre dossier, meme identite : claim refuse")
        self.assertEqual(INST.seen(app, "w_a", {"session": b}, claim=True, now=121), "", "la premiere session garde la main")
        ev = app.store.q("SELECT attention FROM events WHERE type='duplicate_worker_session'"); self.assertEqual([e["attention"] for e in ev], [1])
        self.assertEqual(INST.seen(app, "w_a", {"session": c}, claim=True, now=121 + INST.WINDOW_S + 1), "", "premiere session disparue : la seconde peut travailler")
        self.assertEqual(INST.seen(app, "w_a", {}, claim=True, now=500), "", "agent ancien sans session : jamais refuse")
        self.assertEqual(INST.meta({})["session"], "session inconnue")

    def test_worker_instance_lock_same_identity_other_folder(self):
        from distributed.worker import worker as W
        d = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d, True)
        class Stub: pass
        a, b = Stub(), Stub(); a.state = b.state = {"worker_id": "w_40f01106"}; a.cfg = b.cfg = {"coordinator": "https://x/"}
        (d / "A").mkdir(); (d / "B").mkdir(); (d / "A/worker.json").write_text("{}"); (d / "B/worker.json").write_text("{}")
        held = W.instance_locks(d / "A/worker.json", a, lock_dir=d / "locks"); self.assertIsInstance(held, list); self.assertEqual(len(held), 2)
        r = W.instance_locks(d / "B/worker.json", b, lock_dir=d / "locks"); self.assertIsInstance(r, str); self.assertIn("w_40f01106", r)
        c = Stub(); c.state = {}; c.cfg = {}
        r2 = W.instance_locks(d / "A/worker.json", c, lock_dir=d / "locks"); self.assertIn("configuration", r2)
        for f in held: f.close()
        self.assertIsInstance(W.instance_locks(d / "B/worker.json", b, lock_dir=d / "locks"), list)

    def test_applied_without_committed_raises_incident(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); app = mkapp(d); self.addCleanup(app.store.close); add_worker(app, "w_a", "MSI", online=0, last_seen=T0)
        with app.store.tx() as db: db.execute("UPDATE workers SET agent='3.1' WHERE id='w_a'")
        EA.route_report(app, {"body": {"status": "applied", "from": "3.1", "to": "3.3"}, "worker": "w_a"})
        p = app.store.kv_get("agent.pending.w_a"); self.assertEqual(p["to"], "3.3")
        self.assertEqual(EA.check_stuck(app, now=p["t"] + 300), []); self.assertEqual(EA.check_stuck(app, now=p["t"] + 601), ["w_a"])
        self.assertEqual(EA.check_stuck(app, now=p["t"] + 900), [], "une seule fois")
        e = app.store.q1("SELECT attention, data FROM events WHERE type='agent_update_stuck'"); self.assertEqual(e["attention"], 1)
        EA.route_report(app, {"body": {"status": "committed", "from": "3.1", "to": "3.3"}, "worker": "w_a"}); self.assertIsNone(app.store.kv_get("agent.pending.w_a"))


SYNTH_EVAL_BIG = '''"""eval_big SYNTHETIQUE (test d'integration du debit) : meme format de sortie, aucune partie reelle."""
import os, sys, time
n = int(sys.argv[sys.argv.index("--games") + 1]) if "--games" in sys.argv else 6
print(f"deja 0 ; a jouer {n}", flush=True)
for k in range(1, n + 1):
    time.sleep(5); print(f"[{k}/{n}] Synth 20 timeout depart 21 fin 9 rang 3 part 0.1", flush=True)
    if os.environ.get("OFSI_TEST_GPH_STAMPS"): open(os.environ["OFSI_TEST_GPH_STAMPS"], "a").write(f"{time.time()}\\n")
'''


class Integration(unittest.TestCase):
    """Coordinateur + VRAI worker (processus) + script synthetique imprimant [k/N] toutes les 5 s, a la place d'eval_big.py dans la version signee."""
    @classmethod
    def setUpClass(cls):
        os.environ["OFSI_PUBLIC_LIVE"] = "1"
        cls.c = Cluster(); repo = make_code_repo(cls.c.tmp / "repo")
        (repo / "ofsi/rl2/eval_big.py").write_text(SYNTH_EVAL_BIG); git(repo, "commit", "-qam", "eval_big synthetique"); cls.v = cls.c.release(repo)
        from distributed.tests.test_engine_links import fake_engine
        rt = cls.c.tmp / "rt"; e = fake_engine(rt); (e / "src").mkdir(exist_ok=True)
        cls.stamps = cls.c.tmp / "stamps.txt"; os.environ["OFSI_TEST_GPH_STAMPS"] = str(cls.stamps)      # heure reelle de fin de chaque partie
        cls.c.add_worker("GPH", runtime_root=str(rt))

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("OFSI_PUBLIC_LIVE", None); os.environ.pop("OFSI_TEST_GPH_STAMPS", None); cls.c.close()

    def live(self):
        with urllib.request.urlopen(self.c.url + "/api/v1/public/live", timeout=10) as r: return json.loads(r.read())

    def test_rate_visible_in_public_live_within_30s(self):
        c = self.c
        c.wait(lambda: any(w["name"] == "GPH" and w["online"] for w in c.admin.get("/api/v1/workers")), 60, what="worker en ligne")
        c.submit({"experiment": {"id": "d_live"}, "tasks": [{"id": "eb_live", "name": "eb_live", "kind": "script", "params": {"script": "ofsi/rl2/eval_big.py", "args": ["--games", "6", "--workers", "3"]},
                                                            "est_cost": 30, "unit": "seconds"}]})
        c.wait(lambda: c.task("eb_live")["status"] == "running", 120, what=lambda: c.task("eb_live"))
        self.assertEqual(c.task("eb_live")["device_mode"], "cpu", "eval script : cpu par defaut")
        c.app.public_live.per_ip = 10000; c.app.public_live.hits.clear(); self.addCleanup(setattr, c.app.public_live, "per_ip", 30)   # sondage serre du test
        t_seen = None; t0 = time.time()
        while time.time() - t0 < 90:
            p = self.live(); m = next((x for x in p["machines"] if x["name"] == "GPH"), None)
            if m and m["gph"] > 0: t_seen = time.time(); break
            time.sleep(0.5)
        self.assertIsNotNone(t_seen, "debit jamais visible\n" + json.dumps(p) + "\n" + c.logs(60)); self.assertEqual(G.whitelist_violations(p), [])
        delay = t_seen - float(self.stamps.read_text().split()[0])                    # depuis la fin REELLE de la 1re partie
        print(f"\n[mesure] debit visible dans /api/v1/public/live {delay:.1f} s apres la 1re partie terminee ; reponse : {json.dumps(p, ensure_ascii=False)}", flush=True)
        self.assertLess(delay, 30)
        self.assertEqual((m["task"], m["exp"], m["busy"], m["online"]), ("eval_big", "d_live", True, True)); self.assertEqual(m["running"], 3)
        c.wait_status("eb_live", timeout=120)
        st = c.admin.get("/api/v1/status"); w = next(x for x in st["workers"] if x["name"] == "GPH")
        self.assertEqual((w["today"], w["running"]), (6, 0), w); self.assertEqual(st["games"]["today"], 6)

    def test_public_live_404_without_env(self):
        os.environ.pop("OFSI_PUBLIC_LIVE"); self.addCleanup(os.environ.__setitem__, "OFSI_PUBLIC_LIVE", "1")
        with self.assertRaises(urllib.error.HTTPError) as cm: self.live()
        self.assertEqual(cm.exception.code, 404)

    def test_public_live_has_no_token_and_429(self):
        self.c.app.public_live.per_ip = 2; self.c.app.public_live.hits.clear(); self.addCleanup(setattr, self.c.app.public_live, "per_ip", 30)
        self.live(); self.live()
        with self.assertRaises(urllib.error.HTTPError) as cm: self.live()
        self.assertEqual(cm.exception.code, 429); self.c.app.public_live.hits.clear()


class DuplicateSessions(unittest.TestCase):
    """STR-121 : deux workers, MEME identite, deux dossiers. Meme compte : le verrou d'identite du worker arrete le second (code 3, message clair).
    Autre compte / autre PC (dossier de verrous distinct) : le coordinateur refuse le claim de la deuxieme session et leve l'incident ; chaque resultat
    accepte porte agent + session."""
    @classmethod
    def setUpClass(cls):
        cls.c = Cluster(); cls.c.release(make_code_repo(cls.c.tmp / "repo")); cls.c.add_worker("DUPA")

    @classmethod
    def tearDownClass(cls): cls.c.close()

    def test_second_session_refused_and_results_traced(self):
        c = self.c
        c.wait(lambda: any(w["name"] == "DUPA" and w["online"] for w in c.admin.get("/api/v1/workers")), 60, what="DUPA en ligne")
        a = c.workers["DUPA"]; wb = c.tmp / "w_DUPB"; (wb / "data").mkdir(parents=True)
        shutil.copy2(a["dir"] / "data" / "state.json", wb / "data" / "state.json")              # meme identite (jeton et w_...) copiee dans un AUTRE dossier
        cfg = {**a["cfg"], "work_dir": str(wb / "data"), "name": "DUPB"}; (wb / "worker.json").write_text(json.dumps(cfg)); c.workers["DUPB"] = {"dir": wb, "cfg": cfg}
        c.spawn("DUPB"); c.wait(lambda: c.workers["DUPB"]["proc"].poll() is not None, 60, what="le second worker (meme compte) doit s'arreter")
        self.assertEqual(c.workers["DUPB"]["proc"].returncode, 3); self.assertIn("meme identite", (wb / "worker.log").read_text())
        os.environ["OFSI_INSTANCE_LOCK_DIR"] = str(c.tmp / "autre_compte")
        try: c.spawn("DUPB")
        finally: os.environ.pop("OFSI_INSTANCE_LOCK_DIR", None)
        c.wait(lambda: "deuxieme session vivante" in (wb / "worker.log").read_text(errors="replace"), 60, what="claim refuse a la deuxieme session")
        c.wait(lambda: any(e["type"] == "duplicate_worker_session" for e in c.events()), 30, what="incident")
        wid = c.wid("DUPA")
        c.submit({"experiment": {"id": "dup"}, "tasks": [{"id": f"s{i}", "name": f"s{i}", "kind": "synthetic", "params": {"steps": 2 + i, "step_s": 0.1}, "est_cost": 1, "unit": "seconds",
                                                          "placement": {"workers": [wid]}} for i in range(3)]})
        c.wait_status(["s0", "s1", "s2"], timeout=120)
        sa = json.loads((a["dir"] / "data" / "session.json").read_text())["session"]
        for i in range(3):
            rows = c.admin.get(f"/api/v1/x/sessions?task=s{i}")["leases"]; res = [r["result"] for r in rows if r["result"]]
            self.assertEqual(len(res), 1, rows); self.assertEqual((res[0]["agent"], res[0]["session"]), ("3.4", sa), "resultat de la PREMIERE session, trace")
            self.assertTrue(res[0]["pid"]); self.assertTrue(res[0]["install"]); self.assertEqual(rows[0]["claim"]["session"], sa)
        self.assertIsNone(c.workers["DUPB"]["proc"].poll(), "la seconde session reste en vie, sans tache")


if __name__ == "__main__":
    unittest.main()
