"""Interface de PROPOSITION STRUCTUREE avec abstention (STR-080B/C) : un professeur-generateur ne renvoie pas « l'action optimale » mais
un ensemble d'options classees, ou une abstention motivee. Aucun professeur n'implemente cette interface a ce stade (squelette).

Contrat (verifie par `check`) :
  - abstention XOR options : une abstention porte un motif (code de la fiche) et aucune option ; sinon au moins une option ;
  - chaque option a un type de la fiche et est LEGALE selon les masques exacts de la decision (type_mask, ptr_mask de space.build_obs) ;
    les types sans pointeur (space.NO_PTR) n'ont pas de pointeur ;
  - au plus une option par type (space.M_SUB interdit les doublons de type dans une decision) ; le prefixe deja choisi est respecte ;
  - confiance dans [0, 1] ou None (non calibree : declaree comme telle).
L'arbitrage entre competences, l'execution et les budgets residuels NE sont PAS implementes : ils relevent d'un generaliste candidat futur."""
from dataclasses import dataclass, field
from typing import Protocol
import numpy as np
from ofsi.rl2 import space as S


@dataclass(frozen=True)
class Option:
    type: str
    ptr: int | None = None
    param: float | int | None = None
    score: float | None = None
    rationale: str = ""


@dataclass
class ProposalSet:
    skill_id: str
    skill_version: str
    options: tuple = ()
    abstain: bool = False
    abstain_reason: str | None = None
    confidence: float | None = None
    preconditions: dict = field(default_factory=dict)          # id de precondition de la fiche -> bool evalue sur l'etat


class SkillTeacher(Protocol):
    """Ce qu'un futur professeur-generateur devra fournir. `propose` ne modifie jamais l'etat et ne consulte que ce que sa fiche declare."""
    spec: object
    def propose(self, obs, st, costs, cands, prefix=()) -> ProposalSet: ...


def check(ps, spec, obs, prefix=()):
    """Erreurs de contrat d'une proposition (vide = conforme). `prefix` = types deja choisis dans la decision (noms)."""
    E = []
    if (ps.skill_id, ps.skill_version) != (spec.id, spec.version): E.append(f"proposition de {ps.skill_id}@{ps.skill_version} != fiche {spec.id}@{spec.version}")
    if ps.abstain:
        if ps.options: E.append("abstention avec options")
        codes = {c.get("code") for c in (spec.cases or {}).get("abstention", [])}
        if not ps.abstain_reason: E.append("abstention sans motif")
        elif ps.abstain_reason not in codes: E.append(f"motif d'abstention {ps.abstain_reason!r} absent de la fiche {sorted(c for c in codes if c)}")
        return E
    if not ps.options: E.append("ni option ni abstention")
    if ps.confidence is not None and not (0.0 <= ps.confidence <= 1.0): E.append(f"confiance {ps.confidence} hors [0, 1]")
    seen = set(prefix)
    if len(prefix) >= S.M_SUB: E.append(f"prefixe plein ({len(prefix)} >= M_SUB={S.M_SUB}) : seule l'abstention est possible")
    tm, pm = obs["type_mask"], obs["ptr_mask"]
    for o in ps.options:
        if o.type not in (spec.actions or []): E.append(f"type {o.type!r} hors de la fiche"); continue
        if o.type not in S.T: E.append(f"type {o.type!r} absent de l'espace d'actions de ce processus"); continue
        t = S.T[o.type]
        if o.type in seen: E.append(f"type {o.type!r} en double (prefixe ou options)")
        seen.add(o.type)
        if not tm[t]: E.append(f"{o.type} illegal (type_mask)"); continue
        if t in S.NO_PTR:
            if o.ptr is not None: E.append(f"{o.type} ne prend pas de pointeur")
        elif o.ptr is None or not (0 <= o.ptr < pm.shape[1]) or not pm[t, o.ptr]: E.append(f"{o.type} : pointeur {o.ptr} illegal (ptr_mask)")
        if o.param is not None and not S.USES_PARAM[t]: E.append(f"{o.type} ne prend pas de parametre")
        if isinstance(o.param, float) and not (0.0 < o.param <= 1.0): E.append(f"{o.type} : fraction {o.param} hors ]0, 1]")
    return E


def mask_digest(obs):
    """Empreinte des masques de la decision (provenance) : SHA-256 de type_mask + ptr_mask."""
    import hashlib
    h = hashlib.sha256(); h.update(np.asarray(obs["type_mask"], bool).tobytes()); h.update(np.asarray(obs["ptr_mask"], bool).tobytes()); return h.hexdigest()
