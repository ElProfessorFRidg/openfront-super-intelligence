"""Exemple (non soumis) : criblage OpenFront Zero au palier 120 k (docs/PROTOCOLE_OPENFRONT_ZERO.md §5-§6) exprime en ResearchRequest v1.
108 specs du bloc 80 M (bg80000001-108) en 6 shards de 18 graines, evaluation appariee Z0 vs T1 par shard, agregation verifiee, analyse.
Les SHA-256 sont des valeurs de DEMONSTRATION (pas de vrais checkpoints) : la requete est un gabarit de test, pas une experience lancee."""
import json, sys

FAKE = {"z0": "a" * 64, "t1": "b" * 64, "bundle": "c" * 64, "doc": "d" * 64}


def build(n_shards=6):
    seeds = list(range(80000001, 80000109)); per = len(seeds) // n_shards
    shards = [{"id": f"paired.{i}", "kind": "paired_eval_shard", "params": {"maps": "Europe,NorthAmerica,Asia", "difficulties": "Medium", "per": 18, "horizon": 2500},
               "deps": ["prepare"], "seed_split": "screening", "seeds": seeds[i * per:(i + 1) * per],
               "required_artifacts": [{"kind": "eval", "min_count": 2}], "resources": {"cores": 4, "ram_gb": 6, "gpu": "none"},
               "max_attempts": 3, "resume_policy": "restart_unit", "estimated_cpu_hours": 3.5} for i in range(n_shards)]
    return {
        "schema": "ofsi.research_request/v1", "request_id": "rq_ofz_screen_120k_demo", "idempotency_key": "ofz-screen-120k-z0-vs-t1-demo",
        "author": {"kind": "agent", "id": "claude-research"}, "str_ref": "STR-081", "hypothesis_id": "HZ1-screening",
        "parent_result_id": None, "question": "Au palier 120 k, Z0 (sans professeur) se distingue-t-il de T1 sur le bloc de criblage 80 M ? (descriptif, aucun succes)",
        "rival_hypotheses": ["Z0 = T1 a budget egal", "T1 > Z0 (avantage d'initialisation)", "Z0 > T1"],
        "protocol": {"id": "PROTOCOLE_OPENFRONT_ZERO/criblage", "doc_sha256": FAKE["doc"], "confirmatory": False, "lineage_required": "any",
                     "forbidden_seed_ranges": [{"lo": 72000000, "hi": 77999999, "why": "consommees / it2"}, {"lo": 82000001, "hi": 10**12, "why": "confirmation finale du projet"}]},
        "code": {"commit": "0" * 40, "bundle_sha256": FAKE["bundle"], "version_id": "0000000"},
        "inputs": [{"role": "agent_a", "sha256": FAKE["t1"], "lineage": "teacher", "name": "T1@120k"}, {"role": "agent_b", "sha256": FAKE["z0"], "lineage": "zero", "name": "Z0@120k"}],
        "profile": {"obs": "v3", "fracs": "fine", "maskstop": True, "decode": "spawngreedy_sampled", "rng": "OFSI_DECODE_SEED=hash", "backend": "pytorch"},
        "scenario": {"maps": ["Europe", "NorthAmerica", "Asia"], "difficulties": ["Medium"], "bots": [20, 100], "horizon": 2500},
        "seeds": [{"split": "screening", "values": seeds}],
        "tasks": [{"id": "prepare", "kind": "prepare", "params": {"check": "version+checkpoints+lineage"}, "deps": [], "resources": {"cores": 1, "ram_gb": 1}, "resume_policy": "restart_task"}]
                 + shards
                 + [{"id": "aggregate", "kind": "aggregate", "params": {"verify": "all_shards+n_expected+disjoint_seeds"}, "deps": [s["id"] for s in shards],
                     "resources": {"cores": 1, "ram_gb": 1}, "resume_policy": "restart_task", "required_artifacts": [{"kind": "report"}]},
                    {"id": "analysis", "kind": "analysis", "params": {"stats": "mcnemar_exact+bootstrap_paired"}, "deps": ["aggregate"], "resources": {"cores": 1, "ram_gb": 1}, "resume_policy": "restart_task"}],
        "criteria": {"primary": "descriptif : survie et victoire appariees par spec (aucun test confirmatoire au criblage)", "alpha": 0.05,
                     "controls": ["meme decodage pour Z et T", "git_dirty=false", "meme moteur/adaptateur"], "stop_rules": ["futilite non contraignante §9.3 seulement a 500 k"]},
        "budget": {"max_cpu_hours": 30, "max_wall_hours": 24, "estimated_cpu_hours": 21.5},
        "priority": 10, "retry": {"max_attempts": 3, "backoff_s": 60}, "required_artifacts": [{"kind": "eval", "min_count": 12}],
    }


if __name__ == "__main__":
    json.dump(build(), sys.stdout, indent=1)
