"""Comparaison APPARIEE de deux sorties eval_big.py (memes specs) : survie, victoires, part de territoire ; McNemar exact bilateral. Usage : compare_big.py REF.json CAND.json [--allow-profile-mismatch]
Garde d'integrite : REFUS (code 5) si les profils (`obs_profile`, `spawnfeat`) des deux JSON different ; un ancien JSON sans `spawnfeat` est traite comme `legacy`. `--allow-profile-mismatch` force la comparaison
(a reserver aux comparaisons VOULUES entre profils, ex. bras hybride share vs dagger3 legacy) ; les autres differences d'identite (fractions, horizon, code, moteur) sont signalees sans refus.
Option ADDITIVE `--mde G` (gain absolu minimal d'interet, fraction : 0.10 = 10 points ; STR-062/070, docs/PROTOCOLE_COMPARAISON.md) : ajoute, apres chaque ligne McNemar, la puissance
CONDITIONNELLE au nombre observe de paires discordantes (ofsi/rl2/power.py) et l'avertissement « NON CONCLUANT : puissance insuffisante » si elle est < --mde-power.
Sans --mde, la sortie et le comportement sont strictement inchanges ; avec --mde, le test et la p-value ne changent pas."""
import sys, json, argparse
from math import comb


def mc(b, c):
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n)


def load(f): return {json.dumps(p["spec"], sort_keys=True): p for p in json.load(open(f))["parties"]}


def profile(d):
    """Profil d'evaluation d'un rapport eval_big : obs_profile (sinon celui des parties, sinon « inconnu ») et spawnfeat (absent = « legacy », defaut historique de space.py)."""
    obs = d.get("obs_profile") or next((p.get("obs_profile") for p in d.get("parties", []) if isinstance(p, dict) and p.get("obs_profile")), None) or "inconnu"
    return {"obs_profile": obs, "spawnfeat": d.get("spawnfeat") or "legacy"}


def identity_warnings(dr, dc):
    """Differences d'identite NON bloquantes (signalees) : fractions, horizon, code, moteur/adaptateur, mode compact."""
    w = []
    for k in ("fracs", "horizon"):
        if dr.get(k) != dc.get(k): w.append(f"{k} : ref {dr.get(k)!r} / cand {dc.get(k)!r}")
    for k in ("git_head", "engine_commit", "adapter_sha256"):
        a, b = (dr.get("code") or {}).get(k), (dc.get("code") or {}).get(k)
        if a != b: w.append(f"code.{k} : ref {a!r} / cand {b!r}" + (" (absent d'un ancien JSON)" if a is None or b is None else ""))
    for k in ("n_players", "agg", "env_ofsi", "perf"):
        a, b = (dr.get("profil") or {}).get(k), (dc.get("profil") or {}).get(k)
        if a is not None and b is not None and a != b: w.append(f"profil.{k} : ref {a!r} / cand {b!r}")
    cp = lambda d: sorted({bool(p["spec"].get("compact")) for p in d.get("parties", []) if isinstance(p, dict) and "spec" in p})
    if cp(dr) != cp(dc): w.append(f"compact : ref {cp(dr)} / cand {cp(dc)}")
    return w


def check_profiles(dr, dc, allow=False):
    """Retourne la liste des differences de profil ; leve SystemExit(5) si elles existent et que allow est faux."""
    pr, pc = profile(dr), profile(dc); diff = [k for k in pr if pr[k] != pc[k]]
    if diff:
        msg = "PROFILS DIFFERENTS : " + ", ".join(f"{k} ref={pr[k]!r} cand={pc[k]!r}" for k in diff)
        if not allow:
            print("COMPARAISON REFUSEE — " + msg + " ; les deux evaluations n'utilisent pas le meme contrat d'observation. Relancer avec --allow-profile-mismatch si la comparaison entre profils est VOULUE.", flush=True)
            raise SystemExit(5)
        print("ATTENTION (forcee par --allow-profile-mismatch) — " + msg, flush=True)
    return diff


def check_horizon(dr, dc, allow=False):
    """STR-073 : victoire/survie dependent de l'HORIZON (censure) ; deux evaluations a horizons differents ne sont pas comparables. REFUS (code 6) sauf --allow-horizon-mismatch (comparaison etiquetee NON COMPARABLE)."""
    hr, hc = dr.get("horizon"), dc.get("horizon")
    if hr is None or hc is None or hr == hc: return None
    msg = f"HORIZONS DIFFERENTS : ref={hr} cand={hc}"
    if not allow:
        print("COMPARAISON REFUSEE — " + msg + " ; victoires et survie dependent de l'horizon (censure). Comparer des evaluations de MEME horizon, ou relancer avec --allow-horizon-mismatch (resultat a etiqueter NON COMPARABLE).", flush=True)
        raise SystemExit(6)
    print("ATTENTION NON COMPARABLE (force par --allow-horizon-mismatch) — " + msg, flush=True)
    return msg


def check_errors(R, C, ids, allow=False):
    """Lignes `error` d'eval_big (partie en echec technique : pas de `survit`/`win`) : auparavant KeyError: 'survit' (PROOF_MATRIX R9). Le protocole exige de resoudre les crashs AVANT
    comparaison : REFUS (code 8) avec la liste des parties en erreur ; `--allow-errors` exclut la PAIRE entiere des deux cotes (jamais une moitie de paire) et l'affiche. Sans erreur : sortie inchangee."""
    bad = [i for i in ids if "error" in R[i] or "error" in C[i]]
    if not bad: return ids
    side = lambda i: "+".join(n for n, D in (("ref", R), ("cand", C)) if "error" in D[i])
    lst = "; ".join(f"{json.loads(i).get('_seed', '?')} ({side(i)})" for i in bad[:10]) + (" ..." if len(bad) > 10 else "")
    if not allow:
        print(f"COMPARAISON REFUSEE — {len(bad)} paire(s) contiennent une partie en ERREUR technique : {lst} ; rejouer ces parties (eval_resume les rejoue) ou relancer avec --allow-errors (paires exclues des deux cotes, a declarer).", flush=True)
        raise SystemExit(8)
    print(f"ATTENTION (forcee par --allow-errors) — {len(bad)} paire(s) EXCLUES des deux cotes pour erreur technique : {lst}", flush=True)
    return [i for i in ids if i not in set(bad)]


def mde_line(b, c, n, mde, alpha=0.05, target=0.8):
    """Ligne de diagnostic de puissance (--mde) ; import paresseux : le chemin sans --mde n'importe rien de plus."""
    import pathlib
    if str(pathlib.Path(__file__).resolve().parents[2]) not in sys.path: sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
    from ofsi.rl2.power import mde_check
    m = mde_check(b, c, n, mde, alpha, target)
    s = (f"puissance (gain minimal +{100 * mde:.1f} pts, alpha {alpha}) conditionnelle a D={m['D']} paires discordantes : {m['puissance_conditionnelle']:.2f}"
         f" ; requis ~{m['D_requis']} discordantes, soit ~{m['n_requis_stable']} paires a discordance {m['discordance_hyp']:.2f}")
    if m["insuffisante"]: s += " ; NON CONCLUANT : puissance insuffisante" + (" (non significatif = incertain, PAS une egalite)" if m["p"] > alpha else " (significatif malgre une puissance faible : effet probablement surestime, a confirmer)")
    return s


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("ref"); ap.add_argument("cand"); ap.add_argument("--allow-profile-mismatch", action="store_true"); ap.add_argument("--allow-horizon-mismatch", action="store_true", help="force une comparaison a horizons differents (a etiqueter NON COMPARABLE)")
    ap.add_argument("--mde", type=float, default=None, help="gain absolu minimal d'interet (fraction, 0 < G <= 1) : signale une puissance insuffisante (additif, sans effet sur le test)")
    ap.add_argument("--mde-power", type=float, default=0.8); ap.add_argument("--mde-alpha", type=float, default=0.05)
    ap.add_argument("--allow-errors", action="store_true", help="exclure des DEUX cotes les paires dont une partie est en erreur technique (sinon REFUS code 8)")
    ap.add_argument("--decision-rules", default=None, metavar="HYP", help="ADDITIF (STR-078) : ajoute APRES la sortie habituelle le verdict pre-enregistre de l'hypothese HYP "
                    "(it2_vs_v5, it2b_vs_v5, it2_vs_e08, it2b_vs_e08, it2_vs_it2b ; docs/PREREGISTRATION_IT2.md) via ofsi/rl2/decision_rules.py ; code 7 si REFUS")
    ap.add_argument("--look", type=int, default=1, help="avec --decision-rules : numero du regard (1, 2, 3 = 108, 216, 324 paires)")
    ap.add_argument("--dr-ref-more", nargs="*", default=[], help="avec --decision-rules : blocs supplementaires du bras REF (76 M, 77 M)")
    ap.add_argument("--dr-cand-more", nargs="*", default=[], help="avec --decision-rules : blocs supplementaires du bras CAND")
    a = ap.parse_args(argv)
    if a.mde is not None and not 0 < a.mde <= 1: ap.error("--mde est une FRACTION dans ]0, 1] (0.10 = 10 points)")
    if a.decision_rules is None: return _compare(a)
    rc = 0
    try: _compare(a)
    finally: rc = decision_block(a)
    if rc: raise SystemExit(rc)


def decision_block(a):
    """Verdict pre-enregistre (decision_rules.verdict) imprime APRES la sortie habituelle ; import paresseux ; retourne 7 si REFUS, 0 sinon."""
    import pathlib
    if str(pathlib.Path(__file__).resolve().parents[2]) not in sys.path: sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
    from ofsi.rl2 import decision_rules as DR
    try: _, res = DR.verdict([a.ref] + list(a.dr_ref_more), [a.cand] + list(a.dr_cand_more), a.look, a.decision_rules)
    except DR.Refus as e:
        print(f"REGLES DE DECISION : REFUS : {e}", flush=True); return DR.Refus.code
    h = next(x for x in DR.PREREG["hypotheses"] if a.decision_rules in (x["id"], x["nom"]))
    res = dict(res, hypotheses=[x for x in res["hypotheses"] if x["id"] == h["id"]])
    print(DR.format_report(res), flush=True); return 0


def _compare(a):
    dr, dc = json.load(open(a.ref)), json.load(open(a.cand)); check_profiles(dr, dc, a.allow_profile_mismatch); check_horizon(dr, dc, a.allow_horizon_mismatch)
    for w in identity_warnings(dr, dc): print("identite differente (non bloquant) : " + w)
    R, C = load(a.ref), load(a.cand); ids = sorted(set(R) & set(C))
    if len(ids) != len(R) or len(ids) != len(C): print(f"identite differente (non bloquant) : parties non appariees ignorees : ref {len(R) - len(ids)}, cand {len(C) - len(ids)} (specs differentes ou parties manquantes)")
    ids = check_errors(R, C, ids, getattr(a, "allow_errors", False))
    if not ids: print("0 parties appariees : aucune comparaison possible"); raise SystemExit(9)
    print(f"{len(ids)} parties appariees")
    for key, lab in (("survit", "survie"), ("win", "victoire")):
        cand = sum(1 for i in ids if C[i][key] and not R[i][key]); ref = sum(1 for i in ids if R[i][key] and not C[i][key])
        print(f"{lab}: ref {sum(R[i][key] for i in ids)}/{len(ids)}  cand {sum(C[i][key] for i in ids)}/{len(ids)}  cand-seul {cand} ref-seul {ref}  McNemar p={mc(cand, ref):.4f}")
        if a.mde is not None: print("  " + mde_line(cand, ref, len(ids), a.mde, a.mde_alpha, a.mde_power))
    import collections
    for nm, D in (("ref", R), ("cand", C)):
        c = collections.Counter(D[i]["end"] for i in ids); t = collections.defaultdict(list)
        for i in ids: t[D[i]["end"]].append(D[i]["tick"])
        print(f"issues {nm}: " + ", ".join(f"{k} {v} (tick moyen {sum(t[k]) / len(t[k]):.0f})" for k, v in sorted(c.items())) + "  [horizon = CENSURE ; loss_winner_other = joueur vivant mais un autre gagne ; survie inclut loss_winner_other]")
    d = [C[i]["part_territoire"] - R[i]["part_territoire"] for i in ids]; print(f"part de territoire cand-ref moyenne {sum(d)/len(d):+.4f}")


if __name__ == "__main__":
    main()
