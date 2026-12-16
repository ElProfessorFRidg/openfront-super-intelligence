"""Test sequentiel (SPRT de Wald) pour evaluations APPARIEES : fonctions pures, equivalent JavaScript = stats.js (sprt, sprtBounds), teste contre celui-ci.

Hypotheses sur les seules paires DISCORDANTES (b = B seul gagne, c = A seul gagne) : H0 : P(B gagne | discordante) = 0,5 ; H1 : P = p1 (> 0,5).
Le protocole (alpha, beta, p1, max_discordant) est PREENREGISTRE avant de regarder les donnees : il est valide, canonise, empreinte, puis journalise
(ext_notebook) ; aucun arret anticipe n'est permis hors de ce protocole, et un protocole ne se remplace jamais.
Bornes de Wald : arret « B meilleur » si LLR >= ln((1-beta)/alpha), arret « pas d'avantage au niveau p1 » si LLR <= ln(beta/(1-alpha)).
Limites : test unilateral (B meilleur que A) ; la troncature a max_discordant paires discordantes est un arret non concluant, jamais une victoire."""
import hashlib, json, math


def canonical(alpha, beta, p1, max_discordant):
    """Valide et canonise le protocole ; leve ValueError sinon."""
    def num(v, name):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v): raise ValueError(f"{name} : nombre fini attendu")
        return float(v)
    alpha, beta, p1 = num(alpha, "alpha"), num(beta, "beta"), num(p1, "p1")
    if not 0 < alpha <= 0.2: raise ValueError("alpha : dans ]0 ; 0,2]")
    if not 0 < beta <= 0.5: raise ValueError("beta : dans ]0 ; 0,5]")
    if not 0.5 < p1 < 1: raise ValueError("p1 : dans ]0,5 ; 1[ (probabilite que B gagne parmi les paires discordantes sous H1)")
    if type(max_discordant) is not int or not 5 <= max_discordant <= 100000: raise ValueError("max_discordant : entier entre 5 et 100000")
    return {"test": "sprt@1", "alpha": alpha, "beta": beta, "p1": p1, "max_discordant": max_discordant}


def protocol_sha(proto): return hashlib.sha256(json.dumps(proto, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def bounds(alpha, beta):
    return {"upper": math.log((1 - beta) / alpha), "lower": math.log(beta / (1 - alpha))}


def sprt(b, c, alpha, beta, p1, max_discordant):
    """LLR et decision pour b/c paires discordantes. decision : continuer | B_meilleur | pas_d_avantage | tronque_non_concluant."""
    llr = b * math.log(2 * p1) + c * math.log(2 * (1 - p1)); bd = bounds(alpha, beta); n = b + c
    if llr >= bd["upper"]: d = "B_meilleur"
    elif llr <= bd["lower"]: d = "pas_d_avantage"
    elif n >= max_discordant: d = "tronque_non_concluant"
    else: d = "continuer"
    return {"llr": llr, "lower": bd["lower"], "upper": bd["upper"], "n_discordantes": n, "decision": d}
