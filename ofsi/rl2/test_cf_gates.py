"""STR-014 : portes de fidelite du contrefactuel (fixtures : desaccord initial, troupes differentes a tuiles egales, observation manquante, fenetre partielle)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2.counterfactual_at import same_state, fidelity_gate
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
ref = {"tiles": 100, "troops": 5000, "gold": 10, "units": {"City": 1}}
check("identique : aucun champ different", same_state(dict(ref), ref) == [])
check("troupes differentes a tuiles egales : detecte", same_state({**ref, "troops": 4999}, ref) == ["troops"])
check("unites differentes : detecte", same_state({**ref, "units": {"City": 2}}, ref) == ["units"])
check("champ absent du rejeu : difference (pas de ok par defaut)", "gold" in same_state({"tiles": 100, "troops": 5000, "units": {"City": 1}}, ref))
g = fidelity_gate([], [[], [], []], 3); check("deux portes OK -> passe", g["passe"])
check("etat initial different -> ne passe PAS", not fidelity_gate(["troops"], [[], [], []], 3)["passe"])
check("fenetre PARTIELLE (2/3) -> ne passe PAS", not fidelity_gate([], [[], []], 3)["passe"])
check("observation manquante -> ne passe PAS", not fidelity_gate([], [[], ["observation_manquante"], []], 3)["passe"])
check("aucune comparaison -> ne passe PAS", not fidelity_gate([], [], 0)["passe"])
print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
