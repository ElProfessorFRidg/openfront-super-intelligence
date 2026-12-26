"""STR-083 §D : cas de test demandes par la note pour le suivi par sous-exigence (ofsi/proof_check.py) : fiche vide, test unitaire seul, prototype, sous-partie differee,
preuve d'ancienne version (perimee), chemin absent, rapport negatif, validation reelle ; plus : symbole absent des lignes citees, id duplique, note inconnue, gain sans pre-enregistrement.
Tout se passe dans un dossier temporaire (le depot n'est pas modifie). Usage : PYTHONPATH=. python ofsi/test_proof_check.py"""
import sys, json, pathlib, tempfile, subprocess
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from ofsi import proof_check as P

d = pathlib.Path(tempfile.mkdtemp()); (d / "code.py").write_text("def f():\n    return 1\n# MARQUEUR\n"); (d / "prereg.md").write_text("plan\n"); (d / "rapport_negatif.json").write_text("{}")
NOTES = {"STR-001", "STR-002"}
def chk(e): return P.check_entry(e, NOTES, set(), d)
T = {"commande": "python t.py", "resultat": "PASS 3/3"}
# fiche vide : niveau prevue sans preuve -> acceptee (rien n'est revendique) ; mais « code » sans preuve -> erreur
assert chk({"id": "STR-001.A", "niveau": "prevue", "texte": "x"}) == ([], [])
assert any("sans preuve" in x for x in chk({"id": "STR-001.A", "niveau": "code"})[0])
# test unitaire seul : commande + resultat + limites exiges ; il NE vaut PAS test moteur ni gain
ok_unit = {"id": "STR-001.B", "niveau": "test_unitaire", "preuves": [dict(fichier="code.py", **T)], "limites": "synthetique"}
assert chk(ok_unit) == ([], [])
assert any("commande ET resultat" in x for x in chk({**ok_unit, "preuves": [{"fichier": "code.py"}]})[0])
assert any("limites" in x for x in chk({**ok_unit, "limites": ""})[0])
assert any("preuve moteur" in x for x in chk({**ok_unit, "niveau": "test_integre_moteur"})[0])
assert any("evaluation appariee" in x for x in chk({**ok_unit, "niveau": "gain_confirme"})[0]), "un test unitaire ne vaut jamais un gain"
# prototype / pilote : accepte avec preuve executee ; ne devient pas gain
pil = {"id": "STR-001.C", "niveau": "pilote", "preuves": [dict(fichier="code.py", **T)], "limites": "1 carte"}; assert chk(pil) == ([], [])
# sous-partie differee : raison exigee
assert chk({"id": "STR-001.D", "niveau": "differee", "raison": "attend E1/E3"}) == ([], [])
assert any("sans raison" in x for x in chk({"id": "STR-001.D", "niveau": "differee"})[0])
# chemin absent, symbole hors lignes, lignes hors fichier
assert any("fichier absent" in x for x in chk({**ok_unit, "preuves": [dict(fichier="absent.py", **T)]})[0])
assert chk({**ok_unit, "preuves": [dict(fichier="code.py", lignes="3", symbole="MARQUEUR", **T)]}) == ([], [])
assert any("absent de code.py:1-2" in x for x in chk({**ok_unit, "preuves": [dict(fichier="code.py", lignes="1-2", symbole="MARQUEUR", **T)]})[0])
assert any("hors du fichier" in x for x in chk({**ok_unit, "preuves": [dict(fichier="code.py", lignes="2-40", **T)]})[0])
# rapport negatif : « refutee » avec preuve et raison = valide (un resultat negatif valide un test, pas une capacite)
assert chk({"id": "STR-002.A", "niveau": "refutee", "raison": "hypothese rejetee", "preuves": [{"fichier": "rapport_negatif.json"}]}) == ([], [])
assert any("refutee sans preuve" in x for x in chk({"id": "STR-002.A", "niveau": "refutee", "raison": "r"})[0])
# validation reelle : evaluation appariee + pre-enregistrement existant
g = {"id": "STR-002.B", "niveau": "gain_confirme", "limites": "3 cartes", "preuves": [dict(fichier="rapport_negatif.json", type="evaluation_appariee", preregistration="prereg.md", **T)]}
assert chk(g) == ([], []); assert any("evaluation appariee" in x for x in chk({**g, "preuves": [dict(g["preuves"][0], preregistration="absent.md")]})[0])
# id duplique, note inconnue, id invalide
seen = set(); P.check_entry(pil, NOTES, seen, d); assert any("duplique" in x for x in P.check_entry(pil, NOTES, seen, d)[0])
assert any("absente du registre" in x for x in chk({"id": "STR-999.A", "niveau": "prevue"})[0]) and any("id invalide" in x for x in chk({"id": "STR-1.A", "niveau": "prevue"})[0])
# preuve d'ANCIENNE version : fichier suivi modifie depuis le commit cite -> a reverifier (depot git temporaire)
g_ = lambda *a: subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *a], cwd=d, capture_output=True, text=True, check=True).stdout.strip()
g_("init", "-q"); g_("add", "code.py"); g_("commit", "-qm", "v1"); c1 = g_("rev-parse", "HEAD")
old_root = P.ROOT; P.ROOT = d
try:
    assert P.check_entry({**ok_unit, "preuves": [dict(fichier="code.py", commit=c1, **T)]}, NOTES, set(), d) == ([], [])
    (d / "code.py").write_text("def f():\n    return 2\n# MARQUEUR\n"); g_("commit", "-qam", "v2")
    er, st = P.check_entry({**ok_unit, "preuves": [dict(fichier="code.py", commit=c1, **T)]}, NOTES, set(), d); assert not er and st and "A REVERIFIER" in st[0], (er, st)
    assert any("commit inconnu" in x for x in P.check_entry({**ok_unit, "preuves": [dict(fichier="code.py", commit="0" * 40, **T)]}, NOTES, set(), d)[0])
finally: P.ROOT = old_root
# fichier reel du depot : schema valide, aucune erreur
r = P.run(P.ROOT / "docs" / "str_subreq.json"); assert not r["erreurs"], r["erreurs"]; assert r["proof_matrix"]["etat"] in ("PERIMEE", "a jour"), r["proof_matrix"]
print(f"PASS proof_check : 8 cas STR-083 (fiche vide, test unitaire seul, prototype, differee, perimee, chemin absent, rapport negatif, validation reelle) + 6 gardes ; docs/str_subreq.json : {sum(sum(v.values()) for v in r['couverture'].values())} sous-exigences sans erreur, PROOF_MATRIX {r['proof_matrix']['etat']}")
