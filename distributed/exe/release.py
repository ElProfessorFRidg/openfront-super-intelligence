"""Production d'une release des EXE pour OFSI-Lite / OFSI-Updater : <out>/<plateforme>/{stable.json (index signe), manifest-<v>.json (signe), OFSI-Release-<v>.zip}.
Hebergeable tel quel (dossier HTTPS, GitHub Release privee, miroir local, cle USB). Aucune cle privee dans le depot : fournie par --secret-key-file."""
import hashlib, json, pathlib, time, zipfile
from distributed.common import bundle as B
from distributed.exe import core, updater, transfer


def make_release(dist, out, secret_hex, channel="stable", version=None, sequence=None, rollout=100, notes="", days=365):
    dist = pathlib.Path(dist); version = version or core.EXE_VERSION; plat = updater.platform_tag(); out = pathlib.Path(out) / plat; out.mkdir(parents=True, exist_ok=True)
    files = {}
    for p in sorted(dist.glob("OFSI-*")):
        if p.name.startswith("OFSI-Full") or p.name.startswith("OFSI-Release"): continue
        if p.is_file() and p.suffix.lower() in ("", ".exe"): files[p.name] = p
        elif p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file(): files[f.relative_to(dist).as_posix()] = f
    if not files: raise RuntimeError(f"aucun EXE OFSI-* dans {dist}")
    pkg = out / f"OFSI-Release-{version}.zip"
    with zipfile.ZipFile(pkg, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for n, f in files.items(): z.write(f, n)
    entry = next(n for n in files if n.startswith("OFSI-Connect"))
    m = {"product": updater.PRODUCT, "version": version, "channel": channel, "platform": plat, "protocol_min": core.PROTOCOL, "protocol_max": core.PROTOCOL, "entry": entry,
         "files": [{"name": n, "sha256": transfer.file_sha256(f), "size": f.stat().st_size, **({"exec": True} if f.suffix.lower() in ("", ".exe") and "/" not in n or n.endswith(".exe") else {})} for n, f in files.items()],
         "package_sha256": transfer.file_sha256(pkg), "notes": notes}
    mp = out / f"manifest-{version}.json"; core.write_json_atomic(mp, B.sign_manifest(m, secret_hex))
    idx = {"product": updater.PRODUCT, "channel": channel, "sequence": int(sequence if sequence is not None else time.time()), "issued": time.time(), "expires": time.time() + days * 86400, "version": version,
           "manifest": mp.name, "package": pkg.name, "size": pkg.stat().st_size, "rollout": {"percent": rollout, "salt": version}, "notes": notes}
    core.write_json_atomic(out / f"{channel}.json", B.sign_manifest(idx, secret_hex))
    return {"dir": str(out), "package": pkg.name, "files": len(files), "version": version, "platform": plat}
