"""Categories 05/06 : carnet de recherche. Notes horodatees en AJOUT SEUL (declencheurs SQLite qui refusent UPDATE/DELETE, comme ext_registry), liees a une tache,
une comparaison, un modele (sha), une campagne ou au carnet general. Jamais de secret : privacy.scan avant tout enregistrement (refus, rien n'est ecrit).
Une correction est une NOUVELLE note qui designe l'ancienne (`corrige`) ; l'ancienne reste lisible.
Protocoles sequentiels PREENREGISTRES (voir sequential.py) : journalises ici (kind « protocole »), un seul par comparaison, jamais remplacables ;
l'horodatage prouve l'ordre dans le carnet, pas que personne n'a regarde les donnees (limite affichee)."""
import hashlib, json, time
from .store import L
from . import privacy, sequential

SCHEMA = """CREATE TABLE IF NOT EXISTS nb_notes(seq INTEGER PRIMARY KEY AUTOINCREMENT, t REAL NOT NULL, kind TEXT NOT NULL, ref TEXT NOT NULL, text TEXT NOT NULL, text_sha TEXT NOT NULL, corrige INTEGER, data TEXT);
CREATE TRIGGER IF NOT EXISTS nb_notes_no_upd BEFORE UPDATE ON nb_notes BEGIN SELECT RAISE(ABORT,'carnet en ajout seul : modification interdite'); END;
CREATE TRIGGER IF NOT EXISTS nb_notes_no_del BEFORE DELETE ON nb_notes BEGIN SELECT RAISE(ABORT,'carnet en ajout seul : suppression interdite'); END;"""
KINDS = ("tache", "comparaison", "modele", "campagne", "general", "protocole")      # « protocole » : reserve a la route de preenregistrement
MAX_TEXT = 4000


def _db(app):
    s = app.store
    if not getattr(s, "_ext_notebook_ready", False):
        with s.lock: s.db.executescript(SCHEMA)
        s._ext_notebook_ready = True
    return s


def _row(r): return {"seq": r["seq"], "t": r["t"], "kind": r["kind"], "ref": r["ref"], "text": r["text"], "text_sha": r["text_sha"], "corrige": r["corrige"], "data": L(r["data"], None)}


def _insert(s, kind, ref, text, corrige=None, data=None):
    """Ecrit une note apres scan de confidentialite ; leve ValueError (rien d'ecrit) sur secret, chemin local ou adresse privee."""
    if kind not in KINDS: raise ValueError("type de note inconnu : " + ", ".join(KINDS))
    if not isinstance(ref, str) or not 1 <= len(ref.strip()) <= 200: raise ValueError("reference obligatoire (1 a 200 caracteres)")
    if not isinstance(text, str) or not text.strip(): raise ValueError("texte obligatoire")
    if len(text) > MAX_TEXT: raise ValueError(f"texte trop long (max {MAX_TEXT} caracteres)")
    f = privacy.scan({"ref": ref, "text": text, "data": data})
    if f: raise ValueError("note refusee (donnee sensible detectee : " + ", ".join(sorted({x["rule"] for x in f})) + ") : rien n'a ete enregistre")
    if corrige is not None and not s.q1("SELECT 1 FROM nb_notes WHERE seq=?", (corrige,)): raise ValueError("note corrigee introuvable")
    t = time.time()
    with s.tx() as db:
        cur = db.execute("INSERT INTO nb_notes(t,kind,ref,text,text_sha,corrige,data) VALUES(?,?,?,?,?,?,?)",
                         (t, kind, ref.strip(), text, hashlib.sha256(text.encode()).hexdigest(), corrige, json.dumps(data, sort_keys=True) if data is not None else None))
        seq = cur.lastrowid
    return {"seq": seq, "t": t}


def add(app, body):
    s = _db(app); body = body or {}
    if body.get("kind") == "protocole": raise ValueError("les protocoles se preenregistrent par /api/v1/x/sequential/preregister")
    return {"ok": True, **_insert(s, body.get("kind", "general"), body.get("ref") or "general", body.get("text"), body.get("corrige"))}


def listing(s, kind="", ref="", q=""):
    sql, a = "SELECT * FROM nb_notes WHERE 1=1", []
    if kind: sql += " AND kind=?"; a.append(kind)
    if ref: sql += " AND ref=?"; a.append(ref)
    if q: sql += " AND lower(text) LIKE ?"; a.append("%" + q.lower().replace("%", "") + "%")
    return [_row(r) for r in s.q(sql + " ORDER BY seq DESC LIMIT 500", tuple(a))]


def preregister(app, body):
    """Preenregistre le protocole sequentiel d'une comparaison (experience + groupe). Refus si un protocole existe deja : il ne se change jamais."""
    s = _db(app); body = body or {}; eid, key = str(body.get("experiment", "")), str(body.get("group", ""))
    if not eid or not key: raise ValueError("experience et groupe de comparaison obligatoires")
    proto = sequential.canonical(body.get("alpha"), body.get("beta"), body.get("p1"), body.get("max_discordant"))
    ref = f"{eid}|{key}"
    if s.q1("SELECT 1 FROM nb_notes WHERE kind='protocole' AND ref=?", (ref,)): raise ValueError("un protocole est deja preenregistre pour cette comparaison : il ne peut pas etre remplace")
    sha = sequential.protocol_sha(proto)
    r = _insert(s, "protocole", ref, f"Protocole sequentiel SPRT preenregistre (sha {sha[:12]}) : alpha={proto['alpha']}, beta={proto['beta']}, p1={proto['p1']}, max_discordant={proto['max_discordant']}.",
                data={"protocole": proto, "sha": sha})
    return {"ok": True, "protocol": proto, "sha": sha, **r}


def protocols(s, ref=""):
    return [{"ref": r["ref"], "t": r["t"], "seq": r["seq"], **(r["data"] or {})} for r in listing(s, "protocole", ref)]


def evaluate(app, qs):
    """Decision sequentielle pour b, c donnes, selon le protocole PREENREGISTRE de la comparaison ; sans protocole : aucun arret anticipe autorise."""
    s = _db(app); ref = f"{qs['experiment']}|{qs['group']}"; ps = protocols(s, ref)
    if not ps: return {"autorise": False, "raison": "aucun protocole preenregistre : aucun arret anticipe n'est autorise (test a effectif fixe seulement)"}
    p = ps[-1]; b, c = int(qs["b"]), int(qs["c"])
    if b < 0 or c < 0: raise ValueError("b et c doivent etre positifs")
    pr = p["protocole"]; return {"autorise": True, "protocole": pr, "sha": p["sha"], "preenregistre_le": p["t"], **sequential.sprt(b, c, pr["alpha"], pr["beta"], pr["p1"], pr["max_discordant"])}


def _q(req, k, d=""): return (req["qs"].get(k) or [d])[0]
def _eval(app, req):
    qs = {k: _q(req, k) for k in ("experiment", "group", "b", "c")}
    if not all(qs.values()): raise ValueError("experiment, group, b et c obligatoires")
    return 200, evaluate(app, qs)


ROUTES = [("GET", r"/api/v1/x/notebook", lambda app, req: (200, {"notes": listing(_db(app), _q(req, "kind"), _q(req, "ref"), _q(req, "q")), "kinds": list(KINDS),
                                                               "note": "Carnet en ajout seul : une correction est une nouvelle note. Aucun secret n'est accepte."})),
          ("POST", r"/api/v1/x/notebook", lambda app, req: (200, add(app, req["body"]))),
          ("GET", r"/api/v1/x/sequential/protocols", lambda app, req: (200, {"protocols": protocols(_db(app), _q(req, "ref"))})),
          ("POST", r"/api/v1/x/sequential/preregister", lambda app, req: (200, preregister(app, req["body"]))),
          ("GET", r"/api/v1/x/sequential/evaluate", _eval)]
