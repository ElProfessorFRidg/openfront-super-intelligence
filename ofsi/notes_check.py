"""Consulte docs/STRATEGY_NOTES.md (branche review/strategy-notes) SANS fusionner la branche : compare le SHA du fichier a celui memorise dans docs/strategy_notes_state.json,
affiche les NOUVELLES lignes (diff par rapport a la derniere copie locale) et met l'etat a jour avec --update. Usage : python ofsi/notes_check.py [--update]"""
import sys, json, base64, subprocess, pathlib, difflib
ROOT = pathlib.Path(__file__).resolve().parents[1]; ST = ROOT / "docs" / "strategy_notes_state.json"; CACHE = pathlib.Path("/tmp/strategy_notes_last.md")
REPO, BR, FILE = "ElProfessorFRidg/openfront-super-intelligence", "review/strategy-notes", "docs/STRATEGY_NOTES.md"


def main():
    st = json.loads(ST.read_text(encoding="utf-8"))
    # git fetch (lecture seule, SANS fusion) : l'API contents peut servir une version en retard
    f = subprocess.run(["git", "fetch", "-q", "origin", BR], cwd=ROOT, capture_output=True, text=True)
    if f.returncode: print("ERREUR git fetch :", f.stderr[:200]); return 2
    txt = subprocess.run(["git", "show", f"FETCH_HEAD:{FILE}"], cwd=ROOT, capture_output=True, text=True).stdout
    m = {"sha": subprocess.run(["git", "rev-parse", f"FETCH_HEAD:{FILE}"], cwd=ROOT, capture_output=True, text=True).stdout.strip()}
    if m["sha"] == st["dernier_sha_fichier_consulte"]: print(f"inchange (SHA fichier {m['sha'][:8]}, {len(txt)} caracteres)"); return 0
    old = CACHE.read_text(encoding="utf-8") if CACHE.exists() else ""
    print(f"NOUVEAU contenu : SHA {st['dernier_sha_fichier_consulte'][:8]} -> {m['sha'][:8]}")
    new = [l for l in difflib.unified_diff(old.splitlines(), txt.splitlines(), lineterm="", n=0) if l.startswith("+") and not l.startswith("+++")] if old else txt.splitlines()
    print("\n".join(new[:200]))
    CACHE.write_text(txt, encoding="utf-8")
    if "--update" in sys.argv:
        st["dernier_sha_fichier_consulte"] = m["sha"]; st["consulte_le_utc"] = __import__("time").strftime("%Y-%m-%dT%H:%M:%SZ", __import__("time").gmtime()); ST.write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8"); print("etat mis a jour")
    return 1


if __name__ == "__main__":
    sys.exit(main())
