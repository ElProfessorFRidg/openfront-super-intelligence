"""OBSOLETE : remplace par `ofsi/notes_tracker.py` (SHA reels, lecture integrale, notes modifiees, statuts). Conserve uniquement pour rediriger."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from ofsi.notes_tracker import main
if __name__ == "__main__":
    sys.argv = [sys.argv[0], "check", "--save"] + sys.argv[1:]; main()
