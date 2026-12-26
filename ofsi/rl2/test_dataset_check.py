"""Fixtures de corpus : collision d'identifiants (meme episode dans deux collectes, contenus differents), step manquant, trajectoire tronquee, melange de profils, corpus propre."""
import sys, pathlib, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2.dataset_check import check
ok = []
def check_(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
def shard(path, ep, steps, last_at=None, types_val=0, players=8, selfd=4):
    n = len(steps); last = np.zeros(n, np.int8)
    if last_at is not None: last[last_at] = 1
    np.savez(path, ep=np.full(n, ep, np.int32), step=np.array(steps, np.int32), last=last, types=np.full((n, 3), types_val), ptrs=np.zeros((n, 3), np.int64), params=np.zeros((n, 3), np.int64), win=np.zeros(n, np.int8), players=np.zeros((n, players, 2), np.float16), self=np.zeros((n, selfd), np.float16))
T = pathlib.Path(tempfile.mkdtemp())
(T / "a").mkdir(); (T / "b").mkdir(); (T / "c").mkdir(); (T / "d").mkdir(); (T / "e").mkdir()
shard(T / "a" / "shard_1_0000.npz", 100, [0, 1, 2], last_at=2); shard(T / "a" / "shard_1_0001.npz", 101, [0, 1], last_at=1)
r = check(str(T / "a" / "shard_*.npz")); check_("corpus propre : aucun probleme", r["propre"] and r["episodes"] == 2)
shard(T / "b" / "shard_1_0000.npz", 100, [0, 1, 2], last_at=2, types_val=1); shard(T / "b" / "shard_2_0000.npz", 100, [0, 1, 2], last_at=2, types_val=2)
r = check(str(T / "b" / "shard_*.npz")); check_("meme episode dans deux collectes avec contenus DIFFERENTS : doublon contradictoire + quarantaine", r["problemes"]["doublon_contradictoire"] > 0 and 100 in r["quarantaine_episodes"])
shard(T / "c" / "shard_1_0000.npz", 7, [0, 1, 3, 4], last_at=3); r = check(str(T / "c" / "shard_*.npz")); check_("step manquant detecte (2)", r["problemes"]["step_discontinu"] == 1 and 7 in r["quarantaine_episodes"])
shard(T / "d" / "shard_1_0000.npz", 8, [0, 1, 2, 3]); r = check(str(T / "d" / "shard_*.npz")); check_("trajectoire tronquee (pas de marqueur last) detectee", r["problemes"]["tronque_sans_last"] == 1)
shard(T / "e" / "shard_1_0000.npz", 9, [0, 1], last_at=1, players=64, selfd=56); shard(T / "e" / "shard_2_0000.npz", 10, [0, 1], last_at=1, players=24, selfd=48)
r = check(str(T / "e" / "shard_*.npz"), profile=(64, 56)); check_("melange de profils d'observation detecte", r["problemes"]["profil_incompatible"] == 1)
r = check(str(T / "vide" / "*.npz")); check_("glob vide : FAIL-CLOSED (jamais « propre »)", (not r["propre"]) and r["problemes"]["aucun_shard"] == 1)
(T / "f").mkdir(); shard(T / "f" / "shard_1_0000.npz", 20, [1, 2, 3], last_at=1); r = check(str(T / "f" / "shard_*.npz")); check_("episode dont le premier step n'est pas 0 : detecte", r["problemes"]["step_initial_non_nul"] == 1 and r["problemes"]["last_mal_place"] == 1)
(T / "g").mkdir(); a = {k: v for k, v in dict(np.load(T / "a" / "shard_1_0000.npz")).items()}; a.pop("players"); np.savez(T / "g" / "shard_1_0000.npz", **a); r = check(str(T / "g" / "shard_*.npz")); check_("champs d'observation manquants : detecte", r["problemes"]["champs_manquants"] == 1)
(T / "h").mkdir(); shard(T / "h" / "shard_1_0000.npz", 30, [0, 1], last_at=1); shard(T / "h" / "shard_2_0000.npz", 30, [0, 1], last_at=1); import shutil; r = check(str(T / "h" / "shard_*.npz")); check_("meme episode dans deux shards, contenus identiques : doublon identique signale", r["problemes"]["doublon_identique"] > 0)
import time; t0 = time.time(); r = check(str(pathlib.Path(__file__).resolve().parents[2] / "data" / "demos_v5" / "shard_*.npz")); print(f"duree du controle de demos_v5 (47 315 decisions) : {time.time() - t0:.1f} s")
print("corpus reel demos_v5 :", {k: r[k] for k in ("shards", "episodes", "decisions", "problemes", "propre")})
print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
