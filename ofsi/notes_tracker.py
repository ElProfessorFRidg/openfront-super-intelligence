"""Suivi FIABLE de docs/STRATEGY_NOTES.md (branche review/strategy-notes) — remplace l'ancien `notes_check.py`.
Garanties : (1) recuperation explicite de la branche distante dans une reference DEDIEE (`refs/notes_review/...`), jamais de fusion ni de checkout ; (2) enregistrement des VRAIS SHA (commit et blob, 40 hexa valides — toute autre valeur
est refusee) et de la date UTC reelle ; (3) lecture INTEGRALE verifiee (octets lus == taille du blob) ; (4) detection des notes NOUVELLES et des notes EXISTANTES MODIFIEES (empreinte du corps de chaque note) ;
(5) statuts distincts : consultee / acceptee / partiellement_acceptee / rejetee / differee / implementee / validee_experimentalement ; avoir REPONDU ne rend pas une note « resolue » (resolue = rejetee argumentee OU validee
experimentalement, AVEC preuves, et non modifiee depuis la reponse) ; (6) ecriture atomique de l'etat.
Usage : python ofsi/notes_tracker.py check [--save] [--dump FICHIER]   |   set STR-017 --statut acceptee --preuve chemin [--note texte]   |   status"""
import sys, re, json, os, subprocess, hashlib, pathlib, argparse, tempfile, time

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATE = ROOT / "docs" / "strategy_notes_state.json"
DEFAULT = {"remote": "origin", "branch": "review/strategy-notes", "file": "docs/STRATEGY_NOTES.md", "depot": "ElProfessorFRidg/openfront-super-intelligence"}
STATUTS = ("consultee", "acceptee", "partiellement_acceptee", "rejetee", "differee", "implementee", "validee_experimentalement")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEAD_RE = re.compile(r"^## (?P<date>\d{4}-\d{2}-\d{2}) [—-] (?P<id>STR-\d{3}) [—-] (?P<titre>.+?)\s*$", re.M)


def utc_now(): return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
def sha256(s): return hashlib.sha256(s.encode("utf-8")).hexdigest()


def git(repo, *a, binary=False, check=True):
    r = subprocess.run(["git", *a], cwd=repo, capture_output=True)
    if check and r.returncode: raise RuntimeError(f"git {' '.join(a)} : {r.stderr.decode('utf-8', 'replace')[:300]}")
    return r.stdout if binary else r.stdout.decode("utf-8")


def valid_sha(x): return isinstance(x, str) and bool(HEX40.match(x))


def fetch(repo=ROOT, remote=DEFAULT["remote"], branch=DEFAULT["branch"]):
    """Recupere la branche de notes dans `refs/notes_review/<branche>` (aucune fusion, aucun checkout, aucune modification de la branche de travail)."""
    ref = f"refs/notes_review/{branch}"
    git(repo, "fetch", "-q", "--no-tags", remote, f"+refs/heads/{branch}:{ref}")
    return ref


def resolve(repo, ref, file=DEFAULT["file"]):
    commit = git(repo, "rev-parse", "--verify", f"{ref}^{{commit}}").strip()
    blob = git(repo, "rev-parse", "--verify", f"{commit}:{file}").strip()
    if not valid_sha(commit) or not valid_sha(blob): raise RuntimeError(f"SHA invalides refuses : commit={commit!r} blob={blob!r}")
    return commit, blob


def read_full(repo, blob):
    data = git(repo, "cat-file", "blob", blob, binary=True); size = int(git(repo, "cat-file", "-s", blob).strip())
    if len(data) != size: raise RuntimeError(f"lecture TRONQUEE : {len(data)} octets lus sur {size}")
    return data.decode("utf-8")


def parse_notes(text):
    """id -> {titre, date, hash (empreinte du corps), debut, fin}. Le corps d'une note va de son titre au titre suivant (ou a la fin).
    ID en double : la 1re note garde l'ID, les suivantes deviennent `STR-157~2`, `~3`... (fichier en ajout seul, donc ordre stable). Refuser tout le fichier rendait TOUTES les notes illisibles (21/12)."""
    ms = list(HEAD_RE.finditer(text)); out = {}; vus = {}
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text); body = text[m.start():end]
        k = vus[m["id"]] = vus.get(m["id"], 0) + 1
        out[m["id"] if k == 1 else f"{m['id']}~{k}"] = {"titre": m["titre"], "date": m["date"], "hash": sha256(body.strip()), "corps": body.strip(), "octets": len(body.encode("utf-8"))}
    return out


def load_state(path=STATE):
    if path.exists(): return json.loads(path.read_text(encoding="utf-8"))
    return {"schema": 2, "notes": {}, "consultations": []}


def save_state(st, path=STATE):
    tmp = path.with_suffix(".tmp"); tmp.write_text(json.dumps(st, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8"); os.replace(tmp, path)       # ecriture atomique


def pending(st):
    """Notes a traiter = jamais repondues OU repondues pour un AUTRE contenu que le contenu actuel (nouvelles, modifiees, ou check --save suivi d'un incident avant la reponse)."""
    return sorted(i for i, k in st.get("notes", {}).items() if k.get("hash_repondu") != k.get("hash"))


def check(repo=ROOT, state_path=STATE, save=False, remote=DEFAULT["remote"], branch=DEFAULT["branch"], file=DEFAULT["file"], now=None):
    """Retourne un rapport : commit/blob consultes, notes nouvelles, notes modifiees, notes inchangees. Si `save`, met l'etat a jour (jamais avant que la lecture soit verifiee)."""
    ref = fetch(repo, remote, branch); commit, blob = resolve(repo, ref, file); text = read_full(repo, blob); notes = parse_notes(text); st = load_state(state_path); known = st.setdefault("notes", {}); now = now or utc_now()
    new, changed, same = [], [], []
    for nid, n in notes.items():
        k = known.get(nid)
        if k is None: new.append(nid)
        elif k.get("hash") != n["hash"]: changed.append(nid)
        else: same.append(nid)
    rep = {"commit": commit, "blob": blob, "a_traiter_avant": pending(st), "octets": len(text.encode("utf-8")), "notes_total": len(notes), "nouvelles": new, "modifiees": changed, "inchangees": len(same), "date_utc": now, "disparues": [k for k in known if k not in notes], "ids_en_double": sorted({i.split("~")[0] for i in notes if "~" in i})}
    if save:
        st.update({"schema": 2, "depot": DEFAULT["depot"], "branche_notes": branch, "fichier": file, "dernier_commit_consulte": commit, "dernier_blob_consulte": blob, "consulte_le_utc": now})
        for k in ("dernier_sha_fichier_consulte", "dernier_sha_branche_consulte", "notes_traitees"): st.pop(k, None)          # anciens champs (invalides) supprimes
        st.setdefault("consultations", []).append({"utc": now, "commit": commit, "blob": blob, "nouvelles": new, "modifiees": changed}); st["consultations"] = st["consultations"][-30:]
        for nid in new + changed:
            k = known.setdefault(nid, {"statut": "consultee", "historique": [], "reponse_journal": False, "preuves": [], "premier_vu_utc": now})
            if nid in changed and k.get("reponse_journal"): k["a_reverifier"] = True; k["historique"].append({"utc": now, "evenement": "note MODIFIEE apres reponse : a reverifier"})
            k.update({"titre": notes[nid]["titre"], "hash": notes[nid]["hash"], "dernier_vu_utc": now})
        for nid in same: known[nid]["dernier_vu_utc"] = now
        save_state(st, state_path)
    rep["a_traiter"] = pending(load_state(state_path)) if save else sorted(set(new + changed) | set(pending(st)))
    return rep, notes


def set_status(nid, statut, preuves=(), note="", state_path=STATE, now=None, hash_analyse=None):
    """Enregistre le statut d'une note. CAS : si `hash_analyse` est fourni il doit egaler l'empreinte ACTUELLE de la note (sinon la note a ete modifiee pendant le traitement : refus) ; une note a re-verifier exige `hash_analyse`.
    Les preuves sont LIEES a la version de la note (hash) : une preuve ancienne ne resout pas une nouvelle revision. ID inconnu refuse (jamais cree implicitement)."""
    if statut not in STATUTS: raise ValueError(f"statut inconnu {statut!r} ; valeurs : {STATUTS}")
    st = load_state(state_path); k = st.get("notes", {}).get(nid)
    if k is None: raise ValueError(f"note inconnue {nid!r} : lancer `check --save` d'abord (aucune creation implicite)")
    cur = k.get("hash")
    if hash_analyse is not None and hash_analyse != cur: raise ValueError(f"{nid} a ete MODIFIEE pendant le traitement (hash analyse {hash_analyse[:10]} != actuel {str(cur)[:10]}) : relire la note")
    if k.get("a_reverifier") and hash_analyse is None: raise ValueError(f"{nid} est a REVERIFIER (modifiee apres une reponse) : fournir --hash <empreinte analysee> pour attester la lecture de la nouvelle version")
    anciennes = [x if isinstance(x, dict) else {"chemin": x, "hash_note": k.get("hash_repondu") or cur} for x in k.get("preuves", [])]
    nouvelles = [{"chemin": c, "hash_note": cur} for c in preuves]
    if statut == "validee_experimentalement" and not nouvelles and not any(x["hash_note"] == cur for x in anciennes): raise ValueError("« validee_experimentalement » exige au moins une preuve liee a la VERSION actuelle de la note")
    k["historique"].append({"utc": now or utc_now(), "de": k.get("statut"), "vers": statut, "note": note, "hash": cur}); k.update({"statut": statut, "reponse_journal": True, "a_reverifier": False, "hash_repondu": cur})
    seen = {(x["chemin"], x["hash_note"]) for x in anciennes}; k["preuves"] = anciennes + [x for x in nouvelles if (x["chemin"], x["hash_note"]) not in seen]; save_state(st, state_path); return k


def resolue(k):
    """Une note n'est RESOLUE que si rejetee (avec justification) ou validee experimentalement, AVEC preuves, et non modifiee depuis la reponse. Avoir repondu ne suffit pas."""
    cur = k.get("hash"); proofs = [x for x in k.get("preuves", []) if isinstance(x, dict) and x.get("hash_note") == cur]
    return bool(k.get("statut") in ("rejetee", "validee_experimentalement") and proofs and not k.get("a_reverifier") and k.get("hash_repondu") == cur)       # preuve LIEE a la version actuelle de la note


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["check", "set", "status"]); ap.add_argument("id", nargs="?"); ap.add_argument("--save", action="store_true"); ap.add_argument("--dump", default="")
    ap.add_argument("--hash", default=None, help="empreinte de la note analysee (CAS)"); ap.add_argument("--statut"); ap.add_argument("--preuve", action="append", default=[]); ap.add_argument("--note", default=""); a = ap.parse_args()
    if a.cmd == "check":
        rep, notes = check(save=a.save); sys.stdout.write(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
        if a.dump: pathlib.Path(a.dump).write_text("\n\n".join(notes[i]["corps"] for i in rep["a_traiter"] if i in notes) + "\n", encoding="utf-8"); print("corps COMPLETS de TOUTES les notes a traiter ecrits dans", a.dump)
    elif a.cmd == "set": print(json.dumps(set_status(a.id, a.statut, a.preuve, a.note, hash_analyse=a.hash), indent=1, ensure_ascii=False))
    else:
        st = load_state(); print(f"commit {st.get('dernier_commit_consulte')} blob {st.get('dernier_blob_consulte')} consulte le {st.get('consulte_le_utc')}")
        for nid, k in sorted(st.get("notes", {}).items()): print(f"{nid} {k.get('statut'):26s} repondue={k.get('reponse_journal')!s:5s} resolue={resolue(k)!s:5s} a_reverifier={k.get('a_reverifier', False)!s:5s} {k.get('titre', '')[:60]}")


if __name__ == "__main__":
    main()
