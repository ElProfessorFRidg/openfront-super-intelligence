"""Boite de reception durable des resultats (STR-077D) : resultat canonique + evenement ecrits dans UNE transaction, curseur monotone par
consommateur, ACK idempotent, livraison au moins une fois, aucun effacement a l'ACK.

Reutilisation du coordinateur (branche plan/worker-manager-v2, store.py) : le CURSEUR est `events.seq` (INTEGER PRIMARY KEY AUTOINCREMENT,
strictement croissant et jamais reutilise, meme apres suppression). Les evenements de la boite sont des lignes ordinaires de la table `events`
(type prefixe `research.`), avec le MEME schema de colonnes : le tableau de bord existant et `/api/v1/events?after=` les voient sans changement.
Seules trois tables sont ajoutees (migration additive, compatible avec les anciens workers) :
  research_results(result_id PK, digest, ...)   archive de TOUTES les tentatives recues (canoniques, partielles, tardives) pour audit
  research_canonical(task_id PK, result_id)     un seul resultat canonique par tache/shard ; un succes tardif n'est jamais canonique
  inbox_cursors(consumer PK, cursor) + inbox_acks(consumer, seq)   curseur et ACK propres a chaque consommateur

Hypothese d'ordre (verifiee par les tests sur SQLite) : SQLite n'a qu'UN ecrivain a la fois (BEGIN IMMEDIATE) ; l'ordre de validation des
transactions est donc l'ordre de `seq` et un lecteur ne voit jamais seq=n+1 valide avant seq=n. Sur un SGBD multi-ecrivains (Postgres),
ce n'est plus vrai : il faudrait un curseur par transaction validee (ex. table d'outbox numerotee au commit), pas AUTOINCREMENT.

Durabilite : avec `PRAGMA synchronous=NORMAL` + WAL (reglage actuel du coordinateur, store.py), une coupure de COURANT peut perdre les dernieres
transactions validees ; un worker qui a recu l'ACK aurait deja efface son outbox. Ce module ouvre ses propres connexions en `synchronous=FULL`
(parametre `durable=True`). Non teste sur une vraie coupure de courant (hors de portee sans materiel)."""
import json, sqlite3, time
from . import contract as C

EVENTS_DDL = """CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT, t REAL, type TEXT, severity TEXT, task_id TEXT, worker_id TEXT,
  experiment_id TEXT, data TEXT, attention INTEGER DEFAULT 0, acked INTEGER DEFAULT 0);"""          # identique a store.py (coordinateur)
INBOX_DDL = """
CREATE TABLE IF NOT EXISTS research_results(result_id TEXT PRIMARY KEY, digest TEXT NOT NULL, request_id TEXT, task_id TEXT NOT NULL, shard_id TEXT,
  attempt INTEGER NOT NULL, lease_id TEXT NOT NULL, declared TEXT NOT NULL, status TEXT NOT NULL, reasons TEXT NOT NULL, canonical INTEGER NOT NULL DEFAULT 0,
  body TEXT NOT NULL, t REAL NOT NULL, event_seq INTEGER);
CREATE UNIQUE INDEX IF NOT EXISTS research_results_attempt ON research_results(task_id, attempt, lease_id);
CREATE TABLE IF NOT EXISTS research_canonical(task_id TEXT PRIMARY KEY, result_id TEXT NOT NULL, t REAL NOT NULL);
CREATE TABLE IF NOT EXISTS inbox_cursors(consumer TEXT PRIMARY KEY, cursor INTEGER NOT NULL DEFAULT 0, updated REAL);
CREATE TABLE IF NOT EXISTS inbox_acks(consumer TEXT NOT NULL, seq INTEGER NOT NULL, t REAL NOT NULL, PRIMARY KEY(consumer, seq));
"""
EVENT_FOR_STATUS = {"SUCCEEDED": "RESULT_READY", "PARTIAL": "RESULT_PARTIAL", "FAILED": "FAILED", "FAILED_VALIDATION": "FAILED", "BLOCKED": "BLOCKED",
                    "NEEDS_REVIEW": "BLOCKED", "CANCELLED": "CANCELLED", "SUSPENDED": "BLOCKED"}
PREFIX = "research."


class Conflict(Exception):
    """Meme result_id (ou meme task/attempt/lease) avec un CONTENU different : jamais ecrase, jamais accepte silencieusement."""


class Inbox:
    def __init__(self, path_or_conn, durable=True, hook=None):
        """`path_or_conn` : chemin SQLite (connexion propre) ou connexion existante (ex. `Store.db` du coordinateur, a utiliser sous son verrou).
        `hook(stage)` : point d'injection de panne pour les tests de chaos (appele DANS la transaction)."""
        if isinstance(path_or_conn, sqlite3.Connection): self.db = path_or_conn
        else:
            self.db = sqlite3.connect(str(path_or_conn), isolation_level=None, check_same_thread=False); self.db.execute("PRAGMA journal_mode=WAL")
            if durable: self.db.execute("PRAGMA synchronous=FULL")
        self.db.row_factory = sqlite3.Row; self.hook = hook or (lambda stage: None)
        self.db.executescript(EVENTS_DDL + INBOX_DDL)

    # ------------------------------------------------------------------------------------------- transactions
    def _tx(self):
        db = self.db
        class _T:
            def __enter__(s): db.execute("BEGIN IMMEDIATE"); return db
            def __exit__(s, et, ev, tb): db.execute("COMMIT" if et is None else "ROLLBACK")
        return _T()

    # ------------------------------------------------------------------------------------------- ecriture (cote coordinateur)
    def record_result(self, res, required_artifacts=None, active_attempt=None):
        """Valide, archive et publie un resultat. Idempotent : meme result_id + meme digest -> reponse identique, aucun nouvel evenement.
        `active_attempt` (fourni par le coordinateur) : si une tentative PLUS RECENTE est active, un succes d'une tentative anterieure est archive
        mais n'est JAMAIS canonique (fencing, STR-077C), meme s'il vient de la meme machine. -> dict(status, canonical, event_seq, replay)."""
        status, reasons = C.classify_result(res, required_artifacts)
        rid = res.get("result_id") if isinstance(res, dict) else None
        if not isinstance(rid, str) or not rid: raise ValueError("result_id obligatoire")
        if not (isinstance(res.get("task_id"), str) and isinstance(res.get("lease_id"), str) and isinstance(res.get("attempt"), int)):
            raise ValueError("resultat inexploitable (task_id/attempt/lease_id) : " + "; ".join(reasons[:3]))   # rien a archiver de facon adressable
        try: body = C.canonical(res).decode("utf-8"); dg = res.get("digest") or C.digest(res)
        except ValueError: body = json.dumps({"unparseable": True, "result_id": rid}); dg = C.digest({"unparseable": rid})
        with self._tx() as db:
            prev = db.execute("SELECT digest, status, canonical, event_seq FROM research_results WHERE result_id=?", (rid,)).fetchone()
            if prev:
                if prev["digest"] != dg: raise Conflict(f"result_id {rid} deja recu avec un autre contenu")
                return {"status": prev["status"], "canonical": bool(prev["canonical"]), "event_seq": prev["event_seq"], "replay": True}
            same = db.execute("SELECT result_id, digest FROM research_results WHERE task_id=? AND attempt=? AND lease_id=?",
                              (res["task_id"], res["attempt"], res["lease_id"])).fetchone()
            if same: raise Conflict(f"tentative {res['task_id']}#{res['attempt']} deja close par {same['result_id']}")
            canon = db.execute("SELECT result_id FROM research_canonical WHERE task_id=?", (res["task_id"],)).fetchone()
            stale = active_attempt is not None and res["attempt"] < active_attempt
            is_canon = status == "SUCCEEDED" and not canon and not stale
            etype = EVENT_FOR_STATUS.get(status, "FAILED")
            if status == "SUCCEEDED" and not is_canon: etype = "RESULT_LATE_DUPLICATE"; reasons = reasons + (["tentative perimee (une tentative plus recente est active)"] if stale else [f"canonique deja fixe : {canon['result_id']}"])
            now = time.time()
            db.execute("INSERT INTO research_results(result_id,digest,request_id,task_id,shard_id,attempt,lease_id,declared,status,reasons,canonical,body,t) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (rid, dg, res.get("request_id"), res["task_id"], res.get("shard_id"), res["attempt"], res["lease_id"], res.get("status", "?"), status, json.dumps(reasons), int(is_canon), body, now))
            self.hook("after_result_insert")
            if is_canon: db.execute("INSERT INTO research_canonical(task_id,result_id,t) VALUES(?,?,?)", (res["task_id"], rid, now))
            data = {"schema": "ofsi.inbox_event/v1", "result_id": rid, "request_id": res.get("request_id"), "task_id": res["task_id"], "digest": dg, "status": status, "reasons": reasons}
            cur = db.execute("INSERT INTO events(t,type,severity,task_id,worker_id,experiment_id,data,attention) VALUES(?,?,?,?,?,?,?,?)",
                             (now, PREFIX + etype, "info" if is_canon else "warning", res["task_id"], None, res.get("request_id"), json.dumps(data, ensure_ascii=False), 0 if is_canon else 1))
            seq = cur.lastrowid
            self.hook("after_event_insert")
            db.execute("UPDATE research_results SET event_seq=? WHERE result_id=?", (seq, rid))
        return {"status": status, "canonical": is_canon, "event_seq": seq, "replay": False, "reasons": reasons}

    # ------------------------------------------------------------------------------------------- lecture (cote consommateur : agent, service, tableau de bord)
    def cursor(self, consumer):
        r = self.db.execute("SELECT cursor FROM inbox_cursors WHERE consumer=?", (consumer,)).fetchone(); return r["cursor"] if r else 0

    def fetch(self, consumer, limit=100, after=None):
        """Evenements de la boite apres le curseur du consommateur (ou `after`, pour rejouer). N'avance PAS le curseur : seul l'ACK l'avance.
        Un consommateur qui se reconnecte recoit donc tout ce qu'il n'a pas acquitte (au moins une fois)."""
        start = self.cursor(consumer) if after is None else int(after)
        rows = self.db.execute("SELECT seq,t,type,task_id,data FROM events WHERE seq>? AND type LIKE ? ORDER BY seq LIMIT ?", (start, PREFIX + "%", int(limit))).fetchall()
        out = []
        for r in rows:
            d = json.loads(r["data"]); out.append({**d, "seq": r["seq"], "t": r["t"], "type": r["type"][len(PREFIX):]})
        return out

    def ack(self, consumer, seq):
        """ACK idempotent d'UN evenement. Le curseur avance jusqu'au plus grand seq tel que tous les evenements de la boite <= seq sont acquittes
        (un ACK hors ordre est memorise sans sauter un trou). Re-ACK = sans effet. Aucun evenement ni resultat n'est efface. -> nouveau curseur."""
        seq = int(seq)
        with self._tx() as db:
            if not db.execute("SELECT 1 FROM events WHERE seq=? AND type LIKE ?", (seq, PREFIX + "%")).fetchone(): raise ValueError(f"evenement {seq} inconnu")
            db.execute("INSERT OR IGNORE INTO inbox_cursors(consumer,cursor,updated) VALUES(?,0,?)", (consumer, time.time()))
            cur = db.execute("SELECT cursor FROM inbox_cursors WHERE consumer=?", (consumer,)).fetchone()["cursor"]
            if seq <= cur: return cur
            db.execute("INSERT OR IGNORE INTO inbox_acks(consumer,seq,t) VALUES(?,?,?)", (consumer, seq, time.time()))
            new = cur
            for r in db.execute("SELECT e.seq, a.seq AS acked FROM events e LEFT JOIN inbox_acks a ON a.consumer=? AND a.seq=e.seq WHERE e.seq>? AND e.type LIKE ? ORDER BY e.seq",
                                (consumer, cur, PREFIX + "%")).fetchall():
                if r["acked"] is None: break
                new = r["seq"]
            if new != cur:
                db.execute("UPDATE inbox_cursors SET cursor=?, updated=? WHERE consumer=?", (new, time.time(), consumer))
                db.execute("DELETE FROM inbox_acks WHERE consumer=? AND seq<=?", (consumer, new))      # ACK absorbes par le curseur (pas les evenements)
            return new

    def result(self, result_id):
        r = self.db.execute("SELECT * FROM research_results WHERE result_id=?", (result_id,)).fetchone()
        return None if r is None else {**dict(r), "body": json.loads(r["body"]), "reasons": json.loads(r["reasons"])}

    def canonical_result(self, task_id):
        r = self.db.execute("SELECT result_id FROM research_canonical WHERE task_id=?", (task_id,)).fetchone()
        return self.result(r["result_id"]) if r else None
