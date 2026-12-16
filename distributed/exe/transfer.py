"""Telechargement robuste : reprise (Range), SHA-256 en flux, debit limite, nouvelles tentatives avec backoff + jitter + Retry-After, routes autorisees (memes regles que
le worker : proxy explicite / variables / proxy systeme / direct), ecriture atomique (.part -> os.replace), controle d'espace disque avant et file:// pour un cache local autorise.
Telechargements independants en parallele (download_many). Jamais de TLS desactive."""
import hashlib, os, pathlib, random, shutil, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from distributed.exe import connect, core

CHUNK = 1 << 20
RETRY_CODES = {408, 425, 429, 500, 502, 503, 504}


class TransferError(Exception):
    def __init__(self, code, msg): super().__init__(msg); self.code = code


def _opener(proxy, cafile):
    import ssl
    handlers = []
    if cafile: handlers.append(urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=cafile)))
    if proxy: handlers.append(urllib.request.ProxyHandler({} if proxy == "none" else {"http": proxy, "https": proxy}))
    return urllib.request.build_opener(*handlers)


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(CHUNK), b""): h.update(c)
    return h.hexdigest()


def download(url, dest, sha256=None, size=None, proxy="", cafile=None, limit_bps=0, timeout=60, retries=6, progress=None, sleep=time.sleep, allow_system_proxy=True, env=None):
    """Telecharge `url` vers `dest` (atomique). Retourne {'path','size','sha256','resumed','attempts'}. Leve TransferError(code) : TR_HASH, TR_SIZE, TR_DISK, TR_HTTP_<n>, TR_NET."""
    dest = pathlib.Path(dest); dest.parent.mkdir(parents=True, exist_ok=True); part = dest.with_name(dest.name + ".part")
    if dest.exists() and sha256 and file_sha256(dest) == sha256: return {"path": str(dest), "size": dest.stat().st_size, "sha256": sha256, "resumed": False, "attempts": 0, "cached": True}
    sp = urllib.parse.urlsplit(url)
    if sp.scheme == "file" or not sp.scheme or (len(sp.scheme) == 1):                       # fichier local / cache autorise (une lettre = lecteur Windows)
        src = pathlib.Path(urllib.request.url2pathname(sp.path)) if sp.scheme == "file" else pathlib.Path(url)
        if not src.is_file(): raise TransferError("TR_NET", f"source introuvable : {src}")
        _space(dest.parent, src.stat().st_size); shutil.copyfile(src, part)
        return _finish(part, dest, sha256, size, False, 1)
    if sp.scheme not in ("http", "https"): raise TransferError("TR_NET", f"schema non supporte : {sp.scheme}")
    routes = [("explicit", proxy)] if proxy else connect.candidate_routes(url, "", allow_system_proxy, env)
    ri, attempts, delay, resumed = 0, 0, 1.0, False
    last = None
    while attempts <= retries:
        attempts += 1
        have = part.stat().st_size if part.exists() else 0
        req = urllib.request.Request(url, headers={"User-Agent": "ofsi-exe/2", **({"Range": f"bytes={have}-"} if have else {})})
        try:
            with _opener(routes[ri][1] if routes[ri][1] != "none" else "none", cafile).open(req, timeout=timeout) as r:
                total = None
                if r.status == 206 and have:
                    resumed = True; mode = "ab"
                    cr = r.headers.get("Content-Range", ""); total = int(cr.rsplit("/", 1)[-1]) if "/" in cr and cr.rsplit("/", 1)[-1].isdigit() else None
                else:
                    mode = "wb"; have = 0                                                    # le serveur ignore Range : on repart de zero
                    cl = r.headers.get("Content-Length"); total = int(cl) if cl and cl.isdigit() else None
                total = total or size
                if total: _space(dest.parent, total - have)
                t0 = time.time(); got = 0
                with open(part, mode) as f:
                    for chunk in iter(lambda: r.read(CHUNK), b""):
                        f.write(chunk); got += len(chunk)
                        if progress: progress(have + got, total)
                        if limit_bps:
                            ahead = got / limit_bps - (time.time() - t0)
                            if ahead > 0: sleep(ahead)
                if total and part.stat().st_size < total: raise OSError("connexion coupee avant la fin")
            return _finish(part, dest, sha256, size, resumed, attempts)
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 416:                                                                # Range invalide : le .part est suspect, repartir de zero
                part.unlink(missing_ok=True); continue
            if e.code == 407: raise TransferError("TR_HTTP_407", "le proxy exige une authentification (407)")
            if e.code not in RETRY_CODES: raise TransferError(f"TR_HTTP_{e.code}", f"HTTP {e.code} pour {core.redact_url(url)}")
            ra = e.headers.get("Retry-After", "") if e.headers else ""
            d = float(ra) if ra.isdigit() else delay
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            last = e; d = delay
            if len(routes) > 1: ri = (ri + 1) % len(routes)                                  # route suivante autorisee (comme le worker)
        sleep(min(60.0, d) * (0.8 + 0.4 * random.random())); delay = min(delay * 2, 60)
    raise TransferError("TR_NET", f"echec apres {attempts} tentatives : {core.redact_url(str(last))[:200]}")


def _space(d, need):
    free = shutil.disk_usage(d).free
    if need and free < need + (64 << 20): raise TransferError("TR_DISK", f"espace disque insuffisant : {free >> 20} Mo libres, {need >> 20} Mo necessaires")


def _finish(part, dest, sha256, size, resumed, attempts):
    n = part.stat().st_size
    if size is not None and n != size: part.unlink(missing_ok=True); raise TransferError("TR_SIZE", f"taille {n} != {size}")
    h = file_sha256(part)
    if sha256 and h != sha256.lower(): part.unlink(missing_ok=True); raise TransferError("TR_HASH", f"empreinte invalide pour {dest.name}")     # le fichier corrompu est jete : prochain essai repart de zero
    os.replace(part, dest)
    return {"path": str(dest), "size": n, "sha256": h, "resumed": resumed, "attempts": attempts}


def download_many(items, workers=4, **kw):
    """items : liste de dicts {url, dest, sha256?, size?}. Retourne les resultats dans l'ordre ; la premiere erreur est levee apres la fin des autres."""
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(items) or 1))) as ex:
        futs = [ex.submit(download, i["url"], i["dest"], i.get("sha256"), i.get("size"), **kw) for i in items]
        res, err = [], None
        for f in futs:
            try: res.append(f.result())
            except Exception as e: err = err or e; res.append(None)
    if err: raise err
    return res
