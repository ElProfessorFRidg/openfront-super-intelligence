"""Construit les EXE (PyInstaller, un fichier par produit) pour la plateforme COURANTE : Windows -> OFSI-*.exe, Linux -> OFSI-* (ELF). Pas de compilation croisee :
l'EXE Windows se construit sur Windows (CI : .github/workflows/exe.yml). Produit aussi SHA256SUMS.txt, build-info.json et un test de fumee de chaque binaire.
Usage : python -m distributed.exe.build [--out dist-exe] [--only Connect Setup ...] [--no-smoke]"""
import argparse, hashlib, json, os, pathlib, platform, shutil, subprocess, sys, tempfile, time
ROOT = pathlib.Path(__file__).resolve().parents[2]
PRODUCTS = ["Lite", "Connect", "Setup", "Manager", "Worker", "Updater"]
LITE_HIDDEN = ["distributed.exe.wizard", "distributed.exe.autostart", "distributed.exe.lite", "distributed.exe.remote", "distributed.exe.transfer", "distributed.exe.runtime", "distributed.exe.updater", "distributed.exe.supervisor", "distributed.exe.setupx", "distributed.common.protocol", "distributed.common.bundle", "distributed.common.ed25519", "distributed.exe.core", "distributed.exe.connect"]
HIDDEN = ["distributed.exe.connect", "distributed.exe.launchdiag", "distributed.exe.setupx", "distributed.exe.supervisor", "distributed.exe.manager", "distributed.exe.autostart", "distributed.exe.updater", "distributed.exe.runtime", "distributed.exe.remote", "distributed.exe.transfer", "distributed.exe.winservice", "distributed.exe.sbom", "distributed.exe.nativegui", "distributed.exe.wizard", "distributed.exe.secrets", "tkinter", "tkinter.ttk",
          "distributed.worker.worker", "distributed.worker.runners", "distributed.worker.hw", "distributed.worker.update_guard", "distributed.worker.games", "distributed.worker.gpu_watch", "distributed.worker.synthetic_task", "distributed.worker.selftest_task",
          "distributed.common.protocol", "distributed.common.bundle", "distributed.common.ed25519"]


def is_onedir(name): return os.name == "nt" and name == "Worker"       # un service Windows ne peut PAS etre un EXE onefile : le SCM est attache au processus parent du bootloader


DESCRIPTIONS = {"Setup": "Installation et configuration du worker OpenFront SI", "Worker": "Worker de calcul OpenFront SI", "Manager": "Gestionnaire local OpenFront SI",
                "Connect": "Connexion au coordinateur OpenFront SI", "Updater": "Mise a jour OpenFront SI", "Lite": "Amorceur OpenFront SI"}


def version_file(name, work):
    """Ressource de version Windows (editeur, produit, description, nom d'origine). Un EXE sans ces informations est juge plus suspect par les
    antivirus (heuristiques « fichier anonyme ») ; elles apparaissent aussi dans Proprietes > Details."""
    from distributed.exe import core
    v = [int(x) for x in (core.EXE_VERSION.split(".") + ["0", "0", "0"])[:4]]; vs = ".".join(map(str, v)); exe = f"OFSI-{name}.exe"
    txt = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={tuple(v)}, prodvers={tuple(v)}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040C04B0', [StringStruct('CompanyName', 'OpenFront Super Intelligence (projet open source)'),
    StringStruct('FileDescription', {DESCRIPTIONS.get(name, 'OpenFront SI')!r}), StringStruct('FileVersion', {vs!r}),
    StringStruct('InternalName', {('OFSI-' + name)!r}), StringStruct('LegalCopyright', 'Projet open source OpenFront SI'),
    StringStruct('OriginalFilename', {exe!r}), StringStruct('ProductName', 'OpenFront SI'), StringStruct('ProductVersion', {vs!r})])]),
    VarFileInfo([VarStruct('Translation', [1036, 1200])])])
"""
    f = pathlib.Path(work) / f"version_{name}.txt"; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(txt, encoding="utf-8"); return f


MANIFEST = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0" xmlns:asmv3="urn:schemas-microsoft-com:asm.v3">
  <assemblyIdentity type="win32" name="OpenFrontSI.{name}" version="{ver}" processorArchitecture="amd64"/>
  <description>{desc}</description>
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges>
    <requestedExecutionLevel level="asInvoker" uiAccess="false"/>
  </requestedPrivileges></security></trustInfo>
  <compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1"><application>
    <supportedOS Id="{{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}}"/>
    <supportedOS Id="{{1f676c76-80e1-4239-95bb-83d0f6d0da78}}"/>
  </application></compatibility>
  <asmv3:application><asmv3:windowsSettings xmlns:ws2="http://schemas.microsoft.com/SMI/2016/WindowsSettings">
    <ws2:longPathAware>true</ws2:longPathAware>
  </asmv3:windowsSettings></asmv3:application>
</assembly>
"""


def manifest_file(name, work):
    """Manifeste d'application Windows : execution SANS elevation (asInvoker), compatibilite Windows 10/11 declaree, chemins longs.
    Un programme qui declare ce qu'il est (comme tout logiciel installe proprement) est moins suspect pour les antivirus qu'un EXE muet ;
    asInvoker garantit aussi qu'il ne demande jamais les droits administrateur par heuristique d'installateur."""
    from distributed.exe import core
    v = ".".join((core.EXE_VERSION.split(".") + ["0", "0", "0"])[:4])
    f = pathlib.Path(work) / f"manifest_{name}.xml"; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(MANIFEST.format(name=name, ver=v, desc=DESCRIPTIONS.get(name, "OpenFront SI")), encoding="utf-8"); return f


def build_one(name, out, work):
    exe_name = f"OFSI-{name}"
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir" if is_onedir(name) else "--onefile", "--name", exe_name, "--distpath", str(out), "--workpath", str(work / name), "--specpath", str(work / name),
           "--paths", str(ROOT), "--console", "--exclude-module", "unittest", "--noupx"]                # UPX : compression typique des logiciels malveillants
    if os.name == "nt": cmd += ["--version-file", str(version_file(name, work)), "--manifest", str(manifest_file(name, work))]
    for h in HIDDEN if name != "Lite" else LITE_HIDDEN: cmd += ["--hidden-import", h]
    if name == "Lite":                                                                          # taille minimale : ni interface graphique, ni tests, ni pydoc/xml/sqlite
        for m in ("tkinter", "unittest", "pydoc", "xml", "sqlite3", "distutils", "lib2to3", "idlelib", "turtle", "curses", "pdb", "doctest", "distributed.exe.cli", "distributed.exe.manager", "distributed.exe.nativegui", "distributed.worker.worker"): cmd += ["--exclude-module", m]
    cmd += ["--add-data", f"{ROOT / 'distributed' / 'allowed_scripts.json'}{os.pathsep}distributed", "--add-data", f"{ROOT / 'requirements-lock.txt'}{os.pathsep}."]
    cmd.append(str(ROOT / "distributed" / "exe" / "entries" / f"ofsi_{name.lower()}.py"))
    subprocess.run(cmd, check=True, cwd=str(ROOT))
    return out / exe_name / (exe_name + ".exe") if is_onedir(name) else out / (exe_name + (".exe" if os.name == "nt" else ""))


def smoke(path):
    """Chaque binaire doit annoncer sa version sans Python/Node installes (l'environnement du test n'expose pas PYTHONPATH du projet)."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}; env["OFSI_NO_REEXEC"] = "1"
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    r = subprocess.run([str(path), "version", "--json"], capture_output=True, text=True, timeout=120, env=env, cwd=tempfile.gettempdir())
    info = json.loads(r.stdout); assert r.returncode == 0 and info["frozen"] is True, (path, r.stdout, r.stderr)
    return info


def full_setup(out, variant, secret_file=None, python_archive=None):
    """Full Setup hors ligne : ZIP = OFSI-Setup + bundle signe (roues, Node, moteur, cache npm) + scripts d'installation. Aucun telechargement a l'installation."""
    import zipfile
    from distributed.exe import runtime, sbom
    bdir = out / f"bundle-{variant}"; t = time.time()
    m = runtime.build_bundle(bdir, variant, secret_hex=(open(secret_file).read().strip() if secret_file else None), python_archive=python_archive)   # Python autonome embarque : les roues correspondent toujours
    (bdir.parent / f"bundle-{variant}.sbom.cdx.json").write_text(json.dumps(sbom.bundle_sbom(bdir), indent=1), encoding="utf-8")
    plat = f"{'windows' if os.name == 'nt' else 'linux'}-{platform.machine().lower().replace('amd64', 'x86_64')}"
    zname = out / f"OFSI-Full-Setup-{variant}-{plat}.zip"; setup = out / ("OFSI-Setup.exe" if os.name == "nt" else "OFSI-Setup")  # (inclus par la boucle ci-dessous)
    cmd = "OFSI-Setup.exe" if os.name == "nt" else "./OFSI-Setup"
    script = (f"@echo off\r\ncd /d %~dp0\r\n{cmd} install && {cmd} runtime install --variant {variant} --bundle bundle {'--allow-unsigned' if not m.get('signature') else ''} && echo Installation terminee.\r\n" if os.name == "nt"
              else f"#!/bin/sh\ncd \"$(dirname \"$0\")\" && {cmd} install && {cmd} runtime install --variant {variant} --bundle bundle {'--allow-unsigned' if not m.get('signature') else ''}\n")
    with zipfile.ZipFile(zname, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:                 # niveau 1 : les roues sont deja compressees, on gagne du temps
        for exe in sorted(out.glob("OFSI-*")):
            if exe.suffix.lower() in ("", ".exe") and exe.is_file(): z.write(exe, exe.name)           # les cinq EXE : `install` les place en A/B
            elif exe.is_dir() and not exe.name.startswith("OFSI-Full"):                                # EXE onedir (Worker sous Windows) : dossier complet
                for f in sorted(exe.rglob("*")):
                    if f.is_file(): z.write(f, f.relative_to(out).as_posix())
        for f in sorted(bdir.rglob("*")):
            if f.is_file(): z.write(f, "bundle/" + f.relative_to(bdir).as_posix())
        zi = zipfile.ZipInfo("install." + ("cmd" if os.name == "nt" else "sh")); zi.external_attr = 0o755 << 16; z.writestr(zi, script)
    shutil.rmtree(bdir, ignore_errors=True)
    return {"name": zname.name, "size": zname.stat().st_size, "sha256": hashlib.sha256(zname.read_bytes()).hexdigest(), "seconds": round(time.time() - t), "smoke": {"signed": bool(m.get("signature")), "files": len(m["files"])}}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="dist-exe"); ap.add_argument("--only", nargs="*", choices=PRODUCTS); ap.add_argument("--no-smoke", action="store_true")
    ap.add_argument("--python-archive", help="Full Setup : archive Python autonome (python-build-standalone, meme version que celle qui construit les roues) embarquee dans le bundle")
    ap.add_argument("--full-setup", nargs="*", metavar="VARIANT", help="construit aussi le(s) Full Setup hors ligne (ex: cpu, cu128) : bundle + OFSI-Setup dans un ZIP")
    ap.add_argument("--release-key", help="cle privee Ed25519 (hex) : produit aussi release/<plateforme>/ (index + manifeste signes + paquet) pour OFSI-Lite/Updater")
    ap.add_argument("--secret-key-file", help="cle privee Ed25519 (hex) pour signer les bundles")
    a = ap.parse_args(); out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True); work = pathlib.Path(tempfile.mkdtemp(prefix="ofsi_build_"))
    built = []
    try:
        for n in (a.only or PRODUCTS):
            t = time.time(); p = build_one(n, out, work); info = None if a.no_smoke else smoke(p)
            built.append({"name": p.relative_to(out).as_posix(), "size": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "seconds": round(time.time() - t), "smoke": info})
            print(f"{p.name}: {built[-1]['size'] // 1024} Kio", flush=True)
    finally: shutil.rmtree(work, ignore_errors=True)
    from distributed.exe import sbom
    exes = [out / b["name"] for b in built]
    (out / "sbom.cdx.json").write_text(json.dumps(sbom.exe_sbom(exes, ROOT), indent=1), encoding="utf-8"); (out / "THIRD_PARTY_NOTICES.txt").write_text(sbom.NOTICES, encoding="utf-8")
    if a.release_key:
        from distributed.exe import release
        print("release:", release.make_release(out, out / "release", open(a.release_key).read().strip()))
    for v in (a.full_setup or []): built.append(full_setup(out, v, a.secret_key_file, a.python_archive))
    (out / "SHA256SUMS.txt").write_text("".join(f"{b['sha256']}  {b['name']}\n" for b in built), encoding="utf-8")
    (out / "build-info.json").write_text(json.dumps({"platform": platform.platform(), "python": platform.python_version(), "machine": platform.machine(), "signed": False, "files": built}, indent=1), encoding="utf-8")
    print("EXE non signes (Authenticode absent) : SmartScreen/antivirus peuvent avertir ; verifier SHA256SUMS.txt.")


if __name__ == "__main__": main()
