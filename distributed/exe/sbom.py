"""SBOM (CycloneDX 1.5 JSON) et avis de licences pour les EXE et les bundles hors ligne. Generation deterministe, sans reseau.
Limite honnete : la liste vient des metadonnees reelles (Python, PyInstaller, noms/versions/empreintes des roues) ; elle n'est PAS une analyse de licences : verifier les licences des paquets du bundle avant redistribution."""
import hashlib, json, pathlib, platform, re, subprocess, sys
from distributed.exe import core


def _git(root):
    try: return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(root), capture_output=True, text=True, timeout=10).stdout.strip() or "unknown"
    except Exception: return "unknown"


def exe_sbom(exe_files, root):
    try: import PyInstaller; pyi = PyInstaller.__version__
    except Exception: pyi = "unknown"
    comps = [{"type": "application", "name": "python", "version": platform.python_version(), "licenses": [{"license": {"id": "Python-2.0"}}], "description": "interpreteur embarque dans chaque EXE"},
             {"type": "library", "name": "pyinstaller", "version": pyi, "licenses": [{"license": {"id": "GPL-2.0-or-later WITH Bootloader-exception"}}], "description": "bootloader embarque ; l'exception autorise la redistribution du programme empaquete"}]
    for f in exe_files:
        f = pathlib.Path(f); comps.append({"type": "file", "name": f.name, "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(f.read_bytes()).hexdigest()}]})
    return {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
            "metadata": {"component": {"type": "application", "name": "openfront-si-exe", "version": core.EXE_VERSION, "properties": [{"name": "git.commit", "value": _git(root)}, {"name": "signed", "value": "false"}]}}, "components": comps}


def bundle_sbom(bdir):
    bdir = pathlib.Path(bdir); comps = []
    for w in sorted((bdir / "wheels").glob("*.whl")) if (bdir / "wheels").is_dir() else []:
        m = re.match(r"([A-Za-z0-9_.]+)-([0-9][^-]*)-", w.name)
        comps.append({"type": "library", "name": (m.group(1) if m else w.stem).replace("_", "-"), "version": m.group(2) if m else "?", "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(w.read_bytes()).hexdigest()}], "purl": f"pkg:pypi/{(m.group(1) if m else w.stem).lower()}@{m.group(2) if m else ''}"})
    for f in sorted((bdir / "node").glob("*")) if (bdir / "node").is_dir() else []: comps.append({"type": "application", "name": "nodejs", "version": f.name.split("-")[1].lstrip("v"), "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(f.read_bytes()).hexdigest()}], "licenses": [{"license": {"id": "MIT"}}]})
    for f in sorted((bdir / "engine").glob("*")) if (bdir / "engine").is_dir() else []: comps.append({"type": "library", "name": "openfrontio", "version": f.name.split(".")[0], "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(f.read_bytes()).hexdigest()}]})
    return {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1, "metadata": {"component": {"type": "application", "name": "openfront-si-bundle"}}, "components": comps}


NOTICES = """OpenFront SI - avis de composants tiers (EXE)
Python (PSF License 2.0) - interpreteur embarque.
PyInstaller (GPL-2.0-or-later avec exception de bootloader) - le programme empaquete n'est pas soumis a la GPL ; voir https://pyinstaller.org/en/stable/license.html
Les bundles hors ligne (Full Setup) contiennent d'autres composants (PyTorch, NumPy, Node.js, moteur OpenFront...) sous leurs propres licences : voir bundle-sbom.json et verifier avant redistribution.
"""
