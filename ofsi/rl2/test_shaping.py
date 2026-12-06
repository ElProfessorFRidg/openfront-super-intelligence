"""STR-043 : identite telescopique du faconnage potentiel actualise (invariance de politique) et comportement historique inchange."""
import random
from ofsi.rl2.vecenv2 import shaped_reward, SHAPE


def disc_shape(pots, gamma, mode_gamma, terminal=True):
    """Somme actualisee des termes de faconnage le long d'une trajectoire de potentiels pots[0..T] (pots[T] = etat terminal)."""
    tot = 0.0
    for t in range(1, len(pots)):
        tot += (gamma ** (t - 1)) * shaped_reward(pots[t - 1], pots[t], mode_gamma, terminal and t == len(pots) - 1)
    return tot


def test_discounted_shaping_is_path_independent():
    g = 0.997; a = [0.0, 0.3, 0.9, 0.2, 1.1]; b = [0.0, 0.1, 0.1, 0.5, 0.4, 0.8, 1.0, 0.7]; c = [0.0, 1.2]
    s = [disc_shape(x, g, g) for x in (a, b, c)]
    assert all(abs(v - (-SHAPE * 0.0)) < 1e-9 for v in s), s            # Phi_0 = 0 et Phi(terminal)=0 : somme actualisee nulle, quel que soit le chemin


def test_nonzero_start_potential():
    g = 0.99; s = disc_shape([0.4, 0.9, 0.2], g, g); assert abs(s - (-SHAPE * 0.4)) < 1e-9


def test_historical_form_not_invariant():
    g = 0.997; a = [0.0, 0.3, 0.9, 0.2, 1.1]; b = [0.0, 1.1]
    assert abs(disc_shape(a, g, None) - disc_shape(b, g, None)) > 1e-3       # forme historique : depend du chemin (potentiel terminal conserve + pas d'actualisation)


def test_truncation_keeps_potential():
    assert shaped_reward(0.2, 0.5, 0.99, False) == SHAPE * (0.99 * 0.5 - 0.2)
    assert shaped_reward(0.2, 0.5, None, False) == SHAPE * 0.3


def test_random_paths_invariance():
    rnd = random.Random(1); g = 0.995
    for _ in range(50):
        T = rnd.randint(1, 30); p = [0.0] + [rnd.random() * 1.2 for _ in range(T)]
        assert abs(disc_shape(p, g, g)) < 1e-9


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
