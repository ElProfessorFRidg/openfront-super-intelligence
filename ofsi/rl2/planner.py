"""Planification par recherche sur SNAPSHOTS EXACTS du moteur (MISSION §25).
A certains pas de decision : snapshot -> pour chaque action candidate (celle du professeur + alternatives LEGALES de counterfactual.alternatives) -> restauration, simulation de
H decisions (action candidate puis professeur de rollout) -> score = progression vers la victoire reelle (victoire +3, mort -1). On ne s'ecarte du professeur que si le gain mesure depasse
`margin` (limite la malediction du vainqueur : un max sur des evaluations bruitees est biaise vers le haut). Le moteur et l'etat Python sont restaures EXACTEMENT apres la recherche."""
import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2.counterfactual import alternatives, play_from
from ofsi.rl2.teacher_v2 import TeacherV2


class PlannerAbort(RuntimeError):
    """Une restauration a echoue APRES le debut de la recherche : le moteur est dans un etat divergent (le runner n'est remplace qu'en cas de succes). La partie doit etre abandonnee, jamais poursuivie."""


def score(res):
    prog, alive, win, _ = res
    return 3.0 if win else (-1.0 if not alive else prog)


class Planner:
    def __init__(self, params=None, H=30, every=4, margin=0.05, rollout_seed=1000, keep=None):
        self.params, self.H, self.every, self.margin, self.rs, self.keep = params or {}, H, every, margin, rollout_seed, keep
        self.n_plans = 0; self.n_switch = 0; self.n_snap_invalid = 0; self.chosen = {}; self.gains = []; self.cost = 0      # cost = decisions SIMULEES au total (calcul de recherche reellement depense)

    def _search(self, sess, obs, base_acts, keep, H):
        """Une recherche. Retourne (actions a jouer, meilleur nom, ecart de score meilleur-professeur, calcul depense) ; (base_acts, None, 0, 0) si le snapshot est invalide."""
        st, costs, cands = sess.cur
        saved = (sess.step_i, dict(sess.cache), sess.grid_at, sess.last, sess.cur, sess.invalid_exec, sess.exec_n, sess.grid)        # STR-015 : `sess.grid` DOIT etre sauvegardee avec grid_at (sinon une grille future survit a la restauration)
        snap = sess.e.snapshot()
        try: sess.e.restore(snap)                      # VALIDATION : le snapshot doit etre restaurable ; une restauration immediate ne change pas l'etat (verifie par test) ; en cas d'echec le runner d'origine est conserve
        except Exception: self.n_snap_invalid += 1; return base_acts, None, 0.0, 0            # snapshot invalide (limite du moteur au commit epingle) : on ne planifie pas ce pas
        options = {"teacher": base_acts}; options.update(alternatives(obs, st, cands))
        if keep: options = {k: v for k, v in options.items() if k == "teacher" or k in keep}
        scores = {}; spent = 0
        try:
            for name, acts in options.items():
                sess.e.restore(snap); res = play_from(sess, acts, TeacherV2(seed=self.rs, **self.params), H); scores[name] = score(res); spent += res[3]
            sess.e.restore(snap)
        except Exception as e: raise PlannerAbort(str(e)[:200])
        sess.step_i, sess.cache, sess.grid_at, sess.last, sess.cur, sess.invalid_exec, sess.exec_n, sess.grid = saved       # etat identique a l'entree
        self.cost += spent; best = max(scores, key=scores.get); self.n_plans += 1; gap = scores[best] - scores["teacher"]
        if best != "teacher" and gap > self.margin:
            self.n_switch += 1; self.chosen[best] = self.chosen.get(best, 0) + 1; self.gains.append(gap); return options[best], best, gap, spent
        return base_acts, best, gap, spent

    def choose(self, sess, obs, base_acts, step):
        st, costs, cands = sess.cur
        if st.get("spawnPhase") or step % self.every != 0: return base_acts
        return self._search(sess, obs, base_acts, self.keep, self.H)[0]


TACTICAL_KEEP = ("alliance_avec_le_plus_fort", "rappel_attaque", "defense_post", "noop")


class HierPlanner(Planner):
    """Planification HIERARCHIQUE a budget (MISSION §25) : 
      niveau 0 REFLEXE   : l'action du professeur (aucun calcul ; c'est aussi le REPLI LEGAL si le budget est epuise) ;
      niveau 1 TACTIQUE  : declenche par une MENACE (attaques entrantes > `tactical_thresh` x mes troupes), peu d'options, horizon court ;
      niveau 2 STRATEGIQUE : toutes les options, horizon long, a un intervalle ADAPTATIF (« apprendre quand attendre ») : double (jusqu'a x4) apres une recherche sans changement d'action, revient a la base apres un changement ;
      budget total de decisions simulees par partie (`budget`) : au-dela, repli sur le niveau 0. Mesure du calcul : `cost` (decisions simulees reellement jouees dans les rollouts)."""
    def __init__(self, params=None, budget=None, deep_every=12, tactical_thresh=0.3, H_deep=30, H_tac=15, margin=0.05, rollout_seed=1000, max_mult=4):
        super().__init__(params, H=H_deep, every=1, margin=margin, rollout_seed=rollout_seed); self.budget, self.deep_every, self.tt, self.H_tac, self.max_mult = budget, deep_every, tactical_thresh, H_tac, max_mult
        self.mult = 1; self.next_deep = 0; self.last_tac = -10**9; self.levels = {"reflexe": 0, "tactique": 0, "strategique": 0}; self.n_fallback = 0

    def _afford(self, est): return self.budget is None or self.cost + est <= self.budget

    def choose(self, sess, obs, base_acts, step):
        st, costs, cands = sess.cur
        if st.get("spawnPhase"): return base_acts
        me = st["self"]; threat = sum(a["troops"] for a in st["incomingAttacks"] if not a["retreating"]); urgent = threat > self.tt * max(1, me["troops"])
        if step >= self.next_deep:                                                                # niveau 2 (strategique)
            if not self._afford(7 * self.H): self.n_fallback += 1; self.next_deep = step + self.deep_every; self.levels["reflexe"] += 1; return base_acts
            acts, best, gap, spent = self._search(sess, obs, base_acts, None, self.H); self.levels["strategique"] += 1
            self.mult = 1 if acts is not base_acts else min(self.max_mult, self.mult * 2); self.next_deep = step + self.deep_every * self.mult; return acts
        if urgent and step - self.last_tac >= 2:                                                  # niveau 1 (tactique)
            if not self._afford(5 * self.H_tac): self.n_fallback += 1; self.levels["reflexe"] += 1; return base_acts
            self.last_tac = step; self.levels["tactique"] += 1; return self._search(sess, obs, base_acts, TACTICAL_KEEP, self.H_tac)[0]
        self.levels["reflexe"] += 1; return base_acts                                              # niveau 0 (reflexe / repli)
