"""Arene : duels et tournois round-robin construits a partir d'une evaluation appariee (paired_eval) existante.

POST /api/v1/x/arena/tournaments        {"name", "base_task": <id paired_eval>, "agents": ["teacher", "random", "<sha checkpoint>", {"from_task": id}, ...], "priority"?}
     -> une tache paired_eval par paire d'agents (toutes les paires), memes parametres d'evaluation que la tache de base (cartes, difficultes, graines, bots,
        limite de decisions, traces) ; regroupees dans une experience « arene ». Validation : la meme que le formulaire « Comparer deux agents ».
GET  /api/v1/x/arena/tournaments        -> liste + classement
GET  /api/v1/x/arena/tournaments/<id>   -> detail : duels (etat, resultat reel) + classement
Le classement n'utilise QUE des resultats reels de taches terminees avec succes (a_wins/b_wins/a_only/b_only/n/p remontes par le worker) ;
un duel en cours ou echoue n'apporte aucun point et est signale comme tel."""
import itertools, json
from distributed.coordinator import manual

EVAL_KEYS = ("maps", "difficulties", "per", "bots", "envs", "seed0", "max_steps", "trace")
MAX_AGENTS = 8


def agent_key(a):
    if isinstance(a, str): return a
    if isinstance(a, dict) and a.get("sha"): return "sha:" + a["sha"]
    if isinstance(a, dict) and a.get("from_task"): return "tache:" + a["from_task"]
    return json.dumps(a, sort_keys=True)


def label(a):
    k = agent_key(a); return k[:12] if k.startswith("sha:") else k


def standings(agents, duels):
    """agents : cles ; duels : [{"a","b","status","result"}]. Points : 1 par duel gagne (plus de victoires appariees), 0,5 par egalite. Seuls les duels termines comptent."""
    t = {k: {"agent": k, "points": 0.0, "duels": 0, "gagnes": 0, "nuls": 0, "perdus": 0, "victoires": 0, "parties": 0, "en_attente": 0} for k in agents}
    for d in duels:
        r = d.get("result") or {}
        if d.get("status") != "succeeded" or not isinstance(r.get("n"), int) or r.get("a_wins") is None or r.get("b_wins") is None:
            for k in (d["a"], d["b"]):
                if k in t: t[k]["en_attente"] += 1
            continue
        a, b = t[d["a"]], t[d["b"]]; aw, bw = int(r["a_wins"]), int(r["b_wins"])
        for x, w in ((a, aw), (b, bw)): x["duels"] += 1; x["victoires"] += w; x["parties"] += int(r["n"])
        if aw > bw: a["points"] += 1; a["gagnes"] += 1; b["perdus"] += 1
        elif bw > aw: b["points"] += 1; b["gagnes"] += 1; a["perdus"] += 1
        else: a["points"] += .5; b["points"] += .5; a["nuls"] += 1; b["nuls"] += 1
    rows = list(t.values())
    for x in rows: x["taux"] = round(x["victoires"] / x["parties"], 4) if x["parties"] else None
    rows.sort(key=lambda x: (-x["points"], -(x["taux"] or 0), x["agent"]))
    rank = 0
    for i, x in enumerate(rows): rank = i + 1 if x["duels"] else None; x["rang"] = rank
    return rows


def _tournaments(app, only=None):
    out = []
    for e in app.store.q("SELECT id,title,created,meta FROM experiments ORDER BY created DESC"):
        meta = json.loads(e["meta"] or "{}").get("arena")
        if not meta or (only and e["id"] != only): continue
        duels = []
        for t in app.store.q("SELECT id,name,status,params,result FROM tasks WHERE experiment_id=? AND kind='paired_eval'", (e["id"],)):
            p = json.loads(t["params"] or "{}"); r = json.loads(t["result"] or "null") if t["result"] else None
            duels.append({"task": t["id"], "name": t["name"], "status": t["status"], "a": agent_key(p.get("agent_a")), "b": agent_key(p.get("agent_b")),
                          "result": {k: r.get(k) for k in ("n", "a_wins", "b_wins", "a_only", "b_only", "p", "summary")} if isinstance(r, dict) else None})
        out.append({"id": e["id"], "name": e["title"], "created": e["created"], "agents": meta["agents"], "base_task": meta.get("base_task"), "params": meta.get("params"),
                    "duels": duels, "classement": standings(meta["agents"], duels), "termines": sum(d["status"] == "succeeded" for d in duels)})
    return out


def create(app, req):
    b = req["body"] or {}
    if not isinstance(b, dict): raise ValueError("Corps invalide.")
    base = app.store.q1("SELECT kind,params FROM tasks WHERE id=?", (str(b.get("base_task") or ""),))
    if not base or base["kind"] != "paired_eval": raise ValueError("Tâche de base : choisissez une évaluation appariée (paired_eval) existante.")
    bp = json.loads(base["params"] or "{}"); params = {k: bp[k] for k in EVAL_KEYS if k in bp}
    agents = b.get("agents")
    if not isinstance(agents, list) or not 2 <= len(agents) <= MAX_AGENTS: raise ValueError(f"Indiquez de 2 à {MAX_AGENTS} agents.")
    name = str(b.get("name") or "Tournoi").strip()[:80] or "Tournoi"
    tasks, eid, keys = [], None, []
    for x, y in itertools.combinations(agents, 2):
        spec = manual.task_from_form({"preset": "paired", "name": f"{name} : {label(x)} contre {label(y)}", "params": {**params, "agent_a": x, "agent_b": y},
                                      "priority": b.get("priority", 0)}, app.store)
        t = spec["tasks"][0]; tasks.append(t)
        for a in (t["params"]["agent_a"], t["params"]["agent_b"]):
            if agent_key(a) not in keys: keys.append(agent_key(a))
    if len(keys) != len(agents): raise ValueError("Agents en double.")
    eid = "arena_" + __import__("secrets").token_hex(4)
    res = app.planner.submit({"experiment": {"id": eid, "title": name, "hypothesis": f"Tournoi round-robin ({len(keys)} agents, {len(tasks)} {'duel' if len(tasks) == 1 else 'duels'}) depuis {b['base_task']}",
                                             "meta": {"arena": {"agents": keys, "base_task": b["base_task"], "params": params}}}, "tasks": tasks})
    return 201, {"id": eid, "created": res["created"], "duplicates": res["duplicates"], "duels": len(tasks)}


def list_(app, req): return 200, {"tournaments": _tournaments(app)}


def detail(app, req):
    t = _tournaments(app, req["match"].group(1))
    return (200, t[0]) if t else (404, {"error": "tournoi introuvable"})


ROUTES = [("POST", r"/api/v1/x/arena/tournaments", create), ("GET", r"/api/v1/x/arena/tournaments", list_), ("GET", r"/api/v1/x/arena/tournaments/([A-Za-z0-9_]+)", detail)]
