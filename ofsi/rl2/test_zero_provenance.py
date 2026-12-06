"""Controle de contamination OpenFront Zero (ofsi/rl2/lineage.py, docs/PROTOCOLE_OPENFRONT_ZERO.md §3) : un TEMOIN propre doit passer, chaque DEFAUT INJECTE doit etre detecte.
Tout se passe dans un dossier temporaire (tmp_path) ; rien n'est lu ni ecrit dans runs/, data/ ou benchmarks/. Aucun moteur lance.
Usage : PYTHONPATH=. python -m pytest -q ofsi/rl2/test_zero_provenance.py"""
import os, sys, json, pathlib, subprocess
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import pytest
import torch
from ofsi.rl2 import lineage as L, ckpt
from ofsi.rl2.model import PolicyV2

ROOT = pathlib.Path(__file__).resolve().parents[2]
ARCH = None


def arch():
    global ARCH
    if ARCH is None: ARCH = dict(PolicyV2(d=16, layers=1, heads=2, ff=32).arch)
    return ARCH


def save_ckpt(path, seed, extra=None):
    """Checkpoint minimal (poids PolicyV2 aleatoires a la graine `seed`) ; renvoie l'empreinte d'init."""
    a = arch()                                                            # construit AVANT la graine (la 1re construction consomme le RNG)
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed); m = PolicyV2(**a)
    ckpt.save(str(path), {"model": m.state_dict(), "arch": m.arch, **(extra or {})}, keep=0)
    return {"seed": seed, "arch": dict(m.arch), "sha256": L.state_fingerprint(m.state_dict())}


def dataset(d, n=2):
    d.mkdir(parents=True, exist_ok=True)
    for i in range(n): (d / f"shard_{i:03d}.npz").write_bytes(os.urandom(64))
    return d


def zero_chain(tmp, teacher_in_ssl=False):
    """z0 (init aleatoire, bots officiels) -> donnees generees par z0 -> z1 (init z0 + SSL sur ces donnees) -> z2 (init z1, auto-jeu contre z1)."""
    z0 = tmp / "zero_z0.pt"; fp = save_ckpt(z0, 11)
    L.write_manifest(str(z0), "checkpoint", "zero", [{"ref": "builtin:random_init", "role": "init"}, {"ref": "builtin:official_bots", "role": "opponent"}], init_fingerprint=fp)
    zd = dataset(tmp / "zero_data")
    par = [{"ref": str(z0), "role": "generator"}, {"ref": "builtin:random_agent", "role": "generator"}]
    if teacher_in_ssl:                                                    # DEFAUT INJECTE : un jeu professoral glisse dans les donnees SSL (2 niveaux sous z2)
        td = dataset(tmp / "pool" / "demos_v5"); L.write_manifest(str(td), "dataset", "teacher", [{"ref": "builtin:teacher5", "role": "generator"}]); par.append({"ref": str(td), "role": "ssl_data"})
    L.write_manifest(str(zd), "dataset", "zero", par)
    z1 = tmp / "zero_z1.pt"; save_ckpt(z1, 12)
    L.write_manifest(str(z1), "checkpoint", "zero", [{"ref": str(z0), "role": "init"}, {"ref": str(zd / "shard_*.npz"), "role": "ssl_data"}])
    z2 = tmp / "zero_z2.pt"; save_ckpt(z2, 13)
    L.write_manifest(str(z2), "checkpoint", "zero", [{"ref": str(z1), "role": "init"}, {"ref": str(z1), "role": "selfplay_opp"}])
    return z0, zd, z1, z2


def types(rep): return {v["type"] for v in rep["violations"]}


# ---------------------------------------------------------------- temoin

def test_temoin_lignee_zero_propre(tmp_path):
    z0, zd, z1, z2 = zero_chain(tmp_path)
    rep = L.assert_zero(str(z2))
    assert rep["lineage"] == "zero" and rep["violations"] == []
    refs = {a["ref"] for a in rep["ancestors"]}
    assert {str(z0), str(z1), "builtin:random_init", "builtin:official_bots", "builtin:random_agent"} <= refs        # ancetres TRANSITIFS (z0 est a 2 niveaux)
    assert any(a["ref"] == str(zd) for a in rep["ancestors"])                                                         # motif glob de shards -> dossier du jeu de donnees


def test_empreinte_init_aleatoire_regenerable():
    a = arch(); fp = L.random_init_fingerprint(a, 7)
    assert fp == L.random_init_fingerprint(a, 7) and fp != L.random_init_fingerprint(a, 8)
    torch.manual_seed(123); r0 = torch.rand(1)
    torch.manual_seed(123); L.random_init_fingerprint(a, 7); assert torch.equal(torch.rand(1), r0), "le RNG global de l'appelant ne doit pas bouger"
    torch.manual_seed(7); m = PolicyV2(**a); assert L.state_fingerprint(m.state_dict()) == fp                         # meme sequence que ppo2 --init random


# ---------------------------------------------------------------- defauts injectes

def test_defaut_injecte_donnees_professeur_transitif(tmp_path):
    *_, z2 = zero_chain(tmp_path, teacher_in_ssl=True)
    rep = L.check_artifact(str(z2))
    assert rep["lineage"] == "teacher" and not rep["zero_strict"] and "PROFESSEUR" in types(rep)
    assert any("demos_v5" in v["ref"] for v in rep["violations"]) and any(v["ref"] == "builtin:teacher5" for v in rep["violations"])
    with pytest.raises(L.Contamination): L.assert_zero(str(z2))


def test_manifeste_menteur_sur_artefact_professoral(tmp_path):
    td = dataset(tmp_path / "dagger_v5_it2"); L.write_manifest(str(td), "dataset", "zero", [{"ref": "builtin:random_agent", "role": "generator"}])     # se declare « zero »
    z = tmp_path / "zero_a.pt"; save_ckpt(z, 3)
    L.write_manifest(str(z), "checkpoint", "zero", [{"ref": "builtin:random_init", "role": "init"}, {"ref": str(td), "role": "ssl_data"}], init_fingerprint=None)
    rep = L.check_artifact(str(z)); assert rep["lineage"] == "teacher" and any("dagger_v5_it2" in v["ref"] for v in rep["violations"] if v["type"] == "PROFESSEUR")


def test_parent_sans_manifeste_fail_closed(tmp_path):
    p = tmp_path / "mystere.pt"; save_ckpt(p, 4)                         # aucun manifeste : provenance non tracable
    z = tmp_path / "zero_b.pt"; save_ckpt(z, 5); L.write_manifest(str(z), "checkpoint", "zero", [{"ref": str(p), "role": "init"}])
    rep = L.check_artifact(str(z)); assert rep["lineage"] == "unknown" and "INCONNU" in types(rep) and not rep["zero_strict"]


def test_contenu_altere_apres_manifeste(tmp_path):
    z0, zd, z1, z2 = zero_chain(tmp_path)
    (zd / "shard_000.npz").write_bytes(os.urandom(64))                      # donnees remplacees apres coup
    rep = L.check_artifact(str(z2)); assert "ALTERE" in types(rep) and not rep["zero_strict"]


def test_cycle_detecte_sans_boucle_infinie(tmp_path):
    a, b = tmp_path / "zero_c1.pt", tmp_path / "zero_c2.pt"; save_ckpt(a, 1); save_ckpt(b, 2)
    L.write_manifest(str(a), "checkpoint", "zero", [{"ref": str(b), "role": "init"}]); L.write_manifest(str(b), "checkpoint", "zero", [{"ref": str(a), "role": "init"}])
    rep = L.check_artifact(str(a)); assert "CYCLE" in types(rep) and not rep["zero_strict"]


def test_init_aleatoire_falsifiee(tmp_path):
    z = tmp_path / "zero_f.pt"; fp = save_ckpt(z, 21); fp = dict(fp, seed=22)        # graine declaree differente de celle qui a produit l'empreinte
    L.write_manifest(str(z), "checkpoint", "zero", [{"ref": "builtin:random_init", "role": "init"}], init_fingerprint=fp)
    rep = L.check_artifact(str(z)); assert "INIT" in types(rep) and not rep["zero_strict"]
    z2 = tmp_path / "zero_g.pt"; save_ckpt(z2, 23)
    L.write_manifest(str(z2), "checkpoint", "zero", [{"ref": "builtin:random_init", "role": "init"}])                  # aucune empreinte declaree
    assert "INIT" in types(L.check_artifact(str(z2)))


def test_checkpoint_cite_un_parent_absent_du_manifeste(tmp_path):
    z = tmp_path / "zero_h.pt"; fp = save_ckpt(z, 31, extra={"ref": {"path": str(tmp_path / "x" / "ref_init.pt"), "source": "runs/bc_v5_dagger3/ckpt_latest.pt"}})
    L.write_manifest(str(z), "checkpoint", "zero", [{"ref": "builtin:random_init", "role": "init"}], init_fingerprint=fp)
    rep = L.check_artifact(str(z)); assert "INCOHERENT" in types(rep) and not rep["zero_strict"]


def test_checkpoint_bc_renomme_avec_manifeste_zero_forge(tmp_path):
    """Defaut injecte : un checkpoint BC (champ `pretrain` comme e08) renomme « zero_* » avec un manifeste forge et une empreinte d'init COHERENTE avec la graine declaree."""
    z = tmp_path / "zero_k.pt"; save_ckpt(z, 61, extra={"pretrain": {"epoch": 8, "val": 1.97}})
    fp = {"seed": 99, "arch": arch(), "sha256": L.random_init_fingerprint(arch(), 99)}                    # empreinte valide pour la graine 99 (mais pas les poids reels)
    L.write_manifest(str(z), "checkpoint", "zero", [{"ref": "builtin:random_init", "role": "init"}], init_fingerprint=fp)
    rep = L.check_artifact(str(z)); assert "INCOHERENT" in types(rep) and not rep["zero_strict"]


def test_adversaire_professoral_variante_zero_tadv(tmp_path):
    t = tmp_path / "v5like.pt"; save_ckpt(t, 41); L.write_manifest(str(t), "checkpoint", "teacher", [{"ref": "builtin:teacher5", "role": "generator"}])
    z = tmp_path / "zero_i.pt"; fp = save_ckpt(z, 42)
    L.write_manifest(str(z), "checkpoint", "zero_tadv", [{"ref": "builtin:random_init", "role": "init"}, {"ref": str(t), "role": "selfplay_opp"}], init_fingerprint=fp)
    rep = L.check_artifact(str(z)); assert rep["lineage"] == "zero_tadv" and not rep["zero_strict"] and "PROFESSEUR" not in types(rep)
    d = tmp_path / "zero_j.pt"; save_ckpt(d, 43); L.write_manifest(str(d), "checkpoint", "zero", [{"ref": str(z), "role": "init"}])     # descendant : herite de la variante
    assert L.check_artifact(str(d))["lineage"] == "zero_tadv"


# ---------------------------------------------------------------- controle d'un lancement ppo2

ENV_OK = {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}
BASE = {"init": "random", "bc_coef": 0.0, "kl_ref": 0.0, "selfplay_opp": "", "resume": False, "bc_data": "data/demos_v3/shard_*.npz"}


def test_ppo_args_temoin_z0(tmp_path):
    rep = L.check_ppo_args(dict(BASE), env=ENV_OK, run_dir=tmp_path / "r")
    assert rep["zero_strict"] and rep["ecarts"] == [] and [p["ref"] for p in rep["parents"]] == ["builtin:random_init", "builtin:official_bots"]


def test_ppo_args_defauts(tmp_path):
    assert L.check_ppo_args(dict(BASE, bc_coef=0.5, bc_data="data/demos_v5/shard_*.npz"), env=ENV_OK)["lineage"] == "teacher"          # imitation de demonstrations
    assert L.check_ppo_args(dict(BASE, init="runs/bc_v5_dagger3/ckpt_latest.pt"), env=ENV_OK)["lineage"] == "teacher"                   # init BC
    p = tmp_path / "anon.pt"; save_ckpt(p, 51)
    assert L.check_ppo_args(dict(BASE, init=str(p)), env=ENV_OK)["lineage"] == "unknown"                                                # init sans manifeste
    r = L.check_ppo_args(dict(BASE, kl_ref=0.1), env=dict(ENV_OK, OFSI_MASKSTOP="0"))
    assert r["zero_strict"] and len(r["ecarts"]) == 2                                                                                   # ecarts protocolaires, pas contamination
    t = tmp_path / "opp_teacher.pt"; save_ckpt(t, 52); L.write_manifest(str(t), "checkpoint", "teacher", [{"ref": "builtin:teacher5", "role": "generator"}])
    assert L.check_ppo_args(dict(BASE, selfplay_opp=str(t)), env=ENV_OK)["lineage"] == "zero_tadv"


def test_ppo2_refuse_de_demarrer_si_contamine(tmp_path):
    """Integration sans moteur : ppo2 --lineage zero avec une init professorale s'arrete AVANT de lancer un moteur et ecrit le rapport de refus."""
    env = dict(os.environ, **ENV_OK, PYTHONPATH=str(ROOT))
    r = subprocess.run([sys.executable, str(ROOT / "ofsi/rl2/ppo2.py"), "--name", "refus", "--run-root", str(tmp_path), "--lineage", "zero", "--init", "runs/bc_v5_dagger3/ckpt_latest.pt", "--envs", "1", "--device", "cpu"],
                       cwd=str(tmp_path), env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode != 0 and "CONTAMINATION" in (r.stderr + r.stdout), r.stdout[-2000:] + r.stderr[-2000:]
    rep = json.load(open(tmp_path / "refus" / "lineage_refus.json")); assert rep["lineage"] == "teacher"
    assert not (tmp_path / "refus" / "ckpt_latest.pt").exists() and not (tmp_path / "refus" / "metrics.jsonl").exists()


def test_controle_integrite_collecte_detecte_ordre_parasite():
    """Le compteur d'integrite de ppo2 (utilise par le test de fumee) n'est pas vacuo : ordre parasite apres SPAWN (defaut MASKSTOP=0) et pointeur illegal detectes ; temoin propre a 0."""
    import collections, numpy as np
    from ofsi.rl2 import space as S
    from ofsi.rl2.ppo2 import integ_scan
    tm = np.zeros(S.NT, bool); tm[S.T["SPAWN"]] = True; pm = np.zeros((S.NT, S.NB), bool); pm[S.T["SPAWN"], S.OFF["spawn"][0]] = True
    o = {"type_mask": tm, "ptr_mask": pm}; sp, st, emb = S.T["SPAWN"], S.T["STOP"], S.T["EMBARGO_ALL_ON"]; p0 = S.OFF["spawn"][0]
    c = collections.Counter(); integ_scan([o], np.array([[sp, st, st]]), np.array([[p0, 0, 0]]), c)
    assert c["spawn_decisions"] == 1 and c["spawn_extra"] == 0 and c["mask_viol_type"] == 0 and c["mask_viol_ptr"] == 0           # temoin : SPAWN seul
    c = collections.Counter(); integ_scan([o], np.array([[sp, emb, st]]), np.array([[p0, 0, 0]]), c)
    assert c["spawn_extra"] == 1 and c["mask_viol_type"] == 1                                                                           # defaut injecte : ordre parasite
    c = collections.Counter(); integ_scan([o], np.array([[sp, st, st]]), np.array([[p0 + 1, 0, 0]]), c)
    assert c["mask_viol_ptr"] == 1                                                                                                      # defaut injecte : pointeur hors masque


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
