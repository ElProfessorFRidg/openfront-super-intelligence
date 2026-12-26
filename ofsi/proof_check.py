"""STR-083 §D : statut PAR SOUS-EXIGENCE et preuve PAR AFFIRMATION, verifies par la machine (docs/str_subreq.json). Ne remplace pas docs/strategy_notes_state.json (statut global
de la note, historique conserve) : ce fichier detaille ce qui est REELLEMENT livre a l'interieur d'une note, et garde un backlog des sous-exigences non resolues meme quand la note est « repondue ».
Niveaux (ordre croissant, distincts du gain de force) : prevue < code < test_unitaire < test_integre_moteur < pilote < gain_confirme ; hors echelle : differee (raison exigee), refutee (preuve exigee).
Regles verifiees : (R1) id `STR-NNN.X` unique et note existante dans le registre ; (R2) niveau connu ; (R3) chaque preuve cite un fichier EXISTANT (ou un commit valide) ; `lignes` dans le fichier et
`symbole` present dans ces lignes ; (R4) niveau >= test_unitaire : au moins une preuve avec `commande` ET `resultat` ; test_integre_moteur : une preuve `moteur: true` ;
(R5) gain_confirme : une preuve `type: evaluation_appariee` avec `preregistration` existante ; un test unitaire, une fiche ou un pilote ne suffisent JAMAIS ; (R6) differee/refutee : `raison` non vide ;
(R7) fraicheur : une preuve qui donne `commit` est A REVERIFIER si son fichier a change depuis ce commit (git diff) ; (R8) `limites` obligatoire au-dela de « code ».
Fraicheur de PROOF_MATRIX : commit de base annonce dans son titre vs fichiers ofsi/ et adapter/ modifies depuis.
Usage : python ofsi/proof_check.py [--json] [--backlog] [--file docs/str_subreq.json]   (code 0 = aucune erreur ; 2 = erreurs de schema/preuve ; les preuves perimees sont signalees, code 0)"""
import json, re, sys, subprocess, pathlib, argparse, collections

ROOT = pathlib.Path(__file__).resolve().parents[1]
LEVELS = ("prevue", "code", "test_unitaire", "test_integre_moteur", "pilote", "gain_confirme")
OFF_SCALE = ("differee", "refutee")
ID_RE = re.compile(r"^(STR-\d{3})\.[A-Z][A-Za-z0-9]*$")


def git(*a):
    r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True); return r.returncode, r.stdout.strip()


def known_notes():
    p = ROOT / "docs" / "strategy_notes_state.json"
    return set(json.loads(p.read_text(encoding="utf-8")).get("notes", {})) if p.exists() else set()


def check_proof(pr, root=ROOT):
    """Erreurs (liste) et drapeau perime pour une preuve."""
    err, stale = [], False
    f = pr.get("fichier")
    if not f and not pr.get("commit"): return ["preuve sans fichier ni commit"], False
    if f:
        p = root / f
        if not p.exists(): return [f"fichier absent : {f}"], False
        if pr.get("lignes") or pr.get("symbole"):
            L = p.read_text(encoding="utf-8", errors="replace").splitlines(); a, b = 1, len(L)
            if pr.get("lignes"):
                m = re.match(r"^(\d+)(?:-(\d+))?$", str(pr["lignes"]))
                if not m: err.append(f"lignes illisibles : {pr['lignes']}")
                else:
                    a = int(m[1]); b = int(m[2] or m[1])
                    if not (1 <= a <= b <= len(L)): err.append(f"lignes {a}-{b} hors du fichier {f} ({len(L)} lignes)")
            if pr.get("symbole") and not err and pr["symbole"] not in "\n".join(L[a - 1:b]): err.append(f"symbole « {pr['symbole']} » absent de {f}:{a}-{b}")
    c = pr.get("commit")
    if c:
        rc, _ = git("cat-file", "-e", f"{c}^{{commit}}")
        if rc: err.append(f"commit inconnu : {c}")
        elif f:
            rc2, out = git("diff", "--name-only", c, "HEAD", "--", f); stale = bool(out)
    return err, stale


def check_entry(e, notes, seen, root=ROOT):
    errs, stale = [], []
    i = e.get("id", ""); m = ID_RE.match(i)
    if not m: errs.append(f"id invalide : {i!r}")
    elif notes and m[1] not in notes: errs.append(f"{i} : note {m[1]} absente du registre")
    if i in seen: errs.append(f"{i} : id duplique")
    seen.add(i); lv = e.get("niveau")
    if lv not in LEVELS + OFF_SCALE: errs.append(f"{i} : niveau inconnu {lv!r}"); return errs, stale
    P = e.get("preuves") or []
    for k, pr in enumerate(P):
        er, st = check_proof(pr, root); errs += [f"{i} preuve {k + 1} : {x}" for x in er]
        if st: stale.append(f"{i} preuve {k + 1} : {pr.get('fichier')} modifie depuis {pr.get('commit')[:10]} -> A REVERIFIER")
    if lv in OFF_SCALE:
        if not (e.get("raison") or "").strip(): errs.append(f"{i} : niveau {lv} sans raison")
        if lv == "refutee" and not P: errs.append(f"{i} : refutee sans preuve")
        return errs, stale
    r = LEVELS.index(lv)
    if r >= 1 and not P: errs.append(f"{i} : niveau {lv} sans preuve")
    if r >= 2 and not any(pr.get("commande") and pr.get("resultat") for pr in P): errs.append(f"{i} : niveau {lv} exige une preuve avec commande ET resultat")
    if lv == "test_integre_moteur" and not any(pr.get("moteur") for pr in P): errs.append(f"{i} : test_integre_moteur sans preuve moteur")
    if lv == "gain_confirme":
        ok = [pr for pr in P if pr.get("type") == "evaluation_appariee" and pr.get("preregistration") and (root / pr["preregistration"]).exists()]
        if not ok: errs.append(f"{i} : gain_confirme exige une evaluation appariee avec pre-enregistrement existant (un test ou un pilote ne suffit pas)")
    if r >= 2 and not (e.get("limites") or "").strip(): errs.append(f"{i} : limites obligatoires au niveau {lv}")
    return errs, stale


def matrix_staleness(root=ROOT):
    p = root / "docs" / "PROOF_MATRIX.md"
    if not p.exists(): return {"etat": "absent"}
    m = re.search(r"base de code ([0-9a-f]{7,40})", p.read_text(encoding="utf-8").splitlines()[0])
    if not m: return {"etat": "commit de base non annonce dans le titre"}
    rc, out = git("diff", "--name-only", m[1], "HEAD", "--", "ofsi", "adapter")
    if rc: return {"etat": f"commit de base inconnu {m[1]}"}
    rc, n = git("rev-list", "--count", f"{m[1]}..HEAD")
    files = [x for x in out.splitlines() if x]
    return {"base": m[1], "commits_depuis": int(n or 0), "fichiers_ofsi_adapter_modifies": len(files), "etat": "PERIMEE" if files else "a jour", "exemples": files[:8]}


def run(path, root=ROOT, notes=None):
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8")); notes = known_notes() if notes is None else notes
    errs, stale, seen = [], [], set(); cov = collections.defaultdict(collections.Counter); backlog = collections.defaultdict(list)
    for e in data.get("sous_exigences", []):
        er, st = check_entry(e, notes, seen, root); errs += er; stale += st
        n = e.get("id", "?").split(".")[0]; cov[n][e.get("niveau")] += 1
        if e.get("niveau") not in ("gain_confirme", "refutee") or er or st: backlog[n].append(f"{e.get('id')} [{e.get('niveau')}] {e.get('texte', '')[:90]}")
    return {"erreurs": errs, "a_reverifier": stale, "couverture": {k: dict(v) for k, v in sorted(cov.items())}, "backlog": dict(sorted(backlog.items())), "proof_matrix": matrix_staleness(root)}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--file", default=str(ROOT / "docs" / "str_subreq.json")); ap.add_argument("--json", action="store_true"); ap.add_argument("--backlog", action="store_true"); a = ap.parse_args(argv)
    r = run(a.file)
    if a.json: print(json.dumps(r, indent=1, ensure_ascii=False))
    else:
        print(f"sous-exigences : {sum(sum(v.values()) for v in r['couverture'].values())} sur {len(r['couverture'])} notes ; erreurs {len(r['erreurs'])} ; preuves a reverifier {len(r['a_reverifier'])}")
        for n, c in r["couverture"].items(): print(f"  {n} : " + ", ".join(f"{k} {v}" for k, v in sorted(c.items(), key=lambda kv: (LEVELS + OFF_SCALE).index(kv[0]) if kv[0] in LEVELS + OFF_SCALE else 99)))
        for x in r["erreurs"]: print("ERREUR " + x)
        for x in r["a_reverifier"]: print("PERIMEE " + x)
        pm = r["proof_matrix"]; print(f"PROOF_MATRIX : {pm.get('etat')} (base {pm.get('base')}, {pm.get('commits_depuis')} commits, {pm.get('fichiers_ofsi_adapter_modifies')} fichiers ofsi/adapter modifies depuis)")
        if a.backlog:
            for n, L in r["backlog"].items():
                print(f"backlog {n} :"); [print("   " + x) for x in L]
    return 2 if r["erreurs"] else 0


if __name__ == "__main__":
    sys.exit(main())
