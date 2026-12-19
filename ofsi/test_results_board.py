"""Tests de ofsi/results_board.py (sans pytest) : agregats sur JSON fictifs (erreurs, censure), appariement McNemar,
liste blanche (aucune traversee de chemin), lecture seule, aucun secret lu ni affiche.
Tout se passe dans un dossier temporaire ; aucun fichier du depot n'est lu ni ecrit.  Usage : python ofsi/test_results_board.py"""
import http.client, json, os, pathlib, sys, tempfile, threading
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from ofsi import results_board as rb

SENTINEL = "SENTINELLE-SECRET-7f3a9c"


def G(m, bots, d, seed, end, win=None, survit=True, **kw):
    g = {"spec": {"map": m, "bots": bots, "difficulty": d, "_seed": seed}, "end": end, "win": (end == "win") if win is None else win}
    if survit is not None: g["survit"] = survit
    g.update(kw); return g


def ref_games():
    return [G("World", 20, "Medium", f"s{i}", "win" if i < 6 else "horizon", survit=True) for i in range(10)] + \
           [G("Europe", 100, "Hard", f"t{i}", "dead", survit=False) for i in range(10)]


def cand_games():   # 1 victoire au lieu de 6 ; meurt sur World ; inchange ailleurs
    return [G("World", 20, "Medium", f"s{i}", "win" if i < 1 else "dead", survit=(i < 1)) for i in range(10)] + \
           [G("Europe", 100, "Hard", f"t{i}", "dead", survit=False) for i in range(10)]


def test_stats():
    assert rb.mcnemar_exact(0, 0) == 1.0
    assert abs(rb.mcnemar_exact(23, 3) - 8.8e-5) < 1e-5          # valeur de docs/PROOF_MATRIX.md (v5 vs v2)
    assert abs(rb.mcnemar_exact(0, 5) - 0.0625) < 1e-12
    lo, hi = rb.wilson(0, 10); assert lo == 0.0 and 0.27 < hi < 0.28
    assert rb.wilson(0, 0) is None


def test_aggregate_errors_and_censure():
    games = [G("World", 20, "Medium", "a", "win"), G("World", 20, "Medium", "b", "loss_winner_other"),
             G("World", 20, "Medium", "c", "dead", survit=False), G("World", 20, "Medium", "d", "horizon"),
             G("World", 20, "Medium", "e", "timeout"), {"spec": {"map": "World", "bots": 20, "difficulty": "Medium", "_seed": "f"}, "error": "moteur"},
             "pas un dict", G("World", 20, "Medium", "g", "bizarre")]
    a = rb.aggregate_games(games)
    assert a["parties_valides"] == 6 and a["parties_en_erreur"] == 2, a
    assert a["issues"] == {"win": 1, "loss_winner_other": 1, "dead": 1, "horizon": 1, "timeout": 1, "autre": 1}, a["issues"]
    assert a["censurees"] == 2 and a["part_censuree"] == round(2 / 6, 4)
    assert a["victoires"] == 1 and a["survie"] == 5           # la survie INCLUT horizon/timeout (censure) : affichee comme telle
    # survie absente d'une partie -> non enregistree (jamais deduite)
    b = rb.aggregate_games([G("Onion", 12, "Easy", "x", "win"), G("Onion", 12, "Easy", "y", "dead", survit=None)])
    assert b["survie"] is None and b["taux_survie"] is None and "non enregistre" in b["survie_note"]
    assert rb.aggregate_games([])["taux_victoire"] is None


def test_grouping_by_map_bots_difficulty():
    e = rb.aggregate_eval({"agent": "teacher5", "horizon": 2500, "parties": ref_games()})
    groups = {(r["carte"], r["bots"], r["difficulte"]): r for r in e["par_groupe"]}
    assert set(groups) == {("World", 20, "Medium"), ("Europe", 100, "Hard")}
    assert groups[("World", 20, "Medium")]["victoires"] == 6 and groups[("World", 20, "Medium")]["censurees"] == 4
    assert groups[("Europe", 100, "Hard")]["victoires"] == 0
    assert e["profil"] == {"obs_profile": rb.UNK, "spawnfeat": rb.UNK} and e["appariable"]
    # format eval2 (cfg au lieu de spec, sans survit)
    e2 = rb.aggregate_eval({"arm": "teacher", "parties": [{"cfg": {"map": "Onion", "bots": 12, "difficulty": "Easy", "_seed": "q"}, "end": "win", "win": True}]})
    assert e2["agent"] == "teacher" and e2["par_groupe"][0]["carte"] == "Onion" and e2["global"]["survie"] is None


def test_paired_compare_negative_and_warnings():
    R = {"agent": "teacher5", "horizon": 2500, "obs_profile": "v3", "spawnfeat": "share", "parties": ref_games()}
    C = {"agent": "x.pt", "horizon": 2500, "obs_profile": "v3", "spawnfeat": "share", "parties": cand_games()}
    c = rb.paired_compare(R, C)
    assert c["paires"] == 20 and c["avertissements"] == []
    assert c["victoire"]["ref"] == 6 and c["victoire"]["cand"] == 1 and c["victoire"]["ref_seul"] == 5 and c["victoire"]["cand_seul"] == 0
    assert c["victoire"]["p_mcnemar"] == 0.0625 and c["victoire"]["verdict"].startswith("non significatif")
    assert c["survie"]["ref"] == 10 and c["survie"]["cand"] == 1 and c["survie"]["verdict"].startswith("NEGATIF")   # 9 discordantes, p=0.0039
    C2 = dict(C, obs_profile="v2", horizon=1000, parties=cand_games()[:15])
    w = " ".join(rb.paired_compare(R, C2)["avertissements"])
    assert "PROFILS DIFFERENTS" in w and "HORIZONS DIFFERENTS" in w and "appariement partiel" in w
    R3 = {"agent": "teacher", "parties": [{"cfg": {"map": "Onion", "bots": 12, "difficulty": "Easy", "_seed": "q"}, "end": "win", "win": True}]}
    c3 = rb.paired_compare(R3, R3)
    assert c3["survie"] is None and "non verifiable" in " ".join(c3["avertissements"])


def make_tree(root):
    root = pathlib.Path(root)
    for d in ("benchmarks", "runs/r1", "runs/p1", "docs"): (root / d).mkdir(parents=True)
    w = lambda rel, obj: (root / rel).write_text(obj if isinstance(obj, str) else json.dumps(obj), encoding="utf-8")
    w("benchmarks/ref_v5.json", {"agent": "teacher5", "horizon": 2500, "obs_profile": "v3", "spawnfeat": "share", "parties": ref_games()})
    w("benchmarks/cand_bc.json", {"agent": "spawngreedy:runs/x.pt", "horizon": 2500, "obs_profile": "v3", "spawnfeat": "share", "parties": cand_games()})
    w("benchmarks/other_proto.json", {"agent": "y.pt", "horizon": 600, "parties": ref_games()})           # autre horizon : pas apparie
    w("benchmarks/rand.json", {"agent": "random", "horizon": 2500, "obs_profile": "v3", "spawnfeat": "share", "parties": cand_games()})
    w("benchmarks/broken.json", "{ pas du json")
    w("benchmarks/skills_x.json", [{"skill": "boat", "ok": True}])
    w("benchmarks/with_secret.json", {"agent": "teacher", "admin_token": SENTINEL, "parties": [G("Onion", 12, "Easy", "z", "win")]})
    w("benchmarks/live.json.partial.jsonl", json.dumps(G("Asia", 20, "Medium", "p0", "dead", survit=False)) + "\n{coupe\n" + json.dumps({"spec": {"map": "Asia"}, "error": "x"}) + "\n")
    w("benchmarks/live.json.partial.meta.json", {"agent": "z.pt", "horizon": 2500, "obs": "v3", "spawnfeat": "share"})
    w("runs/r1/metrics.jsonl", "\n".join(json.dumps({"update": i, "env_steps": 64 * i, "recent200_winrate": i / 10, "entropy": 2 - i / 10}) for i in range(5)) + "\nnot json\n")
    w("runs/p1/pretrain_report.json", {"method": "bc", "hist": [{"epoch": 0, "steps": 1, "val_bc": 3.0}, {"epoch": 1, "steps": 2, "val_bc": 2.5}]})
    w("docs/PROOF_MATRIX.md", "| § | Exigence | Statut | Preuve | Limites |\n|---|---|---|---|---|\n| 6 | Moteur | PASS | x | - |\n| 29 | RL | PARTIEL | y | z |\n"
                              "| Depasser le professeur | **NON ATTEINT** | rien |\n**Bannière honnête : VALIDATION PARTIELLE.**\n")
    w("docs/strategy_notes_state.json", {"consulte_le_utc": "2026-12-02T00:00:00Z", "notes": {"STR-001": {"statut": "differee", "a_reverifier": True}, "STR-002": {"statut": "implementee"}}})
    # fichiers qui ne doivent JAMAIS etre servis
    w(".env", f"OPEN_SI_ADMIN_TOKEN={SENTINEL}\n"); w("secret.txt", SENTINEL); w("docs/JOURNAL.md", SENTINEL); w("runs/r1/config.json", {"k": SENTINEL})
    outside = pathlib.Path(tempfile.mkdtemp()) / "outside.json"; outside.write_text(json.dumps({"agent": SENTINEL, "parties": []}))
    try: os.symlink(outside, root / "benchmarks" / "lien.json")
    except OSError: pass
    return root


def test_collect_tree():
    with tempfile.TemporaryDirectory() as t:
        d = rb.collect(make_tree(t))
        srcs = {e["source"] for e in d["evaluations"]}
        assert srcs == {"benchmarks/ref_v5.json", "benchmarks/cand_bc.json", "benchmarks/other_proto.json", "benchmarks/rand.json", "benchmarks/with_secret.json"}, srcs
        assert "benchmarks/lien.json" not in json.dumps(d)                                   # lien symbolique ignore
        types = {o["source"]: o["type"] for o in d["autres_benchmarks"]}
        assert types["benchmarks/broken.json"] == "illisible" and types["benchmarks/skills_x.json"] == "technique" and types["benchmarks/live.json.partial.meta.json"] == "meta"
        comps = d["comparaisons"]
        assert len(comps) == 2 and all(c["ref"] == "benchmarks/ref_v5.json" for c in comps), comps   # rand : candidat, jamais reference ; other_proto : autre horizon
        c = [c for c in comps if c["cand"] == "benchmarks/cand_bc.json"][0]; assert c["ref"] == "benchmarks/ref_v5.json" and c["cand"] == "benchmarks/cand_bc.json" and c["survie"]["verdict"].startswith("NEGATIF")
        (p,) = d["evaluations_partielles"]
        assert p["source"] == "benchmarks/live.json.partial.jsonl" and p["global"]["parties_valides"] == 1 and p["global"]["parties_en_erreur"] == 1
        assert p["erreur_lecture"] == "1 ligne(s) illisible(s)" and p["profil"] == {"obs_profile": "v3", "spawnfeat": "share"} and p["niveau"].startswith("PARTIEL")
        runs = {r["run"]: r for r in d["entrainements"]}
        assert runs["r1"]["n_lignes"] == 5 and runs["r1"]["series"]["recent200_winrate"] == [0, 0.1, 0.2, 0.3, 0.4] and runs["r1"]["erreur"] == "1 ligne(s) illisible(s)"
        assert runs["p1"]["series"] == {"val_bc": [3.0, 2.5]}
        pm = d["proof_matrix"]; assert pm["par_categorie"] == {"pass": 1, "partiel": 1, "negatif": 1}, pm and len(pm["bannieres"]) == 1
        assert d["notes_strategie"]["par_statut"] == {"differee": 1, "implementee": 1} and d["notes_strategie"]["a_reverifier"] == ["STR-001"]


def _get(port, path, host=None, method="GET"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.putrequest(method, path, skip_host=True); c.putheader("Host", host or f"127.0.0.1:{port}"); c.putheader("Content-Length", "0"); c.endheaders()
    r = c.getresponse(); body = r.read().decode("utf-8", "replace"); c.close(); return r.status, body


def test_server_whitelist_readonly_no_secret():
    os.environ["OPEN_SI_ADMIN_TOKEN"] = SENTINEL          # un secret present dans l'environnement ne doit jamais sortir
    with tempfile.TemporaryDirectory() as t:
        root = make_tree(t); before = sorted((p.as_posix(), p.stat().st_mtime_ns) for p in root.rglob("*"))
        srv = rb.serve(root, 0); port = srv.server_port
        assert srv.server_address[0] == "127.0.0.1"
        th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
        try:
            st, body = _get(port, "/"); assert st == 200 and "lecture seule" in body
            st, ov = _get(port, "/api/overview"); assert st == 200 and SENTINEL not in ov and json.loads(ov)["comparaisons"]
            st, b = _get(port, "/api/source?f=benchmarks/ref_v5.json"); assert st == 200 and "teacher5" in b
            st, b = _get(port, "/api/source?f=benchmarks/with_secret.json"); assert st == 200 and SENTINEL not in b and "[masque]" in b
            st, b = _get(port, "/api/source?f=docs/PROOF_MATRIX.md"); assert st == 200 and "NON ATTEINT" in b
            for bad in ("../secret.txt", "..%2Fsecret.txt", "%2e%2e/secret.txt", ".env", "docs/../.env", "benchmarks/../secret.txt", "docs/JOURNAL.md",
                        "runs/r1/config.json", str(root / "secret.txt"), "/etc/passwd", "benchmarks/lien.json", "benchmarks/./ref_v5.json", "benchmarks\\..\\secret.txt", ""):
                st, b = _get(port, "/api/source?f=" + bad); assert st == 404 and SENTINEL not in b, (bad, st)
            for bad in ("/../secret.txt", "/secret.txt", "/.env", "/benchmarks/ref_v5.json", "/docs/JOURNAL.md"):
                st, b = _get(port, bad); assert st == 404 and SENTINEL not in b, (bad, st)
            st, _ = _get(port, "/api/overview", host="evil.example:80"); assert st == 403      # DNS rebinding
            for m in ("POST", "PUT", "DELETE"):
                st, _ = _get(port, "/api/overview", method=m); assert st == 405, m
        finally:
            srv.shutdown(); srv.server_close()
        after = sorted((p.as_posix(), p.stat().st_mtime_ns) for p in root.rglob("*"))
        assert before == after, "le serveur a modifie des fichiers"
    os.environ.pop("OPEN_SI_ADMIN_TOKEN", None)


def test_source_never_reads_environment():
    src = pathlib.Path(rb.__file__).read_text(encoding="utf-8")
    for w in ("os.environ", "environ[", "getenv", "import os", "OPEN_SI_ADMIN_TOKEN", "subprocess", "urlopen", "0.0.0.0", "socket.create_connection", "write_text", "open("):
        assert w not in src, w


if __name__ == "__main__":
    fails = 0; tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try: fn(); print("PASS", name)
        except Exception as e: fails += 1; print("FAIL", name, type(e).__name__, e)
    print(f"{len(tests) - fails}/{len(tests)} PASS"); sys.exit(1 if fails else 0)
