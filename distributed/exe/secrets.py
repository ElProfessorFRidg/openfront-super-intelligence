"""Protection des secrets au repos. Windows : DPAPI (CryptProtectData), portee LocalMachine pour un service / CurrentUser sinon ; Linux : base64 + fichier 0600 (pas de chiffrement :
meme niveau que ssh/gnupg, documente). Format stocke : "dpapi-user:<b64>", "dpapi-machine:<b64>" ou "plain:<b64>". Jamais journalise."""
import base64, ctypes, os, pathlib
from distributed.exe import core


class _Blob(ctypes.Structure): _fields_ = [("cbData", ctypes.c_ulong), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data, protect, machine):
    crypt = ctypes.windll.crypt32; kern = ctypes.windll.kernel32
    b = _Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char))); out = _Blob()
    flags = 0x4 if machine else 0                                              # CRYPTPROTECT_LOCAL_MACHINE
    fn = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    ok = fn(ctypes.byref(b), None, None, None, None, flags | 0x1, ctypes.byref(out))        # 0x1 = UI_FORBIDDEN
    if not ok: raise OSError("DPAPI : operation refusee (autre compte/machine ?)")
    try: return ctypes.string_at(out.pbData, out.cbData)
    finally: kern.LocalFree(out.pbData)


def protect(secret, machine=False):
    raw = secret.encode("utf-8")
    if core.IS_WINDOWS: return ("dpapi-machine:" if machine else "dpapi-user:") + base64.b64encode(_dpapi(raw, True, machine)).decode()
    return "plain:" + base64.b64encode(raw).decode()


def reveal(value):
    """Valeur en clair ; une chaine sans prefixe connu est rendue telle quelle (configurations existantes)."""
    if not isinstance(value, str) or ":" not in value: return value
    kind, _, b64 = value.partition(":")
    if kind == "plain": return base64.b64decode(b64).decode("utf-8")
    if kind in ("dpapi-user", "dpapi-machine"):
        if not core.IS_WINDOWS: raise OSError("secret DPAPI illisible hors Windows")
        return _dpapi(base64.b64decode(b64), False, kind == "dpapi-machine").decode("utf-8")
    return value


def is_protected(value): return isinstance(value, str) and value.split(":", 1)[0] in ("plain", "dpapi-user", "dpapi-machine")


def restrict_file(path):
    """Fichier lisible par le seul proprietaire (0600) ; Windows : heritage retire, acces proprietaire + SYSTEM + Administrateurs."""
    p = pathlib.Path(path)
    if core.IS_WINDOWS:
        import subprocess
        from distributed.common.protocol import hidden_kwargs
        subprocess.run(["icacls.exe", str(p), "/inheritance:r", "/grant:r", "*S-1-5-18:F", "*S-1-5-32-544:F", f"{os.environ.get('USERNAME', 'CREATOR OWNER')}:F"], capture_output=True, **hidden_kwargs())
    else: p.chmod(0o600)
