"""Contrat ResearchRequest/ResearchResult v1 : schema (recoupe par `jsonschema` si installe) + regles semantiques. Chaque cas = defaut injecte + temoin."""
import copy, math, pathlib, sys, unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from distributed_research import contract as C
from distributed_research.examples.build_ofz_screening_request import build

try:
    import jsonschema
except ImportError:                                   # le validateur maison reste la reference ; le recoupement est optionnel
    jsonschema = None


def good_result(**over):
    r = {"schema": "ofsi.research_result/v1", "result_id": "res_0001abcd", "request_id": "rq_ofz_screen_120k_demo", "task_id": "paired.0",
         "shard_id": "0123456789abcdef", "attempt": 1, "lease_id": "l_00112233aabbccdd", "status": "SUCCEEDED", "cause": None,
         "times": {"started_utc": "2026-12-03T10:00:00Z", "finished_utc": "2026-12-03T11:00:00Z"},
         "machine": {"pseudonym": "m_1a2b3c4d", "os": "Linux", "cpu_cores": 4, "gpu": None, "device_used": "cpu"},
         "code": {"commit": "0" * 40, "version_id": "0000000", "runner": "paired_eval/1"},
         "seeds": {"expected": [1, 2, 3], "completed": [1, 2, 3], "missing": []},
         "counters": {"units_expected": 6, "units_done": 6, "unit": "games"},
         "resources": {"cpu_seconds": 3600.0, "wall_seconds": 3600.0},
         "metrics": {"n": 3, "a_wins": 1, "b_wins": 2, "b_only": 1, "a_only": 0, "p": 1.0},
         "artifacts": [{"name": "eval_agent_a.json", "kind": "eval", "sha256": "e" * 64, "size": 10, "confirmed": True, "storage": "coordinator", "privacy": "private"},
                       {"name": "eval_agent_b.json", "kind": "eval", "sha256": "f" * 64, "size": 10, "confirmed": True, "storage": "coordinator", "privacy": "private"}]}
    r.update(over); return C.seal_result(r)


REQ_ART = [{"kind": "eval", "min_count": 2}]


class SchemaFiles(unittest.TestCase):
    def test_schemas_use_only_supported_keywords(self):
        for n in ("research_request.v1.schema.json", "research_result.v1.schema.json", "inbox_event.v1.schema.json"):
            self.assertEqual(C.unsupported_keywords(C.load_schema(n)), set(), n)

    @unittest.skipIf(jsonschema is None, "jsonschema absent : recoupement saute")
    def test_schemas_are_valid_draft2020_and_agree_with_builtin_validator(self):
        V = jsonschema.Draft202012Validator
        rq, rs = C.load_schema("research_request.v1.schema.json"), C.load_schema("research_result.v1.schema.json")
        V.check_schema(rq); V.check_schema(rs); V.check_schema(C.load_schema("inbox_event.v1.schema.json"))
        cases = [(rq, build()), (rs, good_result())]
        bad_req = build(); bad_req["tasks"][0]["kind"] = "shell"; cases.append((rq, bad_req))
        bad_req2 = build(); bad_req2["code"]["commit"] = "xyz"; cases.append((rq, bad_req2))
        bad_req3 = build(); bad_req3["extra"] = 1; cases.append((rq, bad_req3))
        bad_res = good_result(); bad_res["attempt"] = 0; cases.append((rs, bad_res))
        bad_res2 = good_result(); del bad_res2["lease_id"]; cases.append((rs, bad_res2))
        for schema, inst in cases:
            self.assertEqual(not C.schema_errors(inst, schema), V(schema).is_valid(inst), C.schema_errors(inst, schema)[:3])


class Request(unittest.TestCase):
    def test_witness_example_is_valid(self):
        ok, errs = C.validate_request(build()); self.assertTrue(ok, errs)

    def assertRefused(self, req, needle):
        ok, errs = C.validate_request(req); self.assertFalse(ok); self.assertTrue(any(needle in e for e in errs), errs)

    def test_unknown_task_kind_or_shell_refused(self):
        r = build(); r["tasks"][1]["kind"] = "shell"; self.assertRefused(r, "hors de")
        r = build(); r["tasks"][1]["command"] = "rm -rf /"; self.assertRefused(r, "champ inconnu")

    def test_dag_cycle_unknown_dep_duplicate_id(self):
        r = build(); r["tasks"][0]["deps"] = ["analysis"]; self.assertRefused(r, "cycle")
        r = build(); r["tasks"][1]["deps"] = ["nope"]; self.assertRefused(r, "dependance inconnue")
        r = build(); r["tasks"][2]["id"] = r["tasks"][1]["id"]; self.assertRefused(r, "dupliques")

    def test_seed_duplicated_between_splits_or_shards(self):
        r = build(); r["seeds"].append({"split": "dev", "values": [80000005]}); self.assertRefused(r, "dupliquee")
        r = build(); r["tasks"][2]["seeds"] = r["tasks"][2]["seeds"][:-1] + [r["tasks"][1]["seeds"][0]]; self.assertRefused(r, "reservee par")
        r = build(); r["tasks"][1]["seeds"] = r["tasks"][1]["seeds"] + [1]; self.assertRefused(r, "hors du split")

    def test_forbidden_seed_ranges_and_protected_splits(self):
        r = build(); r["seeds"].append({"split": "dev", "values": [82000002]}); self.assertRefused(r, "plage interdite")
        r = build(); r["seeds"].append({"split": "confirmatory", "values": [81000001]}); self.assertRefused(r, "protocole non confirmatoire")
        r = build(); r["protocol"]["confirmatory"] = True; r["seeds"].append({"split": "confirmatory", "values": [81000001]})
        self.assertTrue(C.validate_request(r)[0], C.validate_request(r)[1])        # temoin : confirmatoire + document epingle -> accepte

    def test_provenance(self):
        r = build(); r["protocol"]["lineage_required"] = "zero"; self.assertRefused(r, "lignee teacher interdite")
        r = build(); r["protocol"]["lineage_required"] = "teacher"; r["inputs"][1]["lineage"] = "unknown"; self.assertRefused(r, "lignee inconnue")
        r = build(); del r["inputs"][0]["sha256"]; self.assertRefused(r, "sha256")

    def test_ppo_never_sharded_and_never_on_eval_seeds(self):
        r = build(); r["tasks"].append({"id": "ppo", "kind": "ppo_train", "params": {}, "deps": [], "shards": 4, "resources": {"cores": 4, "ram_gb": 8}, "resume_policy": "from_checkpoint"})
        self.assertRefused(r, "ne se decoupe pas")
        r = build(); r["tasks"].append({"id": "ppo", "kind": "ppo_train", "params": {}, "deps": [], "seed_split": "screening", "resources": {"cores": 4, "ram_gb": 8}, "resume_policy": "from_checkpoint"})
        self.assertRefused(r, "graines d'evaluation")

    def test_budget_and_nan(self):
        r = build(); r["budget"]["estimated_cpu_hours"] = 31; self.assertRefused(r, "plafond")
        r = build(); r["budget"]["max_cpu_hours"] = float("nan"); self.assertRefused(r, "non fini")

    def test_content_digest_dedup_ignores_identity_fields(self):
        a, b = build(), build(); b["request_id"] = "rq_other_id_123"; b["idempotency_key"] = "another-key-xxxxxxxx"; b["author"] = {"kind": "human", "id": "owner"}
        self.assertEqual(C.request_content_digest(a), C.request_content_digest(b))
        b["seeds"][0]["values"] = b["seeds"][0]["values"][:-1]; self.assertNotEqual(C.request_content_digest(a), C.request_content_digest(b))


class Result(unittest.TestCase):
    def test_witness_complete_result_succeeds(self):
        self.assertEqual(C.classify_result(good_result(), REQ_ART), ("SUCCEEDED", []))

    def test_truncated_never_succeeds(self):
        st, why = C.classify_result(good_result(truncated=True), REQ_ART); self.assertEqual(st, "FAILED_VALIDATION"); self.assertIn("resultat tronque", why)

    def test_missing_seed_is_partial(self):
        st, why = C.classify_result(good_result(seeds={"expected": [1, 2, 3], "completed": [1, 2], "missing": [3]}, counters={"units_expected": 6, "units_done": 4}), REQ_ART)
        self.assertEqual(st, "PARTIAL"); self.assertTrue(any("manquantes" in w for w in why))

    def test_duplicate_seed_fails_validation(self):
        st, why = C.classify_result(good_result(seeds={"expected": [1, 2, 3], "completed": [1, 2, 2, 3]}), REQ_ART)
        self.assertEqual(st, "FAILED_VALIDATION"); self.assertTrue(any("dupliquees" in w for w in why))

    def test_mandatory_artifact_missing_or_unconfirmed(self):
        r = good_result(); r["artifacts"] = r["artifacts"][:1]; r = C.seal_result({k: v for k, v in r.items() if k != "digest"})
        st, why = C.classify_result(r, REQ_ART); self.assertNotEqual(st, "SUCCEEDED"); self.assertTrue(any("obligatoire manquant" in w for w in why))
        r = good_result(); r["artifacts"][1]["confirmed"] = False; r = C.seal_result({k: v for k, v in r.items() if k != "digest"})
        st, why = C.classify_result(r, REQ_ART); self.assertNotEqual(st, "SUCCEEDED"); self.assertTrue(any("non confirme" in w for w in why))

    def test_nan_or_inf_anywhere_fails(self):
        r = good_result(); r["metrics"]["p"] = float("nan"); self.assertEqual(C.classify_result(r)[0], "FAILED_VALIDATION")
        r = good_result(); r["metrics"]["x"] = math.inf; self.assertEqual(C.classify_result(r)[0], "FAILED_VALIDATION")

    def test_digest_tamper_detected(self):
        r = good_result(); r["metrics"]["b_wins"] = 3; st, why = C.classify_result(r, REQ_ART); self.assertEqual(st, "FAILED_VALIDATION"); self.assertIn("digest", why[0])

    def test_cancel_is_not_failure(self):
        st, _ = C.classify_result(good_result(status="CANCELLED", cause="annulee par le proprietaire")); self.assertEqual(st, "CANCELLED")
        st, _ = C.classify_result(good_result(status="FAILED", cause="crash")); self.assertEqual(st, "FAILED")

    def test_machine_must_be_pseudonymous(self):
        r = good_result(); r["machine"]["pseudonym"] = "PC-de-Jean"; r = C.seal_result({k: v for k, v in r.items() if k != "digest"})
        self.assertEqual(C.classify_result(r)[0], "FAILED_VALIDATION")


if __name__ == "__main__":
    unittest.main()
