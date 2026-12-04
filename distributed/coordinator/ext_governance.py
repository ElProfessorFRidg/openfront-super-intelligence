"""Categorie 09 : suivi de livraison et gouvernance (lecture) + suggestions d'IA (append-only).

GET  /api/v1/x/governance              : lots de docs/governance/delivery.json, compte des ADR, suggestions enregistrees.
POST /api/v1/x/governance/suggestions  : depose une suggestion ou un brouillon. Statut toujours « proposé ».

Une suggestion n'est JAMAIS executee : ce module ne contient aucun chemin qui la lit pour agir (aucun appel systeme, aucune
modification de lot, aucun appel reseau). Stockage en base, table append-only : des triggers SQL refusent UPDATE et DELETE.
Le suivi (delivery.json) et le registre ADR restent des fichiers versionnes du depot : ce module ne les modifie pas."""
import json, pathlib, re, time, secrets

ROOT = pathlib.Path(__file__).resolve().parents[2]
GOV = ROOT / "docs" / "governance"
ETATS = ("proposé", "en cours", "livré", "validé")
ADR_STATUTS = ("proposé", "accepté", "remplacé")
CATEGORIES = tuple(f"{i:02d}" for i in range(1, 10))

SCHEMA = """CREATE TABLE IF NOT EXISTS governance_suggestions(
    id TEXT PRIMARY KEY, t REAL NOT NULL, auteur TEXT NOT NULL, categorie TEXT, lot TEXT,
    titre TEXT NOT NULL, texte TEXT NOT NULL, statut TEXT NOT NULL DEFAULT 'proposé');
CREATE TRIGGER IF NOT EXISTS governance_suggestions_no_update BEFORE UPDATE ON governance_suggestions
BEGIN SELECT RAISE(ABORT, 'suggestions append-only'); END;
CREATE TRIGGER IF NOT EXISTS governance_suggestions_no_delete BEFORE DELETE ON governance_suggestions
BEGIN SELECT RAISE(ABORT, 'suggestions append-only'); END;"""

PAGE = {"key": "suivi", "label": "Suivi", "icon": "check", "module": "pages/governance.js"}


def _ensure(app):
    with app.store.tx() as db:
        for stmt in SCHEMA.split(";\n"):
            if stmt.strip(): db.execute(stmt)


def _load_delivery():
    """Renvoie (lots, erreur). Lecture seule du fichier versionne."""
    try:
        data = json.loads((GOV / "delivery.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [], f"delivery.json illisible : {e}"
    return data.get("lots", []), None


def _count_adr():
    """Compte les ADR (titres « ### ADR-… » ou « ### WM-ADR-… ») et leurs statuts ligne « - Statut : … »."""
    try:
        text = (GOV / "ADR.md").read_text(encoding="utf-8")
    except OSError:
        return {"total": 0, "par_statut": {}, "erreur": "ADR.md absent"}
    blocs = re.split(r"^### ", text, flags=re.M)[1:]
    par = {}
    total = 0
    for b in blocs:
        if not re.match(r"[A-Z0-9-]*ADR-", b): continue
        total += 1
        m = re.search(r"^- Statut\s*:\s*([^\s.,(]+)", b, flags=re.M)
        s = (m.group(1).strip("*`").lower() if m else "inconnu")
        par[s] = par.get(s, 0) + 1
    return {"total": total, "par_statut": par}


def _suggestions(app):
    _ensure(app)
    return app.store.q("SELECT id, t, auteur, categorie, lot, titre, texte, statut FROM governance_suggestions ORDER BY t DESC LIMIT 200")


def _get(app, req):
    lots, err = _load_delivery()
    par_etat = {e: 0 for e in ETATS}
    par_cat = {c: {e: 0 for e in ETATS} for c in CATEGORIES}
    for l in lots:
        if l.get("etat") in par_etat: par_etat[l["etat"]] += 1
        c = l.get("categorie")
        if c in par_cat and l.get("etat") in par_etat: par_cat[c][l["etat"]] += 1
    out = {"lots": lots, "erreur": err, "compte": {"par_etat": par_etat, "par_categorie": par_cat},
           "adr": _count_adr(), "suggestions": _suggestions(app), "etats": list(ETATS)}
    return 200, out


def _post_suggestion(app, req):
    b = req.get("body") or {}
    if not isinstance(b, dict): return 400, {"error": "corps JSON objet attendu"}
    titre = str(b.get("titre", "")).strip()
    texte = str(b.get("texte", "")).strip()
    auteur = str(b.get("auteur", "")).strip() or "anonyme"
    cat = b.get("categorie") or None
    lot = b.get("lot") or None
    if not (1 <= len(titre) <= 200): return 400, {"error": "titre requis (1 a 200 caracteres)"}
    if not (1 <= len(texte) <= 5000): return 400, {"error": "texte requis (1 a 5000 caracteres)"}
    if len(auteur) > 80: return 400, {"error": "auteur trop long (80 max)"}
    if cat is not None and cat not in CATEGORIES: return 400, {"error": "categorie inconnue (01 a 09)"}
    if lot is not None and not re.fullmatch(r"\d{2}-[A-Z]", str(lot)): return 400, {"error": "lot au format 03-A attendu"}
    sid = "sug_" + secrets.token_hex(6)
    _ensure(app)
    with app.store.tx() as db:
        db.execute("INSERT INTO governance_suggestions(id,t,auteur,categorie,lot,titre,texte,statut) VALUES(?,?,?,?,?,?,?,'proposé')",
                   (sid, time.time(), auteur, cat, lot, titre, texte))
    return 201, {"id": sid, "statut": "proposé", "executee": False}


ROUTES = [
    ("GET", r"/api/v1/x/governance", _get),
    ("POST", r"/api/v1/x/governance/suggestions", _post_suggestion),
]
