"""STR-042 : les graines moteur d'entrainement sont uniques entre processus, entre graines d'entrainement et entre reprises ; stables pour un meme plan."""
from ofsi.rl2.vecenv2 import episode_seed
from ofsi.rl2.vecenv2_proc import worker_ns


def seeds(run_seed, upd0, n_workers, n_ep):
    return [episode_seed(worker_ns(f"s{run_seed}u{upd0}-", i), c) for i in range(n_workers) for c in range(1, n_ep + 1)]


def test_unique_between_workers():
    s = seeds(0, 0, 4, 50); assert len(set(s)) == len(s) == 200


def test_unique_between_resume_and_runs():
    a, b, c = seeds(0, 0, 4, 20), seeds(0, 157, 4, 20), seeds(1, 0, 4, 20); assert not (set(a) & set(b)) and not (set(a) & set(c)) and not (set(b) & set(c))


def test_stable_for_same_plan():
    assert seeds(3, 10, 4, 10) == seeds(3, 10, 4, 10)


def test_legacy_default_unchanged():
    assert episode_seed("w", 1) == "w00000001"


def test_selfplay_namespace():
    from ofsi.rl2.vecselfplay import selfplay_seed
    assert selfplay_seed("", 1) == "sp00000001"                      # legacy inchange
    a = {selfplay_seed("s0u0-", c) for c in range(1, 50)}; b = {selfplay_seed("s0u157-", c) for c in range(1, 50)}; c = {selfplay_seed("s1u0-", c) for c in range(1, 50)}
    assert len(a) == 49 and not (a & b) and not (a & c) and not (b & c)    # STR-083 B : deux runs / reprises / graines d'entrainement ne collisionnent plus


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
