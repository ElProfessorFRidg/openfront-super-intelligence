"""Replays en images REELLES et inspecteur de decisions pour les parties tracees (eval2 --trace N).

Images : a intervalle fixe (toutes les `every` decisions), le demon moteur renvoie (commande `replay_view`, LECTURE SEULE) la carte sous-echantillonnee
(proprietaire majoritaire par bloc) + les statistiques par joueur (cases, troupes, or) + les unites visibles (structures, transports, navires, bombes).
Quota : au plus `max_frames` images par partie ; au-dela, une image sur deux est retiree et l'intervalle double (toute la partie reste couverte), + 1 image finale.

Inspecteur : pour chaque action decidee, on distingue
  propose (toujours) -> transmis (intent moteur construit et envoye, `tx`=1) ou non transmis (decodage impossible : candidat absent)
  -> verdict `s` : "accepte" (effet OBSERVE dans l'etat moteur apres la fenetre de decision), "rejete" (le moteur l'expose explicitement : apparition refusee,
     erreur moteur), "inconnu" (non observable avec ce que le moteur expose : pas de retour par intent ; ex. emoji, don, attaque deja resolue).
Le moteur ne renvoie AUCUN accuse de reception par intent : « accepte » signifie « effet attendu observe », jamais une confirmation interne.
"""
import base64, json, os, struct, time, zlib

LIVE_FLAG, LIVE_FILE, LIVE_MAX_BYTES = "LIVE", "live.json", 16384    # direct : demande (fichier depose par le worker), derniere image, borne par envoi
FORMAT = 2                                    # format du fichier de trace (absent = 1 : decisions seules)
REPLAY_V = 1
UNIT_TYPES = ["City", "Port", "Defense Post", "Factory", "SAM Launcher", "Missile Silo", "Warship", "Transport", "Trade Ship", "Train",
              "Atom Bomb", "Hydrogen Bomb", "MIRV", "MIRV Warhead", "SAMMissile", "Shell"]
SKIP_UNITS = {"Trade Ship", "Train"}           # tres nombreux, aucune decision de l'agent : exclus pour borner la taille (documente dans replay_meta)
UT = {t: i for i, t in enumerate(UNIT_TYPES)}
ENCODING = "base64(zlib(suite de paires uint16 little-endian (longueur, code))) en ordre ligne par ligne, gw x gh blocs"
CODES = "0 = eau, 1 = terre sans proprietaire, k >= 2 : joueur de smallID k-2 (noms dans replay.names)"
STATUS = {"accepte": "effet attendu observe dans l'etat moteur apres la fenetre de decision",
          "rejete": "refus expose explicitement par le moteur (apparition non creee, erreur moteur)",
          "inconnu": "non observable : le moteur ne renvoie pas d'accuse par intent et l'etat ne permet pas de conclure",
          "non_transmis": "l'action proposee n'a pas pu etre convertie en intent moteur (candidat absent) : rien n'a ete envoye"}


def meta(every, max_frames, size):
    return {"v": REPLAY_V, "every": every, "max_frames": max_frames, "size": size, "encoding": ENCODING, "codes": CODES, "unit_types": UNIT_TYPES, "unites_exclues": sorted(SKIP_UNITS),
            "p": "par joueur : [code, cases, troupes, or, vivant, allie_de_l_agent]", "u": "par unite : [code proprietaire, indice unit_types, x, y, niveau] (coordonnees en cases de la carte)"}


def inspect_meta():
    return {"v": 1, "status": STATUS, "ctx": "dT/dG/dC : variation de troupes / or / cases de l'agent sur la fenetre de decision (toutes causes confondues)"}


# ---------------------------------------------------------------- images
def rle_runs(b64):
    raw = base64.b64decode(b64); return [struct.unpack_from("<HH", raw, i) for i in range(0, len(raw), 4)]


def decode_owners(own, gw, gh):
    """Image compacte -> liste plate gw*gh de codes (sert aux tests et aux outils)."""
    raw = zlib.decompress(base64.b64decode(own)); out = []
    for i in range(0, len(raw), 4):
        n, c = struct.unpack_from("<HH", raw, i); out.extend([c] * n)
    if len(out) != gw * gh: raise ValueError(f"image incoherente : {len(out)} != {gw}x{gh}")
    return out


class Recorder:
    """Une instance par partie tracee. `capture(sess, decision)` interroge le demon (lecture seule) et ajoute une image."""

    def __init__(self, every=5, max_frames=40, size=120, live=None):
        self.every, self.max_frames, self.size = max(1, every), max(2, max_frames), size; self.live = live      # live : dossier du run (fichier LIVE = demande, live.json = derniere image)
        self.frames = []; self.names = {}; self.self_code = None; self.dims = None; self.ms = 0.0; self.bytes = 0; self.dropped = 0

    def due(self, decision): return decision % self.every == 0

    def capture(self, sess, decision, final=False, gid=None):
        t0 = time.perf_counter()
        try: r = sess.e.call("replay_view", size=self.size, agent=0)
        except Exception: return None
        st = (sess.last or {}).get("state") or {}
        self.dims = {"gw": r["gw"], "gh": r["gh"], "W": r["width"], "H": r["height"]}
        if r.get("self") is not None: self.self_code = r["self"]
        own = base64.b64encode(zlib.compress(base64.b64decode(r["owners"]), 6)).decode()
        p = []
        for code, name, tiles, troops, gold, alive, allied, _pid in r["stats"]:
            if tiles <= 0 and code != r.get("self"): continue                # joueurs sans case : ni nom ni ligne (taille bornee)
            if code not in self.names: self.names[code] = name
            p.append([code, int(tiles), int(troops), int(gold), 1 if alive else 0, 1 if allied else 0])
        u = [[c, UT.get(t, -1), x, y, lvl] for c, t, x, y, lvl in r["units"] if t not in SKIP_UNITS]
        f = {"d": int(decision), "t": int(st.get("tick", 0)), "own": own, "p": p, "u": u}
        if final: f["fin"] = 1
        self.frames.append(f); self.bytes += len(own) + 12 * len(p) + 14 * len(u)
        if len(self.frames) > self.max_frames and not final:                # quota : on garde une image sur deux, l'intervalle double
            self.frames = self.frames[::2]; self.every *= 2; self.dropped += 1
        if self.live: self.write_live(f, gid)
        self.ms += (time.perf_counter() - t0) * 1000
        return f

    def write_live(self, f, gid=None):
        """Spectateur en direct : SEULEMENT si le worker a depose le fichier LIVE (demande active) ; ecrit la derniere image (deja compacte) de facon atomique, sans historique."""
        try:
            if not os.path.exists(os.path.join(self.live, LIVE_FLAG)): return
            t = round(time.time(), 1)
            data = json.dumps({"v": 1, "t": t, "game": gid, "gw": self.dims["gw"], "gh": self.dims["gh"], "W": self.dims["W"], "H": self.dims["H"], "self": self.self_code,
                               "names": {str(k): v for k, v in sorted(self.names.items())}, "unit_types": UNIT_TYPES, "frame": f}, separators=(",", ":"))
            if len(data) > LIVE_MAX_BYTES: data = json.dumps({"v": 1, "t": t, "game": gid, "too_big": len(data)}, separators=(",", ":"))     # trop volumineuse : on le dit, on ne l'envoie pas
            tmp = os.path.join(self.live, LIVE_FILE + ".tmp")
            with open(tmp, "w", encoding="utf-8") as fh: fh.write(data)
            os.replace(tmp, os.path.join(self.live, LIVE_FILE))
        except OSError: pass

    def to_json(self):
        return {"v": REPLAY_V, **(self.dims or {}), "self": self.self_code, "every_final": self.every, "names": {str(k): v for k, v in sorted(self.names.items())}, "frames": self.frames}


# ---------------------------------------------------------------- inspecteur
def intent_summary(it):
    if it is None: return None
    keep = ("type", "troops", "gold", "targetID", "target", "recipient", "requestor", "dst", "tile", "unit", "unitId", "unitID", "attackID", "action", "emoji")
    out = {k: it[k] for k in keep if k in it}
    if "unitIds" in it: out["unitIds"] = len(it["unitIds"])
    return out


def _units(st, typ=None): return {u["id"]: u for u in st.get("units") or [] if typ is None or u["type"] == typ}


def _verdict(it, pre, post):
    """-> (statut, effet observe ou None, explication). `pre`/`post` : etats state2 avant / apres la fenetre de decision."""
    k = it.get("type")
    if k == "spawn":
        if "self" in post and post["self"].get("spawned", True): return "accepte", {"apparu": True, "cases": post["self"].get("tiles")}, "joueur cree par le moteur"
        return "rejete", None, "le moteur n'a pas cree le joueur (apparition refusee)"
    if "self" not in pre or "self" not in post: return "inconnu", None, "etat de l'agent indisponible"
    ps, qs = pre["self"], post["self"]
    if k == "attack":
        tgt = it.get("targetID"); a0 = {a["id"]: a for a in pre.get("outgoingAttacks") or []}
        new = [a for a in post.get("outgoingAttacks") or [] if a["id"] not in a0 and a["target"] == tgt]
        if new: return "accepte", {"attaque": new[0]["id"], "troupes_demandees": it.get("troops"), "troupes_observees": sum(a["troops"] for a in new)}, "nouvelle attaque observee vers la cible (troupes restantes apres la fenetre)"
        more = [a for a in post.get("outgoingAttacks") or [] if a["id"] in a0 and a["target"] == tgt and a["troops"] > a0[a["id"]]["troops"]]
        if more: return "accepte", {"attaque": more[0]["id"], "troupes_demandees": it.get("troops"), "renfort_observe": more[0]["troops"] - a0[more[0]["id"]]["troops"]}, "renfort d'une attaque existante observe"
        return "inconnu", {"troupes_demandees": it.get("troops")}, "aucune attaque en cours vers la cible apres la fenetre (resolue, fusionnee ou refusee : indiscernable)"
    if k == "boat":
        b0 = _units(pre, "Transport"); nb = [u for i, u in _units(post, "Transport").items() if i not in b0]
        if nb: return "accepte", {"transport": nb[0]["id"], "position": [nb[0]["x"], nb[0]["y"]], "troupes_demandees": it.get("troops"), "bateaux": [ps.get("boats"), qs.get("boats")]}, "transport naval lance (troupes embarquees non exposees)"
        return "inconnu", {"troupes_demandees": it.get("troops"), "bateaux": [ps.get("boats"), qs.get("boats")]}, "aucun nouveau transport observe (arrive, refuse ou trajet impossible : indiscernable)"
    if k == "build_unit":
        u0 = _units(pre, it.get("unit")); nu = [u for i, u in _units(post, it.get("unit")).items() if i not in u0]
        if nu: return "accepte", {"unite": nu[0]["id"], "type": it.get("unit"), "position": [nu[0]["x"], nu[0]["y"]], "dG": qs["gold"] - ps["gold"]}, "nouvelle unite du type demande observee"
        return "inconnu", {"type": it.get("unit"), "dG": qs["gold"] - ps["gold"]}, "aucune nouvelle unite de ce type (refusee, detruite ou deja partie : indiscernable)"
    if k == "upgrade_structure":
        a, b = _units(pre).get(it.get("unitId")), _units(post).get(it.get("unitId"))
        if a and b and b["level"] > a["level"]: return "accepte", {"niveau": [a["level"], b["level"]]}, "niveau de la structure augmente"
        return "inconnu", None, "niveau inchange ou structure disparue"
    if k == "cancel_attack":
        post_a = {a["id"]: a for a in post.get("outgoingAttacks") or []}; a = post_a.get(it.get("attackID"))
        if a is None or a.get("retreating"): return "accepte", {"retraite": True}, "attaque terminee ou en retraite"
        return "inconnu", None, "attaque toujours active"
    if k in ("delete_unit", "cancel_boat"):
        uid = it.get("unitId", it.get("unitID"))
        if uid not in _units(post): return "accepte", {"unite_disparue": uid}, "unite absente apres la fenetre"
        return "inconnu", None, "unite toujours presente (retour en cours possible)"
    if k == "allianceRequest":
        r = it.get("recipient")
        if r in (qs.get("allies") or []) and r not in (ps.get("allies") or []): return "accepte", {"alliance": r}, "alliance formee (acceptee par l'autre joueur)"
        return "inconnu", None, "demande en attente ou refusee : non expose"
    if k == "breakAlliance":
        r = it.get("recipient")
        if r in (ps.get("allies") or []) and r not in (qs.get("allies") or []): return "accepte", {"alliance_rompue": r}, "alliance rompue"
        return "inconnu", None, "alliance inchangee"
    if k == "targetPlayer":
        if it.get("target") in (qs.get("targets") or []) and it.get("target") not in (ps.get("targets") or []): return "accepte", {"cible": it.get("target")}, "cible marquee"
        return "inconnu", None, "cible deja marquee avant, ou non visible dans l'etat"
    if k == "embargo":
        want = it.get("action") == "start"; p0 = {p["id"]: p for p in pre.get("players") or []}.get(it.get("targetID")); pl = {p["id"]: p for p in post.get("players") or []}.get(it.get("targetID"))
        if pl is not None and p0 is not None and bool(pl.get("embargoedByMe")) == want and bool(p0.get("embargoedByMe")) != want: return "accepte", {"embargo": it.get("action")}, "etat d'embargo change comme demande"
        return "inconnu", None, "joueur non liste, etat deja conforme avant, ou inchange"
    return "inconnu", None, "aucun effet observable pour ce type d'action dans l'etat expose par le moteur"


def inspect(sent, pre, post, ok=True, ended=None):
    """`sent` : [(type, ptr, param, intent|None)] tels qu'envoyes par Session.apply. Retourne (une entree par action, contexte de la fenetre)."""
    out = []
    for _t, _p, _x, it in sent:
        if it is None: out.append({"s": "non_transmis", "tx": 0, "why": STATUS["non_transmis"]}); continue
        if not ok: out.append({"s": "rejete", "tx": 1, "it": intent_summary(it), "why": "erreur moteur pendant la fenetre"}); continue
        try: s, fx, why = _verdict(it, pre or {}, post or {})
        except Exception as e: s, fx, why = "inconnu", None, f"analyse impossible : {type(e).__name__}"
        if ended and s == "inconnu": why += f" ; partie terminee ({ended}) pendant la fenetre"
        e = {"s": s, "tx": 1, "it": intent_summary(it), "why": why}
        if fx: e["fx"] = fx
        out.append(e)
    ctx = None
    if pre and post and "self" in pre and "self" in post:
        a, b = pre["self"], post["self"]; ctx = {"dT": b["troops"] - a["troops"], "dG": b["gold"] - a["gold"], "dC": b["tiles"] - a["tiles"]}
    return out, ctx
