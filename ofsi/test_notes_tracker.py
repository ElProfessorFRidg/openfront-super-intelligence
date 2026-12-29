"""Tests du suivi de STRATEGY_NOTES (ofsi/notes_tracker.py) sur un depot distant SIMULE (aucun reseau) : SHA valides, lecture integrale, detection des notes nouvelles ET modifiees,
aucune fusion de la branche de notes, statuts (repondre != resoudre), date UTC reelle, ecriture atomique, refus des valeurs invalides (cas reel : « FETCH_HEAD:docs/STRATEGY_NOTES.md » ecrit a la place d'un SHA)."""
import sys, os, re, json, subprocess, tempfile, pathlib, hashlib
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from ofsi import notes_tracker as T
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
def sh(cwd, *a): return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()
def note(i, corps="corps", date="2026-12-01"): return f"## {date} — STR-{i:03d} — Titre {i}\n\n{corps}\n\n"

tmp = pathlib.Path(tempfile.mkdtemp()); remote = tmp / "remote.git"; work = tmp / "work"; seeder = tmp / "seed"
sh(tmp, "init", "-q", "--bare", str(remote)); sh(tmp, "init", "-q", str(seeder)); sh(seeder, "config", "user.email", "t@t"); sh(seeder, "config", "user.name", "t")
sh(seeder, "checkout", "-q", "-b", "main-vl3jm6"); (seeder / "README").write_text("dev"); sh(seeder, "add", "-A"); sh(seeder, "commit", "-q", "-m", "dev"); sh(seeder, "remote", "add", "origin", str(remote)); sh(seeder, "push", "-q", "origin", "main-vl3jm6")
sh(seeder, "checkout", "-q", "-b", "review/strategy-notes"); (seeder / "docs").mkdir()
def publish(text, msg):
    (seeder / "docs" / "STRATEGY_NOTES.md").write_text(text, encoding="utf-8"); sh(seeder, "add", "-A"); sh(seeder, "commit", "-q", "-m", msg); sh(seeder, "push", "-q", "origin", "review/strategy-notes")
publish("# en-tete\n\n" + note(1) + note(2), "v1")
sh(tmp, "clone", "-q", "-b", "main-vl3jm6", str(remote), str(work)); sh(work, "config", "user.email", "t@t"); sh(work, "config", "user.name", "t")
head_dev = sh(work, "rev-parse", "HEAD"); branches_before = sh(work, "branch", "--list")
state = tmp / "state.json"
r1, n1 = T.check(work, state, save=True, now="2026-12-01T10:00:00Z")
check("SHA du commit et du blob : 40 hexa valides", T.valid_sha(r1["commit"]) and T.valid_sha(r1["blob"]))
check("le blob enregistre est le VRAI SHA du fichier distant (git hash-object)", r1["blob"] == sh(seeder, "hash-object", "docs/STRATEGY_NOTES.md"))
check("la date UTC enregistree est celle fournie/horloge (format ISO UTC)", json.loads(state.read_text())["consulte_le_utc"] == "2026-12-01T10:00:00Z" and re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", T.utc_now()))
check("notes nouvelles detectees au premier passage", r1["nouvelles"] == ["STR-001", "STR-002"] and r1["modifiees"] == [])
check("aucune fusion : HEAD et branches locales inchangees", sh(work, "rev-parse", "HEAD") == head_dev and sh(work, "branch", "--list") == branches_before)
r2, _ = T.check(work, state, save=True, now="2026-12-01T10:05:00Z"); check("deuxieme passage sans changement : rien de nouveau ni de modifie", r2["nouvelles"] == [] and r2["modifiees"] == [] and r2["inchangees"] == 2)
# statuts : repondre != resoudre
T.set_status("STR-001", "acceptee", state_path=state); k = json.loads(state.read_text())["notes"]["STR-001"]
check("avoir repondu (acceptee) ne rend PAS la note resolue", k["reponse_journal"] and not T.resolue(k))
try: T.set_status("STR-002", "validee_experimentalement", state_path=state); check("validee sans preuve refusee", False)
except ValueError: check("« validee_experimentalement » sans preuve refusee", True)
T.set_status("STR-002", "validee_experimentalement", preuves=["benchmarks/x.json"], state_path=state); check("validee + preuve : resolue", T.resolue(json.loads(state.read_text())["notes"]["STR-002"]))
# modification d'une note EXISTANTE + nouvelle note
publish("# en-tete\n\n" + note(1, "corps MODIFIE") + note(2) + note(3), "v2")
r3, n3 = T.check(work, state, save=True, now="2026-12-01T13:00:00Z")
check("modification d'une note existante detectee", r3["modifiees"] == ["STR-001"] and r3["nouvelles"] == ["STR-003"])
st = json.loads(state.read_text()); check("note repondue puis modifiee : marquee a_reverifier et plus resolue", st["notes"]["STR-001"]["a_reverifier"] is True and not T.resolue(st["notes"]["STR-001"]))
# lecture integrale (fichier volumineux)
big = "# en-tete\n\n" + "".join(note(i, "x" * 3000 + " é—") for i in range(1, 60)); publish(big, "gros")
r4, n4 = T.check(work, state, save=False); check("lecture INTEGRALE d'un fichier de > 150 Ko (59 notes, octets lus == taille du blob)", r4["octets"] > 150_000 and r4["notes_total"] == 59)
# SHA invalides refuses (cas reel du defaut)
check("une valeur comme « FETCH_HEAD:docs/STRATEGY_NOTES.md » n'est PAS un SHA valide", not T.valid_sha("FETCH_HEAD:docs/STRATEGY_NOTES.md") and not T.valid_sha("") and not T.valid_sha("abc123"))
# ecriture atomique : pas de fichier temporaire residuel
check("ecriture atomique : pas de .tmp residuel", not list(tmp.glob("*.tmp")))
# --- STR-025 : pending idempotent, CAS, preuves liees a la version, ID inconnu, doublons
publish("# en-tete\n\n" + note(1, "v1") + note(2, "v1"), "reset"); st2 = tmp / "state2.json"
r, _ = T.check(work, st2, save=True, now="2026-12-01T14:00:00Z")      # check --save, puis INCIDENT (aucune reponse) : les notes doivent rester a traiter
r, _ = T.check(work, st2, save=True, now="2026-12-01T14:05:00Z"); check("check --save puis incident : les notes NON traitees restent dans a_traiter (dump idempotent)", r["a_traiter"] == ["STR-001", "STR-002"] and r["nouvelles"] == [])
T.set_status("STR-001", "acceptee", preuves=["a.json"], state_path=st2); r, _ = T.check(work, st2, save=True, now="2026-12-01T14:10:00Z"); check("apres reponse : STR-001 n'est plus a traiter, STR-002 reste", r["a_traiter"] == ["STR-002"])
try: T.set_status("STR-999", "acceptee", state_path=st2); check("ID inconnu refuse", False)
except ValueError: check("ID inconnu refuse (pas de creation implicite)", True)
h_old = json.loads(st2.read_text())["notes"]["STR-001"]["hash"]
publish("# en-tete\n\n" + note(1, "v2 MODIFIEE") + note(2, "v1"), "modif"); r, _ = T.check(work, st2, save=True, now="2026-12-01T15:00:00Z"); check("note repondue puis modifiee : de nouveau a traiter", "STR-001" in r["a_traiter"] and r["modifiees"] == ["STR-001"])
try: T.set_status("STR-001", "acceptee", state_path=st2); check("a_reverifier sans --hash refuse", False)
except ValueError: check("note a REVERIFIER : exige l'empreinte analysee (--hash)", True)
try: T.set_status("STR-001", "acceptee", state_path=st2, hash_analyse=h_old); check("hash analyse obsolete refuse", False)
except ValueError: check("CAS : empreinte analysee obsolete (note modifiee pendant le traitement) refusee", True)
h_new = json.loads(st2.read_text())["notes"]["STR-001"]["hash"]; T.set_status("STR-001", "rejetee", state_path=st2, hash_analyse=h_new)
k = json.loads(st2.read_text())["notes"]["STR-001"]; check("revalidation avec ANCIENNES preuves seulement : la nouvelle revision n'est PAS resolue", not T.resolue(k) and k["statut"] == "rejetee")
T.set_status("STR-001", "rejetee", preuves=["b.json"], state_path=st2, hash_analyse=h_new); check("preuve liee a la version actuelle : resolue", T.resolue(json.loads(st2.read_text())["notes"]["STR-001"]))
# --- ID en double (cas reel du 21/12 : deux STR-157) : signale, mais toutes les notes restent lisibles et suivies separement
publish("# en-tete\n\n" + note(1) + note(1, "doublon") + note(2), "dup"); st3 = tmp / "state3.json"
try: r, n = T.check(work, st3, save=True, now="2026-12-01T16:00:00Z")
except RuntimeError as e: print("  ", e); r, n = {}, {}
check("ID en double : aucune note perdue, la 1re garde son ID", r.get("nouvelles") == ["STR-001", "STR-001~2", "STR-002"] and "doublon" in n["STR-001~2"]["corps"] and "doublon" not in n["STR-001"]["corps"])
check("ID en double : signale dans le rapport", r.get("ids_en_double") == ["STR-001"])
if n:
    T.set_status("STR-001", "acceptee", state_path=st3); r, _ = T.check(work, st3, save=True, now="2026-12-01T16:05:00Z")
    check("repondre a l'une ne repond pas a l'autre, aucune fausse modification", r["a_traiter"] == ["STR-001~2", "STR-002"] and r["modifiees"] == [])
else: check("repondre a l'une ne repond pas a l'autre, aucune fausse modification", False)
print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
