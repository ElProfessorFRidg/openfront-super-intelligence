"""Utilitaires HTTP communs (loopback uniquement, aucune dependance externe)."""
import json, pathlib, mimetypes
STATIC = pathlib.Path(__file__).resolve().parent / "static"
MIME = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png"}


def send(h, code, body, ctype="application/json", extra=None):
    b = body if isinstance(body, (bytes, bytearray)) else body.encode("utf-8")
    h.send_response(code); h.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text") or ctype == "application/json" else "")); h.send_header("Content-Length", str(len(b))); h.send_header("Cache-Control", "no-store")
    for k, v in (extra or {}).items(): h.send_header(k, str(v))
    h.end_headers()
    try: h.wfile.write(b)
    except (BrokenPipeError, ConnectionResetError): pass


def serve_static(h, path):
    rel = "index.html" if path in ("/", "") else path.lstrip("/")
    f = (STATIC / rel).resolve()
    try: f.relative_to(STATIC.resolve())
    except ValueError: return send(h, 403, '{"error":"interdit"}')
    if not f.is_file(): return send(h, 404, '{"error":"introuvable"}')
    send(h, 200, f.read_bytes(), MIME.get(f.suffix, "application/octet-stream"))


def read_json(h, limit=1 << 20):
    n = int(h.headers.get("Content-Length", "0") or 0)
    if n > limit: raise ValueError("corps trop gros")
    return json.loads(h.rfile.read(n) or b"{}")


def ckpt_profile(path):
    """Profil d'observation exige par un checkpoint, lu dans SON architecture (`arch.n_players`, `arch.agg`; formes du state_dict pour les anciens checkpoints). Verifie le SHA-256 (ckpt.load).
    Retourne {n_players, agg, env:{OFSI_OBS, OFSI_N_PLAYERS, OFSI_AGG}, arch}. N'importe PAS ofsi.rl2.space."""
    import sys
    sys.path.insert(0, str(STATIC.parents[2]))
    from ofsi.rl2 import ckpt as C
    pay = C.load(str(path)); arch = {**C.arch_from_state(pay["model"]), **(pay.get("arch") or {})}
    n, agg = int(arch["n_players"]), bool(arch["agg"])
    obs = "v3" if (n == 64 and agg) else "v2"                    # v3 = 64 joueurs + resume agrege ; v2 = 24 (historique). Toute autre combinaison est forcee explicitement par N_PLAYERS/AGG.
    return {"n_players": n, "agg": agg, "arch": arch, "env": {"OFSI_OBS": obs, "OFSI_N_PLAYERS": str(n), "OFSI_AGG": "1" if agg else "0"}}
