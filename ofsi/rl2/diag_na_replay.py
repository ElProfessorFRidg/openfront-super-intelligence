"""Rejeu DIAGNOSTIQUE NorthAmerica (STR-087) : petit echantillon stratifie (<= 6 graines sel78), memes graines / drapeaux / horizon que sel78, traces detaillees.
RETROSPECTIF : les graines 78 M ont deja servi (verdict H5) ; ce rejeu ne sert qu'au diagnostic, jamais a selectionner ni entrainer quoi que ce soit.

Conditions (une intervention a la fois, tout le reste identique : graine moteur, graine de decodage, drapeaux, horizon) :
  natif:<agent>              : rejeu a l'identique (controle de determinisme contre le JSON sel78 + traces de decisions) ;
  force:<agent>@<graine_src> : l'agent joue normalement MAIS son ordre SPAWN est remplace par la tuile d'apparition ACCEPTEE de l'agent <graine_src>
                               (`integrite.spawn_acceptee.tile` dans sel78) sur la MEME graine (memes 64 candidats : Session les tire avec random.Random(graine)).
                               L'agent de base est appele normalement (meme consommation d'aleatoire) ; seul le pointeur SPAWN change.
Agents : v5 = "teacher5", it3 = "spawngreedy:runs/_snap/spawn_it3_last.pt", it2b = "spawngreedy:runs/_snap/spawn_it2b_last.pt".
Usage (basse priorite, <= 2 travailleurs, PPO non perturbe) :
  PATH=$PWD/tools/node24/node_modules/.bin:$PATH nice -n 15 env PYTHONPATH=. python ofsi/rl2/diag_na_replay.py --seeds bg78000137,... --workers 2 --trace 500"""
import os, sys, json, pathlib, argparse, time
for _k, _v in {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share", "OFSI_NAVAL_TRACK": "1"}.items(): os.environ.setdefault(_k, _v)      # profil sel78 (+ suivi naval en lecture seule, test_obs_v4)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
ROOT = pathlib.Path(__file__).resolve().parents[2]
AGENTS = {"v5": "teacher5", "it3": "spawngreedy:runs/_snap/spawn_it3_last.pt", "it2b": "spawngreedy:runs/_snap/spawn_it2b_last.pt"}
COMPARE = ("end", "win", "survit", "tick", "steps", "tuiles_hist", "tuiles_finales", "rang", "part_territoire")


def snapshot_row(i, st):
    """Ligne de SUIVI en lecture seule (aucun appel moteur, aucun aleatoire) : moi, meneur global (max des joueurs listes et du resume des non listes),
    seuil de victoire REEL (state.win : terre hors retombees, seuil en dixiemes de %), pression (attaques entrantes), voisins frontaliers."""
    me = st.get("self") or {}; pl = st.get("players") or []; sm = st.get("othersSummary") or {}; win = st.get("win") or {}
    vis = sorted(pl, key=lambda p: -p.get("tiles", 0)); top = vis[0] if vis else None; hid_max = sm.get("maxTiles", 0) or 0
    lead_tiles = max([top["tiles"] if top else 0, hid_max]); mine = me.get("tiles", 0)
    inc = [a for a in st.get("incomingAttacks", []) if not a.get("retreating")]; bord = [p for p in pl if p.get("border")]
    land = win.get("landTiles") or 0
    return {"i": i, "tick": st.get("tick"), "tuiles": mine, "troupes": me.get("troops"), "max_troupes": me.get("maxTroops"), "or": me.get("gold"), "vivants_autres": st.get("nOthersAlive"),
            "meneur_tuiles": lead_tiles, "meneur_type": (str(top.get("type")) if top and top["tiles"] >= hid_max else "NON_LISTE"), "meneur_troupes": (top.get("troops") if top and top["tiles"] >= hid_max else sm.get("maxTroops")),
            "second_tuiles": (vis[1]["tiles"] if len(vis) > 1 else None), "plus_gros_que_moi_listes": sum(1 for p in pl if p.get("tiles", 0) > mine) + (1 if hid_max > mine else 0),
            "seuil_dixiemes": win.get("thresholdTenths"), "terre_hors_retombees": land, "ma_part_pm": (1000 * mine / land) if land else None, "part_meneur_pm": (1000 * lead_tiles / land) if land else None,
            "inc_n": len(inc), "inc_troupes": sum(a.get("troops", 0) for a in inc), "out_n": len(st.get("outgoingAttacks", [])), "voisins_n": len(bord),
            "voisins_troupes": sum(p.get("troops", 0) for p in bord), "voisins_nations": sum(1 for p in bord if str(p.get("type")).upper() == "NATION"), "allies_n": len(me.get("allies") or [])}


class ForcedSpawn:
    """Enveloppe d'agent : remplace le pointeur du PREMIER ordre SPAWN emis en phase d'apparition par celui de la tuile `tile` (doit figurer dans cands["spawn"]) ;
    tile=None : aucune modification (rejeu natif). Tous les autres ordres, et l'appel a l'agent de base, sont inchanges. Journal de suivi en lecture seule
    toutes les `every` decisions (snapshot_row). Les attributs inconnus sont delegues a l'agent de base (t.proposed, etc.)."""
    def __init__(self, base, tile, S, every=5, census=None, census_every=25):
        self.b, self.tile, self.S, self.applied, self.missing = base, (None if tile is None else int(tile)), S, False, False
        self.every, self.i, self.suivi = every, 0, []
        self.census, self.census_every = census, census_every       # census() -> dict (commande daemon « census », LECTURE SEULE : unites de TOUS les joueurs par type, MIRV lances, tuiles irradiees)

    def act(self, obs, st, costs, cands):
        acts = self.b.act(obs, st, costs, cands)
        if not st.get("spawnPhase") and "self" in st:
            if self.i % self.every == 0:
                row = snapshot_row(self.i, st)
                if self.census is not None and self.i % self.census_every == 0:
                    try: c = self.census(); row["recensement"] = {"unites": c.get("units"), "mirv_lances": c.get("mirvs"), "irradiees": c.get("fallout"), "vivants": c.get("alive")}
                    except Exception as e: row["recensement"] = {"erreur": type(e).__name__}
                self.suivi.append(row)
            self.i += 1
        if self.tile is None or not st.get("spawnPhase") or self.applied: return acts
        sp = cands.get("spawn") or []; idx = [i for i, c in enumerate(sp) if len(c) > 3 and int(c[3]) == self.tile]
        if not idx: self.missing = True; return acts
        out = []
        for a in acts:
            if not self.applied and a[0] == self.S.T["SPAWN"]: out.append((a[0], self.S.OFF["spawn"][0] + idx[0], a[2])); self.applied = True
            else: out.append(a)
        return out

    def __getattr__(self, k): return getattr(self.b, k)


def _job(job):
    """Execute une partie dans le processus travailleur (monkeypatch LOCAL au processus de league.make_agent / league.TeacherAgent pour l'apparition forcee)."""
    spec, cond, agent, tile, horizon, n_trace = job
    from ofsi.rl2 import eval_big as EB, league as L, space as S, env2 as E2
    holder = {}
    S0 = E2.Session
    class CapSession(S0):                                      # capture de la Session creee par eval_big.play (aucun changement de comportement)
        def __init__(self, *a, **kw): super().__init__(*a, **kw); holder["sess"] = self
    E2.Session = CapSession
    census = lambda: holder["sess"].e.call("census", fallout=True)
    mk0, TA0 = L.make_agent, L.TeacherAgent                    # enveloppe TOUJOURS posee (natif : tile=None -> journal de suivi seul, ordres inchanges)
    def mk(spec_, **kw): a = ForcedSpawn(mk0(spec_, **kw), tile, S, census=census); holder["w"] = a; return a
    def TA(*a, **kw): w = ForcedSpawn(TA0(*a, **kw), tile, S, census=census); holder["w"] = w; return w
    L.make_agent, L.TeacherAgent = mk, TA
    t0 = time.time(); r = EB.play((spec, agent, horizon, {"trace_decisions": n_trace}))
    w = holder.get("w"); r["_diag"] = {"condition": cond, "force_tile": tile, "force_applique": (w.applied if (w and tile is not None) else None), "force_absente": (w.missing if w else None), "secondes_mur": round(time.time() - t0, 1)}
    r["_suivi"] = w.suivi if w else None
    return r


def load_sel78():
    P = {}
    for ag in AGENTS:
        d = json.loads((ROOT / f"benchmarks/sel78_{ag}_n270.json").read_text()); P[ag] = {p["spec"]["_seed"]: p for p in d["parties"]}
        if d["agent"] != AGENTS[ag]: raise SystemExit(f"agent inattendu {d['agent']}")
    return P


def plan(seeds, P, conds):
    jobs = []
    for c in conds:
        for s in seeds:
            kind, rest = c.split(":", 1)
            if kind == "natif": ag, tile = rest, None
            else: ag, src = rest.split("@"); tile = P[src][s]["integrite"]["spawn_acceptee"]["tile"]
            jobs.append((P["v5"][s]["spec"], c, AGENTS[ag], tile))
    return jobs


def compare_native(r, ref):
    """Champs de r identiques au JSON sel78 de reference ? (controle de determinisme)."""
    return {k: (r.get(k) == ref.get(k)) for k in COMPARE}


def frac_stats(trace_rows, upto=None):
    """Fractions de troupes envoyees par type (traces de decisions : fraction decodee) et troupes de l'intent ; medianes et q90."""
    import statistics as st
    fr, tr = {}, {}
    for d in trace_rows:
        if upto is not None and d["decision"] >= upto: continue
        for a in d["actions"]:
            if a.get("statut") != "execute": continue
            if a.get("fraction") is not None: fr.setdefault(a["type"], []).append(a["fraction"])
            it = a.get("intent") or {}
            if isinstance(it.get("troops"), (int, float)): tr.setdefault(a["type"], []).append(it["troops"])
    q = lambda v, p: sorted(v)[min(len(v) - 1, int(p * len(v)))]
    return {t: {"n": len(v), "frac_med": st.median(v), "frac_q90": q(v, 0.9), "troupes_med": (st.median(tr[t]) if tr.get(t) else None)} for t, v in fr.items()}


def mirv_events(sv):
    """Evenements MIRV vus par le recensement global (lecture seule) : pour chaque hausse du compteur `mirv_lances` entre deux recensements consecutifs,
    variation de MES tuiles et des tuiles irradiees de la carte, et ma part / celle du meneur juste avant. ASSOCIATION temporelle, la cible n'est pas journalisee."""
    rows = [r for r in sv if isinstance(r.get("recensement"), dict) and "mirv_lances" in r["recensement"]]; out = []
    for a, b in zip(rows, rows[1:]):
        ma, mb = a["recensement"].get("mirv_lances") or 0, b["recensement"].get("mirv_lances") or 0
        if mb > ma:
            out.append({"decision": b["i"], "tick": b["tick"], "n": mb - ma, "mes_tuiles_avant": a["tuiles"], "mes_tuiles_apres": b["tuiles"], "delta_irradiees": (b["recensement"].get("irradiees") or 0) - (a["recensement"].get("irradiees") or 0),
                        "ma_part_pm_avant": a.get("ma_part_pm"), "part_meneur_pm_avant": a.get("part_meneur_pm"), "j_etais_le_plus_gros": a.get("plus_gros_que_moi_listes") == 0})
    return out


def suivi_stats(sv):
    """Course au meneur (journal de suivi) : premiere decision ou je suis le plus gros, duree en tete, rapport max mes tuiles / meneur, etat final."""
    if not sv: return None
    first1 = next((r["i"] for r in sv if r["plus_gros_que_moi_listes"] == 0 and r["tuiles"] > 0), None); n1 = sum(1 for r in sv if r["plus_gros_que_moi_listes"] == 0 and r["tuiles"] > 0)
    ratio = [r["tuiles"] / max(1, r["meneur_tuiles"]) for r in sv]
    last = sv[-1]; res = lambda r: (r["troupes"] or 0) / max(1, r["max_troupes"] or 1)
    early = [r for r in sv if r["i"] < 200]
    return {"mirv": mirv_events(sv),"n_points": len(sv), "premiere_decision_en_tete": first1, "points_en_tete": n1, "rapport_max_moi_sur_meneur": max(ratio), "rapport_final": ratio[-1],
            "derniere": {k: last[k] for k in ("i", "tick", "tuiles", "meneur_tuiles", "meneur_type", "ma_part_pm", "part_meneur_pm", "seuil_dixiemes", "vivants_autres")},
            "reserve_med_<200": (sorted(res(r) for r in early)[len(early) // 2] if early else None), "pression_inc_sur_troupes_max_<200": (max((r["inc_troupes"] / max(1, r["troupes"] or 1)) for r in early) if early else None),
            "voisins_nations_med_<200": (sorted(r["voisins_nations"] for r in early)[len(early) // 2] if early else None)}


def analyse(out):
    """Resume des rejeux : issue par condition et graine, reproduction du JSON sel78 (natifs), trajectoires, fractions, course au meneur."""
    res = [json.loads(l) for l in (out / "resultats.jsonl").read_text().splitlines()]; A = {}
    for r in res:
        s = r["spec"]["_seed"]; c = r["_diag"]["condition"]; tag = c.replace(":", "_").replace("@", "_at_")
        tf = out / f"trace_{tag}_{s}.jsonl"; sf = out / f"suivi_{tag}_{s}.json"
        tr = [json.loads(l) for l in tf.read_text().splitlines()] if tf.exists() else []; sv = json.loads(sf.read_text()) if sf.exists() else None
        h = r.get("tuiles_hist") or []
        A.setdefault(s, {})[c] = {"bots": r["spec"]["bots"], "end": r.get("end"), "win": r.get("win"), "survit": r.get("survit"), "tick": r.get("tick"), "rang": r.get("rang"), "part": r.get("part_territoire"),
                                  "spawn": r.get("spawn"), "force": r["_diag"], "tuiles_d50_100_200_400": [h[k] if k < len(h) else (0 if r.get("end") == "dead" else None) for k in (1, 3, 7, 15)],
                                  "fractions_<500": frac_stats(tr), "suivi": suivi_stats(sv), "erreur": r.get("error")}
    (out / "analyse_rejeu.json").write_text(json.dumps(A, indent=1, default=str))
    return A


def main(argv=None):
    if argv is None and "--analyse" in sys.argv:
        i = sys.argv.index("--analyse"); d = ROOT / (sys.argv[i + 1] if len(sys.argv) > i + 1 else "reports/diag_northamerica/replay")
        A = analyse(d); print(json.dumps({s: {c: {k: v[k] for k in ("end", "tick", "rang", "part", "tuiles_d50_100_200_400")} for c, v in d_.items()} for s, d_ in A.items()}, indent=1)); return
    ap = argparse.ArgumentParser(); ap.add_argument("--seeds", required=True); ap.add_argument("--conds", default="force:it3@v5,force:v5@it3,natif:it3,natif:v5")
    ap.add_argument("--workers", type=int, default=2); ap.add_argument("--trace", type=int, default=500); ap.add_argument("--horizon", type=int, default=2500)
    ap.add_argument("--out", default="reports/diag_northamerica/replay"); a = ap.parse_args(argv)
    if a.workers > 2: raise SystemExit("au plus 2 travailleurs (PPO en cours)")
    out = ROOT / a.out; out.mkdir(parents=True, exist_ok=True); res_f = out / "resultats.jsonl"
    P = load_sel78(); seeds = a.seeds.split(","); jobs = plan(seeds, P, a.conds.split(","))
    done = set()
    if res_f.exists():
        for l in res_f.read_text().splitlines():
            r = json.loads(l); done.add((r["spec"]["_seed"], r["_diag"]["condition"]))
    todo = [(sp, c, ag, t, a.horizon, a.trace) for sp, c, ag, t in jobs if (sp["_seed"], c) not in done]
    print(f"{len(jobs)} parties prevues, {len(todo)} a jouer", flush=True)
    import multiprocessing as mp
    with mp.Pool(a.workers, maxtasksperchild=1) as pool:
        for r in pool.imap_unordered(_job, todo, chunksize=1):
            tr = r.pop("_trace_decisions", None); s = r["spec"]["_seed"]; c = r["_diag"]["condition"]; sv = r.pop("_suivi", None)
            if sv is not None: (out / f"suivi_{c.replace(':', '_').replace('@', '_at_')}_{s}.json").write_text(json.dumps(sv))
            if tr is not None:
                with (out / f"trace_{c.replace(':', '_').replace('@', '_at_')}_{s}.jsonl").open("w") as fh:
                    for d in tr: fh.write(json.dumps(d) + "\n")
            if c.startswith("natif:"):
                ag = c.split(":")[1]; r["_diag"]["reproduit_sel78"] = compare_native(r, P[ag][s])
            with res_f.open("a") as fh: fh.write(json.dumps(r) + "\n")
            print(s, c, r.get("end", r.get("error", "")[:200]), "tick", r.get("tick"), "rang", r.get("rang"), "part", round(r.get("part_territoire", 0) or 0, 3), r["_diag"], flush=True)


if __name__ == "__main__":
    main()
