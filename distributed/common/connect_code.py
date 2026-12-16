"""Code de connexion : UNE seule chaine a coller (ou a mettre dans le nom de l'EXE) qui contient tout ce qu'un PC doit savoir pour rejoindre le coordinateur :
adresse du serveur, jeton d'enrolement, cle publique de signature des versions et (facultatif) adresse des mises a jour.

Format : `OFSI1-<base64url(JSON compact)>-<crc32 hex, 8 car.>`. Le CRC detecte une faute de frappe ou un copier-coller tronque (ce n'est PAS une
protection : le code contient le jeton d'enrolement, il se transmet comme un mot de passe et se revoque dans Administration).
Le meme algorithme existe en JavaScript (web/js/operator.js) ; un test verifie que les deux produisent exactement le meme code."""
import base64, json, re, zlib

PREFIX = "OFSI1-"
RX = re.compile(r"OFSI1-[A-Za-z0-9_\-]{16,2000}-[0-9a-f]{8}")


class CodeError(ValueError): pass


def encode(url, token, public_key="", releases=""):
    if not (isinstance(url, str) and url.startswith(("https://", "http://"))): raise CodeError("adresse du serveur invalide")
    if not token: raise CodeError("jeton d'enrolement manquant")
    d = {"u": url.rstrip("/"), "t": token}
    if public_key: d["k"] = public_key
    if releases: d["r"] = releases.rstrip("/")
    raw = json.dumps(d, separators=(",", ":"), ensure_ascii=True).encode()
    body = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    return f"{PREFIX}{body}-{zlib.crc32(body.encode()) & 0xffffffff:08x}"


def decode(code):
    code = (code or "").strip()
    m = RX.search(code)
    if not m: raise CodeError("ce n'est pas un code de connexion OpenFront SI (il commence par OFSI1-)")
    body, crc = m.group(0)[len(PREFIX):].rsplit("-", 1)
    if f"{zlib.crc32(body.encode()) & 0xffffffff:08x}" != crc: raise CodeError("code de connexion incomplet ou modifie (verifiez le copier-coller)")
    try: d = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (ValueError, TypeError): raise CodeError("code de connexion illisible")
    if not isinstance(d, dict) or not isinstance(d.get("u"), str) or not d["u"].startswith(("https://", "http://")) or not isinstance(d.get("t"), str) or not d["t"]:
        raise CodeError("code de connexion incomplet (adresse ou jeton absent)")
    return {"url": d["u"], "token": d["t"], "public_key": d.get("k", "") if isinstance(d.get("k"), str) else "", "releases": d.get("r", "") if isinstance(d.get("r"), str) else ""}


def find(*texts):
    """Cherche un code dans des textes (nom de l'EXE telecharge, variable d'environnement, fichier). Retourne le dict decode ou None."""
    for t in texts:
        if not t: continue
        m = RX.search(str(t))
        if m:
            try: return decode(m.group(0))
            except CodeError: continue
    return None
