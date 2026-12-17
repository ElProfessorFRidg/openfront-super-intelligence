"""Canal de controle a faible latence (« sonnette ») : long-polling HTTP POST /api/v1/worker/wait.

Pourquoi le long-polling plutot qu'un WebSocket cote worker : il passe tous les proxys HTTP(S) d'entreprise et Traefik/Coolify sans reglage (une requete
POST ordinaire de <= 25 s), reutilise tel quel le jeton du worker et le client urllib de la bibliotheque standard (routes proxy du worker comprises), et
un ancien coordinateur repond simplement 404 (repli automatique sur le heartbeat). Le cout d'un aller-retour supplementaire (~0,1 s) est negligeable
devant les 15-45 s actuels.

Fonctionnement : chaque changement qui concerne un PC (commande de console, activation, pause/arret/redemarrage, ordre sur sa tache...) fait `ring(wid)`.
La requete /wait en attente pour ce PC rend la main aussitot : elle porte directement la commande de console / l'activation (livraison independante
de la boucle de calcul du PC) et `wake: true`, qui fait faire au PC un heartbeat/claim IMMEDIAT (tous les autres ordres passent donc par le chemin
existant, idempotent). Sans evenement, la requete se termine au bout de `timeout` (<= 25 s) et le PC en relance une.

Limites : UNE requete en attente par PC (une nouvelle remplace l'ancienne, qui rend la main : connexion morte cote proxy), `max_total` au total
(au-dela : 503 + retry_s, le PC reste sur le heartbeat). Interrupteur d'urgence : OFSI_INSTANT_CONTROL=0 -> /wait repond 404 (repli general)."""
import os, secrets, threading, time

WAIT_S = 25.0                     # < 30 s : sous les delais d'inactivite usuels des proxys (Traefik : 60 s par defaut en v3)


def enabled():
    return os.environ.get("OFSI_INSTANT_CONTROL", "1") != "0"


class Doorbell:
    def __init__(self, max_total=None):
        self.cond = threading.Condition(); self.gen = {}; self.waiting = {}; self.total = 0
        self.max_total = int(max_total if max_total is not None else os.environ.get("OFSI_WAIT_MAX", "200"))
        self.epoch = secrets.token_hex(4)          # un redemarrage du coordinateur change les marques : le PC fait un heartbeat de plus, sans plus
        self.stats = {"rings": 0, "wakes": 0, "timeouts": 0, "superseded": 0, "busy": 0}

    def ring(self, wid):
        """Appelable de n'importe ou (y compris dans une transaction SQLite : ne touche jamais la base)."""
        if not wid: return None
        wid = str(wid)
        with self.cond:
            self.gen[wid] = self.gen.get(wid, 0) + 1; self.stats["rings"] += 1
            if wid in self.waiting: self.cond.notify_all()
        return None

    def ring_known(self, ids):
        """Sonne seulement les identifiants deja vus (PC qui ont fait au moins un /wait) : sans lecture de la base, aucun effet sur un identifiant arbitraire."""
        with self.cond: hit = [i for i in ids if isinstance(i, str) and i in self.gen]
        for i in hit: self.ring(i)
        return hit

    def mark(self, wid):
        with self.cond: return f"{self.epoch}:{self.gen.get(wid, 0)}"

    def wait(self, wid, since, timeout, stop=None):
        """Bloque jusqu'a un `ring(wid)`, l'expiration ou le remplacement par une requete plus recente du meme PC.
        Retourne (etat, marque) ; etat dans wake | timeout | superseded | busy | stopping."""
        with self.cond:
            if wid not in self.waiting and self.total >= self.max_total: self.stats["busy"] += 1; return "busy", None
            old = self.waiting.get(wid)
            if old is not None: old["superseded"] = True; self.cond.notify_all()
            me = {"superseded": False}; self.waiting[wid] = me; self.total += 1
            self.gen.setdefault(wid, 0)
            try:
                cur = f"{self.epoch}:{self.gen[wid]}"
                if since and since != cur: self.stats["wakes"] += 1; return "wake", cur        # evenement survenu entre deux /wait
                end = time.monotonic() + max(0.0, timeout)
                while True:
                    if me["superseded"]: self.stats["superseded"] += 1; return "superseded", cur
                    now_mark = f"{self.epoch}:{self.gen[wid]}"
                    if now_mark != cur: self.stats["wakes"] += 1; return "wake", now_mark
                    if stop is not None and stop.is_set(): return "stopping", cur
                    left = end - time.monotonic()
                    if left <= 0: self.stats["timeouts"] += 1; return "timeout", cur
                    self.cond.wait(min(left, 1.0))
            finally:
                self.total -= 1
                if self.waiting.get(wid) is me: del self.waiting[wid]

    def snapshot(self):
        with self.cond: return {"waiting": self.total, "max": self.max_total, **self.stats}


def install_triggers(store, bell):
    """Declencheurs SQLite TEMPORAIRES (propres a cette connexion, jamais ecrits dans le schema) : tout ordre pose sur une tache (annulation,
    suspension, reattribution, regles, pilote automatique...) ou sur un PC (pause, arret, redemarrage, mise a jour) sonne le PC concerne, quel que soit
    le module qui l'a ecrit. La fonction ne fait que sonner (pas d'acces a la base)."""
    with store.lock:
        store.db.create_function("ofsi_ring", 1, bell.ring)
        store.db.execute("""CREATE TEMP TRIGGER IF NOT EXISTS ofsi_ring_task_control AFTER UPDATE OF control ON tasks
                            WHEN NEW.control IS NOT OLD.control AND COALESCE(NEW.control,'')<>'' AND NEW.lease_worker IS NOT NULL
                            BEGIN SELECT ofsi_ring(NEW.lease_worker); END""")
        store.db.execute("""CREATE TEMP TRIGGER IF NOT EXISTS ofsi_ring_worker_ctl AFTER UPDATE OF command, paused, revoked ON workers
                            WHEN NEW.command IS NOT OLD.command OR NEW.paused IS NOT OLD.paused OR NEW.revoked IS NOT OLD.revoked
                            BEGIN SELECT ofsi_ring(NEW.id); END""")
