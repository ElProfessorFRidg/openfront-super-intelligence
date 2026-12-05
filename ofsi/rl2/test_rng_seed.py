"""Le flux RNG apres construction d'un NeuralAgent ne depend pas du cache de modele (1re partie d'un processus == suivantes)."""
import os, sys, glob, torch
from ofsi.rl2.league import NeuralAgent

def state_after(seed):
    NeuralAgent("%s" % CK, device="cpu", seed=seed); return torch.rand(4).tolist()

CK = sorted(glob.glob("runs/_snap/*.pt"))[0]
NeuralAgent._cache.clear()
a = state_after(7); b = state_after(7)            # a : cache froid, b : cache chaud
assert a == b, ("RNG depend du cache", a, b)
os.environ["OFSI_RNG_LEGACY"] = "1"; NeuralAgent._cache.clear()
c = state_after(7); d = state_after(7)
assert c != d, "le mode legacy doit reproduire l'ancien defaut (utile pour rejouer les benchmarks existants)"
print("test_rng_seed : OK")
