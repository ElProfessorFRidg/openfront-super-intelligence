"""Comptage des parties TERMINEES par une tache, SANS toucher au code de jeu (debit de parties en direct, parties par heure).

Le worker lit seulement ce que la tache imprime deja (sortie standard, fichier de journal de la tache) :
  - ofsi/rl2/eval_big.py : « deja n ; a jouer m » au demarrage (reprise : les n parties du .partial.jsonl ne sont PAS jouees maintenant), puis une
    ligne « [k/N] ... » par partie terminee -> on compte les lignes ; total = m (a jouer dans CETTE execution) ;
  - ofsi/rl2/league.py : une ligne « <agent> vs <agent> <carte> -> ... » par partie jouee ; total = paires x manches x cartes x 2 sieges ;
  - eval / paired_eval (ofsi/rl2/eval2.py, rien d'imprime par partie) : a la fin de chaque etape, le NOMBRE d'entrees de la liste `parties` du JSON
    de sortie (len(), aucun champ lu).
On ne lit JAMAIS l'issue d'une partie (win, end, survit, score...) : la suite d'une ligne « [k/N] » n'est pas analysee, seul le debut compte.
Bibliotheque standard uniquement."""
import json, re, time

BIG_RESUME = re.compile(r"^deja (\d+) ; a jouer (\d+)\s*$")
BIG_GAME = re.compile(r"^\[(\d+)/(\d+)\]")
LEAGUE_GAME = re.compile(r"^.{1,60} vs .{1,60} \S+\s+-> ")
MAX_READ = 1 << 20                                  # au plus 1 Mo lu par appel (journal enorme : rattrapage progressif, memoire bornee)


def script_name(task):
    """Nom court de la tache de jeu : 'eval_big', 'league', 'eval', 'paired_eval' ; None si la tache ne joue pas de parties comptables."""
    k = task.get("kind")
    if k in ("eval", "paired_eval"): return k
    if k == "script":
        s = str((task.get("params") or {}).get("script") or "")
        if s == "ofsi/rl2/eval_big.py": return "eval_big"
        if s == "ofsi/rl2/league.py": return "league"
    return None


def _arg(args, flag, default=None):
    args = [str(a) for a in (args or [])]
    for i, a in enumerate(args):
        if a == flag and i + 1 < len(args): return args[i + 1]
        if a.startswith(flag + "="): return a.split("=", 1)[1]
    return default


def _int(v, default):
    try: return max(0, int(v))
    except (TypeError, ValueError): return default


class Counter:
    """Compteur d'UNE tache. `feed(lignes)` pour la sortie standard ; `add(n)` pour un compte de fin d'etape. snapshot() -> dict ou None."""

    def __init__(self, task):
        self.name = script_name(task); p = task.get("params") or {}; args = p.get("args") or []
        self.done = 0; self.total = None; self.t_last = None; self.finished = False; self.resumed = 0
        if self.name == "eval_big":
            self.parallel = _int(_arg(args, "--workers"), 4) or 1
        elif self.name == "league":
            self.parallel = 1
            agents = [a for a in str(_arg(args, "--agents", "")).split(",") if a]; maps = [m for m in str(_arg(args, "--maps", "Onion,Pangaea,Caucasus")).split(",") if m]
            n = len(agents); self.total = (n * (n - 1) // 2) * _int(_arg(args, "--rounds"), 2) * len(maps) * 2 if n >= 2 else None
        else:
            self.parallel = _int(p.get("envs"), 12) or 1                    # eval2 --envs (defaut 12)

    def feed(self, lines, now=None):
        """Lignes de sortie (texte) : compte les parties terminees. Retourne True si le compte a change."""
        changed = False; now = now or time.time()
        for l in lines:
            if self.name == "eval_big":
                m = BIG_RESUME.match(l)
                if m:                                                       # (re)demarrage du script : les parties deja faites ne comptent pas maintenant
                    self.resumed = int(m.group(1)); self.total = (self.done or 0) + int(m.group(2)); changed = True; continue
                if BIG_GAME.match(l): self.done += 1; self.t_last = now; changed = True
            elif self.name == "league" and LEAGUE_GAME.match(l): self.done += 1; self.t_last = now; changed = True
        return changed

    def add(self, n, now=None):
        if n > 0: self.done += int(n); self.t_last = now or time.time(); return True
        return False

    def running(self, alive=True):
        """Parties jouees en parallele : --workers (ou --envs), borne par ce qui reste a jouer ; 0 si le processus est termine."""
        if not alive or self.finished: return 0
        if self.total is not None: return max(0, min(self.parallel, self.total - self.done))
        return self.parallel

    def snapshot(self, alive=True):
        return {"done": self.done, "total": self.total, "running": self.running(alive), "t_last_game": round(self.t_last, 1) if self.t_last else None}


def count_parties(path):
    """Nombre de parties d'un JSON de sortie d'eval2 (longueur de la liste `parties`, aucun champ lu) ; 0 si illisible."""
    try:
        with open(path, encoding="utf-8") as f: d = json.load(f)
        p = d.get("parties") if isinstance(d, dict) else None
        return len(p) if isinstance(p, list) else 0
    except (OSError, ValueError): return 0


class LogTail:
    """Lecture INCREMENTALE du journal de la tache (partage avec le processus qui l'ecrit) a partir d'une position : seulement les lignes completes."""

    def __init__(self, path, start=0): self.path, self.pos, self.buf = path, start, b""

    def read(self, opener=None):
        try:
            if opener is None:
                with open(self.path, "rb") as f: f.seek(self.pos); data = f.read(MAX_READ)
            else:
                with opener(self.path) as f: f.seek(self.pos); data = f.read(MAX_READ)
        except OSError: return []
        if not data: return []
        self.pos += len(data); data = self.buf + data; nl = data.rfind(b"\n")
        if nl < 0: self.buf = data[-4096:]; return []
        self.buf = data[nl + 1:][-4096:]
        return [l.rstrip("\r") for l in data[:nl].decode("utf-8", "replace").split("\n")]
