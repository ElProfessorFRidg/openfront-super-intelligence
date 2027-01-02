"""Registre des fiches SkillSpec : chargement, validation, unicite (id, version), references generateur -> evaluateur, verrou `active`.

Le verrou ACTIVE_ALLOWED = False est volontaire : aucune fiche ne peut etre declaree `active` (professeur produisant des labels) tant que les
falsifications prealables (docs/ACADEMIE_PROFESSEURS.md §5) n'ont pas ete faites. Le lever est une decision humaine, consignee au journal."""
import pathlib
from ofsi.rl2.academy import skillspec as SS

ACTIVE_ALLOWED = False
SPEC_DIR = pathlib.Path(__file__).resolve().parent / "specs"


class Registry:
    def __init__(self, active_allowed=ACTIVE_ALLOWED):
        self.specs, self.active_allowed = {}, active_allowed

    def register(self, spec):
        """Ajoute une fiche valide ; leve ValueError avec toutes les erreurs sinon."""
        E = SS.validate(spec)
        if spec.key in self.specs: E.append(f"fiche {spec.id}@{spec.version} deja enregistree")
        if spec.status == "active" and not self.active_allowed: E.append(f"R9 : {spec.id} 'active' refuse (verrou ACTIVE_ALLOWED=False : aucun professeur actif a ce stade)")
        if E: raise ValueError(f"{spec.id}@{spec.version} : " + " | ".join(E))
        self.specs[spec.key] = spec
        return spec

    def by_id(self, sid):
        c = [s for (i, _), s in self.specs.items() if i == sid]
        return max(c, key=lambda s: tuple(int(x) for x in s.version.split("."))) if c else None

    def cross_check(self):
        """Erreurs de coherence entre fiches : evaluateur absent, evaluateur qui n'est pas un evaluateur, evaluateur partage avec son propre generateur."""
        E = []
        for s in self.specs.values():
            if s.role != "generator": continue
            ev = self.by_id(s.evaluator)
            if ev is None: E.append(f"{s.id} : evaluateur {s.evaluator!r} non enregistre")
            elif ev.role != "evaluator": E.append(f"{s.id} : {s.evaluator!r} n'est pas un evaluateur (role {ev.role!r})")
            elif ev.family != s.family: E.append(f"{s.id} : evaluateur de famille {ev.family!r} != {s.family!r}")
        return E

    def generators(self): return [s for s in self.specs.values() if s.role == "generator"]

    def planned_types(self):
        """Types d'action que les fiches GENERATRICES prevoient de couvrir (planifie, pas emis)."""
        return sorted({a for s in self.generators() for a in s.actions})


def load_dir(path=SPEC_DIR, active_allowed=ACTIVE_ALLOWED):
    reg = Registry(active_allowed)
    for f in sorted(pathlib.Path(path).glob("*.json")): reg.register(SS.load(f))
    E = reg.cross_check()
    if E: raise ValueError(" | ".join(E))
    return reg
