"""Tests du contrat SkillSpec : TEMOIN (les 6 fiches pilotes sont conformes et leurs citations existent dans le moteur epingle) et DEFAUT
INJECTE pour chaque regle R1-R9 (la validation doit le signaler). Aucun moteur execute, aucun fichier ecrit hors tmp_path.
Lancer : nice -n 19 python -m pytest -q ofsi/rl2/academy/"""
import copy, json, pathlib
import pytest
from ofsi.rl2.academy import skillspec as SS

SPECS = sorted((pathlib.Path(__file__).resolve().parent / "specs").glob("*.json"))
RES = pathlib.Path(__file__).resolve().parent / "specs" / "reserve_engagement_sous_menace.json"
EVAL = pathlib.Path(__file__).resolve().parent / "specs" / "reserve_eval_survie_locale.json"


def base(p=RES): return json.loads(p.read_text(encoding="utf-8"))


def errs(d): return SS.validate(SS.from_dict(d))


def has(E, frag): return any(frag in e for e in E)


# ------------------------------------------------------------------ temoins
def test_six_pilot_specs():
    assert len(SPECS) == 6
    roles = sorted(SS.load(p).role for p in SPECS)
    assert roles == ["evaluator"] * 3 + ["generator"] * 3


@pytest.mark.parametrize("p", SPECS, ids=lambda p: p.stem)
def test_pilot_spec_valid(p):
    assert SS.validate(SS.load(p)) == []


@pytest.mark.parametrize("p", SPECS, ids=lambda p: p.stem)
def test_pilot_sources_exist_in_engine(p):
    if SS.engine_root() is None: pytest.skip("moteur epingle introuvable (vendor/openfront-engine)")
    e, skipped = SS.verify_sources(SS.load(p))
    assert e == [] and skipped == []


def test_generators_cite_engine_for_every_exact_precondition():
    for p in SPECS:
        s = SS.load(p)
        src = {x["id"]: x["ref"] for x in s.sources}
        for pc in s.preconditions:
            if pc["kind"] == "exact": assert all(src[r].startswith(("E/", "L/")) for r in pc["sources"]), (s.id, pc["id"])


# ------------------------------------------------------------------ defauts injectes
def test_unknown_and_missing_keys():
    d = base(); d["note_libre"] = 1; assert has(errs(d), "cles inconnues")
    d = base(); del d["cases"]; assert has(errs(d), "champ manquant : cases")


def test_r1_roles():
    d = base(); d["evaluator"] = d["id"]; assert has(errs(d), "circularite")
    d = base(); d["evaluator"] = None; assert has(errs(d), "doit nommer un evaluateur")
    d = base(); d["role"] = "oracle"; assert has(errs(d), "R1 : role")
    d = base(EVAL); d["actions"] = ["ATTACK_PLAYER"]; assert has(errs(d), "un evaluateur ne propose aucune action")
    d = base(EVAL); d["evaluator"] = "reserve.autre"; assert has(errs(d), "ne nomme pas d'evaluateur")


def test_r2_lineage():
    d = base(); d["lineage"] = "zero"; assert has(errs(d), "R2 : lignee")
    d = base(); d["zero_compatible"] = True; assert has(errs(d), "zero_compatible")


def test_r3_exact_preconditions_must_cite_engine():
    d = base(); d["preconditions"][0]["sources"] = ["v5_rule"]; assert has(errs(d), "citee hors moteur")
    d = base(); d["preconditions"][0]["sources"] = ["inexistante"]; assert has(errs(d), "source inconnue")
    d = base(); d["preconditions"][0]["kind"] = "empirique"; assert has(errs(d), "kind 'empirique'")
    d = base(); d["preconditions"][0]["sources"] = []; assert has(errs(d), "sans source")


def test_r3_preferences_never_exact_and_evidenced():
    d = base(); d["preferences"][0]["kind"] = "exact"; assert has(errs(d), "jamais exacte")
    d = base(); d["preferences"][0].pop("evidence"); assert has(errs(d), "mesuree sans preuve")
    d = base(); d["preferences"][0]["status"] = "probable"; assert has(errs(d), "mesure|hypothese")


def test_r3_sources_format_and_duplicates():
    d = base(); d["sources"][0]["ref"] = "PlayerImpl.ts ligne 1931"; assert has(errs(d), "hors format")
    d = base(); d["sources"].append(copy.deepcopy(d["sources"][0])); assert has(errs(d), "en double")
    d = base(); d["sources"] = []; assert has(errs(d), "au moins une citation")


def test_r4_hidden_field_requires_oracle():
    d = base(); d["visibility"]["fields_used"].append("incoming.from"); E = errs(d)
    assert has(E, "champs invisibles") and has(E, "incoming.from")
    d["visibility"]["oracle"] = True; d["visibility"]["label_use"] = "offline_oracle"; assert errs(d) == []     # declare oracle : permis
    d = base(); d["visibility"]["oracle"] = True; assert has(errs(d), "oracle=true sans champ invisible")
    d = base(); d["visibility"]["fields_used"].append("champ.invente"); assert has(errs(d), "inconnus du catalogue")
    d = base(); d["visibility"]["profile"] = "v9"; assert has(errs(d), "profil 'v9' inconnu")


def test_r4_enemy_naval_tokens_only_in_v4():
    d = base(); d["visibility"]["fields_used"].append("enemy_units.naval"); assert has(errs(d), "invisibles en v3")
    d["visibility"]["profile"] = "v4"; assert errs(d) == []


def test_r4_teacher_memory_requires_markov_false():
    d = base(); f = d["visibility"]["fields_used"]; f.append("memoire_professeur:historique_tuiles")
    d["visibility"]["oracle"] = True; d["visibility"]["label_use"] = "offline_oracle"
    assert has(errs(d), "markov=false")
    d["visibility"]["markov"] = False; assert errs(d) == []


def test_r4_evaluator_profile():
    d = base(EVAL); d["visibility"]["labels"] = "train"; assert has(errs(d), "evaluation_hors_ligne")
    d = base(EVAL); d["visibility"]["profile"] = "v3"; assert has(errs(d), "evaluation_hors_ligne")


@pytest.mark.parametrize("k", ["positive", "negative", "abstention"])
def test_r5_cases(k):
    d = base(); d["cases"][k] = []; assert has(errs(d), f"aucun cas {k}")


def test_r6_criteria():
    d = base(); d["success_criteria"][0]["metric"] = "frequence_usage"; assert has(errs(d), "interdit")
    d = base(); d["success_criteria"][0]["metric"] = "accord_professeur"; assert has(errs(d), "interdit")
    d = base()
    for c in d["success_criteria"]: c["primary"] = False
    assert has(errs(d), "aucun critere principal")
    d = base(); d["success_criteria"][0].pop("tool"); assert has(errs(d), "incomplet")
    d = base(); d["success_criteria"] = []; assert has(errs(d), "aucun critere de succes")


def test_r6_usage_frequency_allowed_as_secondary_only():
    p = pathlib.Path(__file__).resolve().parent / "specs" / "economie_amelioration_structures.json"
    s = SS.load(p)
    assert any(c["metric"] == "frequence_usage" and not c["primary"] for c in s.success_criteria) and SS.validate(s) == []


def test_r7_fixtures():
    d = base(); d["fixtures"] = [f for f in d["fixtures"] if f["kind"] != "reachable"]; assert has(errs(d), "atteignable")
    d = base(); d["fixtures"][0]["overrides"] = ["infiniteGold"]; d["fixtures"][0]["allowed_for"] = "test_only"
    assert has(errs(d), "n'est pas un etat atteignable")
    d = base(); d["fixtures"].append({"id": "F9", "kind": "controlled", "overrides": ["instantBuild"]}); assert has(errs(d), "sans allowed_for")
    d = base(); d["fixtures"][0]["kind"] = "synthetique"; assert has(errs(d), "kind 'synthetique'")


def test_r8_actions():
    d = base(); d["actions"].append("SPAWN"); assert has(errs(d), "SPAWN n'est pas une action")
    d = base(); d["actions"].append("STOP"); assert has(errs(d), "STOP n'est pas une action")
    d = base(); d["actions"].append("BUILD_Castle"); assert has(errs(d), "type d'action inconnu")
    d = base(); d["actions"].append("MOVE_WARSHIPS_N"); assert has(errs(d), "v4+escort")
    d = base(); d["actions"] = []; assert has(errs(d), "declarer ses types")


def test_r9_status():
    d = base(); d["status"] = "production"; assert has(errs(d), "statut inconnu")


def test_parameters_need_origin():
    d = base(); d["parameters"]["x"] = {"default": 1}; assert has(errs(d), "parametre x")
    d = base(); d["parameters"]["y"] = {"origin": "moteur"}; assert has(errs(d), "parametre y")


def test_id_and_version_format():
    d = base(); d["id"] = "Reserve-Engagement"; assert has(errs(d), "format famille.nom")
    d = base(); d["version"] = "1.0"; assert has(errs(d), "X.Y.Z")
    d = base(); d["family"] = "magie"; assert has(errs(d), "famille inconnue")


# ------------------------------------------------------------------ verification des citations (moteur factice : independant de vendor/)
def fake_engine(tmp_path):
    f = tmp_path / "packages" / "engine" / "src" / "game" / "X.ts"; f.parent.mkdir(parents=True)
    f.write_text("line1\nconst boatMaxNumber = 3;\nline3\n", encoding="utf-8")
    (tmp_path / "packages" / "engine-lib" / "src").mkdir(parents=True)
    return tmp_path


def spec_with(ref, token):
    d = base(); d["sources"] = [{"id": "s", "ref": ref, "token": token, "fact": "f"}]; d["preconditions"] = [{"id": "E1", "kind": "exact", "text": "t", "sources": ["s"]}]
    return SS.from_dict(d)


def test_verify_sources_witness_and_defects(tmp_path):
    eng = fake_engine(tmp_path)
    assert SS.verify_sources(spec_with("E/game/X.ts:2", "boatMaxNumber"), eng) == ([], [])
    assert SS.verify_sources(spec_with("E/game/X.ts:1-3", "boatMaxNumber"), eng) == ([], [])
    e, _ = SS.verify_sources(spec_with("E/game/X.ts:3", "boatMaxNumber"), eng); assert has(e, "absent de")          # mauvaise ligne
    e, _ = SS.verify_sources(spec_with("E/game/X.ts:2-9", "boatMaxNumber"), eng); assert has(e, "hors du fichier")    # plage trop longue
    e, _ = SS.verify_sources(spec_with("E/game/Y.ts:2", "boatMaxNumber"), eng); assert has(e, "fichier introuvable")
    e, _ = SS.verify_sources(spec_with("L/game/X.ts:2", "boatMaxNumber"), eng); assert has(e, "fichier introuvable")  # mauvais paquet


def test_verify_sources_engine_absent_is_skipped_not_passed(monkeypatch):
    monkeypatch.setattr(SS, "engine_root", lambda: None)
    s = SS.load(RES); e, skipped = SS.verify_sources(s)
    n_engine = sum(1 for x in s.sources if x["ref"].startswith(("E/", "L/")))
    assert e == [] and len(skipped) == n_engine > 0


def test_repo_sources_verified_without_engine(monkeypatch):
    monkeypatch.setattr(SS, "engine_root", lambda: None)
    d = base(); d["sources"].append({"id": "faux", "ref": "R/ofsi/rl2/teacher_v5.py:42-43", "token": "1.5 * D", "fact": "citation inventee"})
    e, _ = SS.verify_sources(SS.from_dict(d)); assert has(e, "faux : symbole")
