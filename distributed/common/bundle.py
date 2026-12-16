"""Bundles de code versionnes et signes.

Un bundle = `git archive` d'un commit PRECIS (code uniquement : sans runs/, data/, benchmarks/, reports/ -> ~1-2 Mo), gzip deterministe,
SHA-256, manifeste {commit, compat, bundle_sha256, ...} signe en Ed25519 par l'operateur. Le worker n'execute QUE des bundles dont la signature
est valide pour la cle publique epinglee dans sa config, et dont le SHA-256 correspond au manifeste signe. Le code reste reference par son commit GitHub."""
import gzip, hashlib, io, json, re, subprocess, tarfile, time, pathlib
from . import ed25519
from .protocol import COMPAT_FILES, canonical

EXCLUDE = ["runs", "data", "benchmarks", "reports", "perf/out", "vendor", "tools", ".github", "portable-windows"]


def _git(repo, *args, binary=False):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True)
    return r.stdout if binary else r.stdout.decode()


def _show(repo, commit, path):
    try: return _git(repo, "show", f"{commit}:{path}", binary=True)
    except subprocess.CalledProcessError: return None


def compat_of(repo, commit):
    """Cles de compatibilite d'un commit (empreintes du contenu des fichiers concernes ; 'absent' si un fichier n'existe pas)."""
    out = {}
    sh = _show(repo, commit, "ofsi.sh") or b""
    m = re.search(rb'ENGINE_COMMIT="([0-9a-f]{40})"', sh); out["engine"] = m.group(1).decode()[:12] if m else "absent"
    for key, files in COMPAT_FILES.items():
        h = hashlib.sha256()
        for f in files:
            c = _show(repo, commit, f); h.update(f.encode() + b"\0" + (c if c is not None else b"<absent>") + b"\0")
        out[key] = h.hexdigest()[:12]
    return out


def build(repo, commit="HEAD", out_dir=".", notes=""):
    """Construit bundle + manifeste (non signe). Retourne (chemin_bundle, manifeste)."""
    repo = pathlib.Path(repo); commit = _git(repo, "rev-parse", commit).strip()
    tree = set(_git(repo, "ls-tree", "--name-only", commit).split())
    paths = [p for p in sorted(tree) if p not in EXCLUDE and not p.endswith(".done")]
    tar_bytes = _git(repo, "archive", "--format=tar", commit, "--", *paths, binary=True)
    # gzip deterministe : mtime=0, pas de nom de fichier -> meme commit = meme SHA-256
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0, filename="") as g: g.write(tar_bytes)
    data = buf.getvalue(); sha = hashlib.sha256(data).hexdigest()
    out = pathlib.Path(out_dir); out.mkdir(parents=True, exist_ok=True); bp = out / f"bundle_{commit[:12]}.tar.gz"; bp.write_bytes(data)
    subject = _git(repo, "log", "-1", "--format=%s", commit).strip()
    manifest = {"version": commit[:12], "commit": commit, "subject": subject[:200], "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "bundle_sha256": sha, "size": len(data), "compat": compat_of(repo, commit), "paths": paths, "notes": notes}
    return bp, manifest


def sign_manifest(manifest, secret_hex):
    m = {k: v for k, v in manifest.items() if k != "signature"}
    return {**m, "signature": ed25519.sign(bytes.fromhex(secret_hex), canonical(m)).hex()}


def verify_manifest(manifest, public_hex):
    m = {k: v for k, v in manifest.items() if k != "signature"}
    try: return ed25519.verify(bytes.fromhex(public_hex), canonical(m), bytes.fromhex(manifest.get("signature", "")))
    except ValueError: return False


def safe_extract(bundle_path, dest):
    """Extraction tar securisee : refuse chemins absolus, '..', liens symboliques/materiels et fichiers speciaux."""
    dest = pathlib.Path(dest).resolve(); dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(bundle_path, "r:gz") as t:
        for m in t.getmembers():
            target = (dest / m.name).resolve()
            if m.name.startswith(("/", "\\")) or ".." in pathlib.PurePosixPath(m.name).parts or not str(target).startswith(str(dest)):
                raise ValueError(f"chemin interdit dans le bundle : {m.name}")
            if not (m.isfile() or m.isdir()): continue                     # pas de liens ni de fichiers speciaux
            if m.isdir(): target.mkdir(parents=True, exist_ok=True); continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with t.extractfile(m) as src, open(target, "wb") as f: f.write(src.read())
