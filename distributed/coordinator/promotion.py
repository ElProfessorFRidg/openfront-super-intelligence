"""Promotion d'un modele au rang de CHAMPION : uniquement par le coordinateur, uniquement sur preuve comparative fiable et reproductible.

Un worker ne peut PAS declarer un champion (ce champ de resultat est ignore). La promotion (`POST /api/v1/promote`, admin) n'est acceptee que si
TOUTES les conditions suivantes sont vraies pour le groupe d'evaluations appariees (`paired_eval`, meme `compare_key`) designe :
  1. tous les fragments sont TERMINES et reussis (aucun manquant), >= OFSI_PROMOTE_MIN_SHARDS fragments ;
  2. n parties appariees >= OFSI_PROMOTE_MIN_N (defaut 192 ; cf. ofsi/power.py : 96 parties n'ont que 29 % de puissance pour +10 points) ;
  3. le candidat (agent_b) gagne plus de parties discordantes que la reference (agent_a), et McNemar exact bilateral p < alpha (defaut 0,05) ;
  4. UNE SEULE version de code, et tous les fragments en CPU fp32 (`device` absent ou "cpu") : regle d'appariement du projet (fp32/bf16 divergent) ;
  5. fragments marques `role: "confirmation"` dont les graines (seed0 + cartes + difficultes) n'ont JAMAIS servi a une evaluation de SELECTION
     (protection contre la malediction du vainqueur, mesuree dans ce projet : 46/96 -> 36/96 en confirmation) ;
  6. la reference (agent_a) est le champion COURANT (s'il existe) : on ne promeut pas contre une reference perimee ;
  7. le checkpoint candidat est present sur le coordinateur (SHA-256 verifie a l'envoi).
Tout refus est journalise avec ses raisons ; toute promotion epingle le checkpoint (jamais supprime par le ramasse-miettes) et est publiee sur GitHub."""
import json, os, time
from .store import J, L

MIN_N = int(os.environ.get("OFSI_PROMOTE_MIN_N", "192"))
MIN_SHARDS = int(os.environ.get("OFSI_PROMOTE_MIN_SHARDS", "2"))


def _sha(agent):
    return agent.get("sha", "") if isinstance(agent, dict) else str(agent)


def seed_key(p):
    return f"{p.get('seed0')}|{p.get('maps')}|{p.get('difficulties')}|{p.get('per')}|{p.get('bots')}|{p.get('only')}"


def evaluate_promotion(app, experiment, compare_key, alpha=0.05):
    """Retourne (accepte, details). Ne modifie rien."""
    s = app.store; reasons = []
    rows = [r for r in app.tasks({"experiment": [experiment], "limit": ["100000"]}) if r["kind"] == "paired_eval" and (r["params"].get("compare_key") or "") == compare_key]
    if not rows: return False, {"reasons": [f"aucune évaluation appariée '{compare_key}' dans {experiment}"]}
    agg = app.aggregate(experiment).get(compare_key) or {}
    not_done = [r["id"] for r in rows if r["status"] != "succeeded"]
    if not_done: reasons.append(f"fragments non terminés : {not_done[:10]}")
    if len(rows) < MIN_SHARDS: reasons.append(f"{len(rows)} {'fragment' if len(rows) == 1 else 'fragments'} < {MIN_SHARDS} requis")
    if agg.get("n", 0) < MIN_N: reasons.append(f"n = {agg.get('n', 0)} parties appariées < {MIN_N} requises (puissance insuffisante)")
    b, c = agg.get("b_only", 0), agg.get("a_only", 0)
    if b <= c: reasons.append(f"le candidat ne gagne pas plus de paires discordantes ({b} contre {c})")
    if agg.get("p_mcnemar_exact", 1.0) >= alpha: reasons.append(f"McNemar exact p = {agg.get('p_mcnemar_exact', 1.0):.4g} >= alpha {alpha}")
    if len(agg.get("versions", [])) != 1: reasons.append(f"versions de code multiples ou inconnues : {agg.get('versions')}")
    if any((r["params"].get("device") or "cpu") != "cpu" for r in rows): reasons.append("au moins un fragment hors CPU fp32 : appariement non reproductible")
    # device_mode explicite : seul `cpu` garantit le fp32 ; et le peripherique REELLEMENT vu (rapporte par le worker) doit etre le CPU.
    # (taches historiques sans device_mode : regle inchangee ci-dessus)
    if any(r.get("device_mode") and (r["device_mode"] != "cpu" or str(r.get("device_used") or "cpu").startswith("cuda")) for r in rows):
        reasons.append("au moins un fragment à device_mode autre que cpu, ou exécuté sur GPU : appariement fp32 non garanti")
    cand = {_sha(r["params"].get("agent_b") if not (isinstance(r["params"].get("agent_b"), dict) and r["params"]["agent_b"].get("from_task")) else
                 {"sha": s.q1("SELECT checkpoint_sha FROM tasks WHERE id=?", (r["params"]["agent_b"]["from_task"],))["checkpoint_sha"]}) for r in rows}
    ref = {_sha(r["params"].get("agent_a")) for r in rows}
    if len(cand) != 1 or "" in cand: reasons.append(f"candidat non unique ou inconnu : {sorted(cand)}")
    if len(ref) != 1: reasons.append(f"référence non unique : {sorted(ref)}")
    cand_sha = next(iter(cand)) if len(cand) == 1 else ""
    if cand_sha and not s.q1("SELECT 1 FROM artifacts WHERE sha=?", (cand_sha,)): reasons.append("checkpoint candidat absent du coordinateur")
    champ = s.q1("SELECT sha FROM champions ORDER BY id DESC LIMIT 1")
    if champ and ref != {champ["sha"]}: reasons.append(f"la référence {sorted(ref)} n'est pas le champion courant {champ['sha'][:12]}")
    if any(r["params"].get("role") != "confirmation" for r in rows): reasons.append("fragments non marqués role=confirmation (parties de confirmation inédites exigées)")
    conf_keys = {seed_key(r["params"]) for r in rows}
    used = [t for t in s.q("SELECT id, params FROM tasks WHERE kind IN ('eval','paired_eval')")
            if L(t["params"], {}).get("role") != "confirmation" and seed_key(L(t["params"], {})) in conf_keys]
    if used: reasons.append(f"graines de confirmation déjà utilisées en sélection par {[t['id'] for t in used][:5]}")
    details = {"experiment": experiment, "compare_key": compare_key, "alpha": alpha, "min_n": MIN_N, "aggregate": agg, "candidate_sha": cand_sha,
               "reference": sorted(ref), "shards": [r["id"] for r in rows], "reasons": reasons}
    return not reasons, details


def promote(app, experiment, compare_key, alpha=0.05, why=""):
    ok, d = evaluate_promotion(app, experiment, compare_key, alpha)
    s = app.store
    with s.tx() as db:
        if not ok:
            s.event(db, "promotion_refused", "warning", experiment=experiment, attention=True, compare_key=compare_key, reasons=d["reasons"])
            return {"promoted": False, **d}
        db.execute("INSERT INTO champions(t, sha, experiment, compare_key, evidence, why) VALUES(?,?,?,?,?,?)",
                   (time.time(), d["candidate_sha"], experiment, compare_key, J(d), why))
        db.execute("UPDATE artifacts SET pinned=1 WHERE sha=?", (d["candidate_sha"],))
        s.event(db, "new_champion", "success", experiment=experiment, attention=True, sha=d["candidate_sha"], compare_key=compare_key,
                n=d["aggregate"].get("n"), p=d["aggregate"].get("p_mcnemar_exact"), b_only=d["aggregate"].get("b_only"), a_only=d["aggregate"].get("a_only"))
        s.enqueue_publish(db, f"champions/{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}_{d['candidate_sha'][:12]}.json", {**d, "why": why})
    return {"promoted": True, **d}
