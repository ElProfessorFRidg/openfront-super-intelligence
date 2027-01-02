"""STR-031A (point de depart) : inventaire REPRODUCTIBLE des limites de l'observation et de l'espace d'actions, extrait du code (space.py/env2.py), pour documenter ce que le reseau peut percevoir.
N'affirme RIEN sur l'impact strategique de ces limites (a mesurer). Usage : OFSI_OBS=v3 OFSI_FRACS=fine python ofsi/rl2/audit_obs_limits.py > docs/OBS_LIMITS.md"""
import sys, pathlib, os
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import space as S
from ofsi.rl2.env2 import TTL
print(f"# Limites de l'observation et des actions (extraites du code, profil OFSI_OBS={S.OBS_PROFILE}, OFSI_FRACS={S.FRAC_PROFILE})\n")
print("| Element | Capacite | Remarque |\n|---|---|---|")
print(f"| Joueurs observes | {S.N_PLAYERS} (+ agregat des autres : {bool(S.AGG)}) | tri par pertinence stricte ; les autres joueurs ne sont visibles que via l'agregat |")
print(f"| Unites propres | {S.N_UNITS} | |\n| Attaques (tenseur) | {S.N_ATT} | |\n| Grille spatiale | {S.G}x{S.G}, 4 canaux | rafraichie tous les 5 pas (`env2._grid`) |")
print(f"| Types d'action | {S.NT} | M_SUB = {S.M_SUB} ordres par decision, un seul ordre par type |\n| Fractions de troupes | {len(S.FRACS)} niveaux ({float(S.FRACS[0]):.4f} a {float(S.FRACS[-1]):.2f}) | profil `{S.FRAC_PROFILE}` |")
print("\n## Banques de candidats (pointeurs)\n\n| Domaine | Taille |\n|---|---|")
for n, sz in S.DOM: print(f"| {n} | {sz} |")
print("\n## Duree de vie des caches de candidats (decisions)\n\n| Requete | TTL |\n|---|---|")
for k, v in TTL.items(): print(f"| {k} | {v} |")
if S.V4:                                                    # profil v4 (OPT-IN) : vues et jetons ajoutes (sortie v2/v3 inchangee)
    from ofsi.rl2.env2 import V4_EVERY, NAVAL_TRACK
    print("\n## Profil v4 : vues ajoutees (adapter/views4.mts, lecture seule)\n\n| Vue | Forme | Emprise | Rafraichissement |\n|---|---|---|---|")
    print(f"| V1 `grid` (elargie) | {S.G1C}x{S.G}x{S.G} | canaux 0-3 = grille v3 ; {S.NV} canaux V4 sur le meme reseau de cellules (proportions de la carte, masque `onmap`) | 0-3 : 5 pas ; autres : {V4_EVERY} pas |")
    print(f"| V2 `grid_reg` | {S.NV}x{S.G}x{S.G} | carre centre sur mon territoire + 50 % (cote >= 64 tuiles) | {V4_EVERY} pas |")
    print(f"| V3 `grid_loc` | {S.NV}x{S.G}x{S.G} | 64x64 tuiles autour du front visible / de la cote du 1er candidat boat | {V4_EVERY} pas |")
    print(f"| V4 `naval` | {S.N_NAV}x{S.FN} (+ `nmask`) | navires de guerre, transports, marchands, ports VISIBLES de tous les joueurs | {V4_EVERY} pas |")
    print(f"| banque `boat` enrichie | colonnes {S.BOATX_OFF}-{S.BOATX_OFF + S.BOATX - 1} | distance depart->cible, navires de guerre adverses/propres a portee | avec les candidats (TTL 8) |")
    print("\nCanaux V4 : " + ", ".join(f"`{c}`" for c in S.V4_CH) + f"\n\nSuivi des transports (OFSI_NAVAL_TRACK) : {'actif' if NAVAL_TRACK else 'inactif'}.")
print("\n## Limites connues (code, non mesurees en jeu)\n\n- La banque nucleaire n'est construite que pour l'Atom Bomb ; H/MIRV reutilisent ces tuiles (voir docs/AUDIT_ACTIONS.md).\n- MOVE_WARSHIPS envoie TOUS les navires vers un point unique.\n- Les masques d'actions viennent de l'observation initiale ; le budget residuel apres un premier ordre n'est pas recalcule (STR-020).\n- Une action legale peut etre absente des banques (candidats tronques) ; l'ampleur de cette perte n'est pas mesuree.")
