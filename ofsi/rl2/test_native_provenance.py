"""STR-063/083 : provenance du binaire natif. Avant : `native_sha256` = None des que OFSI_NATIVE_PATH etait vide, meme si OFSI_NATIVE=1 chargeait le binaire par DEFAUT
(native/ofsi_kernels/ofsi_kernels.node, chemin de adapter/fast.mts) ; aucune trace d'un natif demande mais absent (repli TS silencieux).
Verifie : (1) voie par defaut (OFSI_NATIVE vide) : manifeste inchange (native_sha256 None, aucune cle ajoutee) ; (2) OFSI_NATIVE=1 sans chemin, binaire par defaut ABSENT : cle
`native_requested_missing` ; (3) binaire par defaut PRESENT (fichier factice cree puis supprime par le test) : son SHA-256 ; (4) OFSI_NATIVE_PATH explicite : son SHA-256 ; (5) reprise refusee
si le binaire change ; (6) [moteur] native_handshake : demande/charge/erreur reellement obtenus par le daemon (OFSI_NATIVE=1 avec un fichier invalide -> requested True, loaded False, erreur).
Usage : PYTHONPATH=. python ofsi/rl2/test_native_provenance.py [--no-engine]"""
import os, sys, json, hashlib, pathlib, tempfile, types
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import eval_resume as R

ROOT = pathlib.Path(__file__).resolve().parents[2]; DEF = ROOT / "native" / "ofsi_kernels" / "ofsi_kernels.node"


def prov(env):
    old = {k: os.environ.get(k) for k in env}
    try:
        for k, v in env.items(): (os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v))
        return R.perf_provenance()
    finally:
        for k, v in old.items(): (os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v))


def refused(m_old, m_new):
    d = pathlib.Path(tempfile.mkdtemp()); part, meta = d / "x.partial.jsonl", d / "x.meta.json"
    R.load_partial(part, meta, {"perf": m_old}); part.write_text(json.dumps({"spec": {"_id": 1}, "ok": 1}) + "\n")
    try: R.load_partial(part, meta, {"perf": m_new}); return False
    except R.ResumeRefused: return True


def main():
    base = prov({"OFSI_NATIVE": None, "OFSI_NATIVE_PATH": None})
    assert base["native_sha256"] is None and "native_requested_missing" not in base, "voie par defaut inchangee"
    created = False
    if not DEF.exists():
        miss = prov({"OFSI_NATIVE": "1", "OFSI_NATIVE_PATH": None})
        assert miss["native_sha256"] is None and miss["native_requested_missing"] == str(DEF), miss
        DEF.write_bytes(b"binaire factice de test\n"); created = True
    try:
        h = hashlib.sha256(DEF.read_bytes()).hexdigest(); dflt = prov({"OFSI_NATIVE": "1", "OFSI_NATIVE_PATH": None})
        assert dflt["native_sha256"] == h and "native_requested_missing" not in dflt, "hash du binaire PAR DEFAUT"
        if created:
            DEF.write_bytes(b"autre binaire\n"); dflt2 = prov({"OFSI_NATIVE": "1", "OFSI_NATIVE_PATH": None})
            assert dflt2["native_sha256"] != h and refused(dflt, dflt2), "reprise refusee si le binaire change"
    finally:
        if created: DEF.unlink()
    with tempfile.NamedTemporaryFile(suffix=".node", delete=False) as f: f.write(b"x"); p = f.name
    try:
        e = prov({"OFSI_NATIVE": "1", "OFSI_NATIVE_PATH": p}); assert e["native_sha256"] == hashlib.sha256(b"x").hexdigest()
    finally: os.unlink(p)
    print("PASS provenance native (defaut inchange, binaire par defaut absent/present, chemin explicite, reprise refusee)", flush=True)
    if "--no-engine" in sys.argv: return
    from ofsi.client import OFEnvProc
    pr = OFEnvProc()
    try: h0 = R.native_handshake(pr)
    finally: pr.close()
    assert h0 == {"requested": False, "loaded": False, "error": None}, h0
    with tempfile.NamedTemporaryFile(suffix=".node", delete=False) as f: f.write(b"pas un module N-API"); p = f.name
    os.environ["OFSI_NATIVE"] = "1"; os.environ["OFSI_NATIVE_PATH"] = p
    try:
        pr = OFEnvProc()
        try: h1 = R.native_handshake(pr)
        finally: pr.close()
    finally: os.environ.pop("OFSI_NATIVE"); os.environ.pop("OFSI_NATIVE_PATH"); os.unlink(p)
    assert h1["requested"] and not h1["loaded"] and h1["error"], h1
    print(f"PASS native_handshake moteur : defaut {h0} ; natif invalide -> requested True, loaded False, erreur « {h1['error'][:60]} »", flush=True)
    # (7) eval_big : la ligne de resultat porte l'etat natif REEL quand OFSI_NATIVE=1 (cle absente sinon) ; partie courte, professeur v5, graines de developpement 20 M
    import subprocess
    out = pathlib.Path(tempfile.mkdtemp())
    with tempfile.NamedTemporaryFile(suffix=".node", delete=False) as f: f.write(b"pas un module N-API"); p = f.name
    try:
        rows = {}
        for k, extra in (("defaut", {}), ("natif", {"OFSI_NATIVE": "1", "OFSI_NATIVE_PATH": p})):
            r = subprocess.run([sys.executable, "ofsi/rl2/eval_big.py", "--agent", "teacher5", "--maps", "Europe", "--bots", "20", "--games", "1", "--horizon", "3", "--workers", "1", "--seed0", "20000000", "--out", str(out / f"{k}.json")],
                               cwd=ROOT, capture_output=True, text=True, timeout=600, env={**os.environ, "PYTHONPATH": str(ROOT), **extra})
            assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]
            rows[k] = json.loads((out / f"{k}.json").read_text())["parties"][0]
    finally: os.unlink(p)
    assert "native" not in rows["defaut"] and rows["natif"]["native"]["requested"] and not rows["natif"]["native"]["loaded"], (rows["defaut"].get("native"), rows["natif"].get("native"))
    print(f"PASS eval_big : ligne de resultat avec etat natif reel ({rows['natif']['native']}) seulement si OFSI_NATIVE=1", flush=True)


if __name__ == "__main__":
    main()
