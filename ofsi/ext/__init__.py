"""Agents de reference EXTERNES (prefixe `ext:` de make_agent). Reimplementations OFSI ecrites depuis une specification en prose (docs/SPEC_*.md) ;
aucun code tiers n'est copie ici. Les poids tiers ne sont jamais versionnes : ils sont lus hors depot et verifies par SHA-256."""


def make_ext_agent(spec, seed=0):
    """spec = 'ext:<nom>[:options...]'. Seul 'alphafront' existe (voir ofsi/ext/alphafront.py)."""
    parts = spec.split(":")
    if len(parts) < 2 or parts[0] != "ext": raise ValueError(f"spec ext invalide : {spec!r}")
    if parts[1] == "alphafront":
        from ofsi.ext.alphafront import make_from_spec
        return make_from_spec(spec, seed=seed)
    raise ValueError(f"agent externe inconnu : {parts[1]!r} (connus : alphafront)")
