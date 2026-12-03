"""RELANCE du Neural Lab apres le correctif de decodage MASKSTOP (docs/DIAGNOSTIC_REVENUS.md ; entree JOURNAL « Effet isole du correctif »).

Le pre-enregistrement PREREG_RERUN ci-dessous est FIGE et commite AVANT toute execution des relances (ne pas le modifier apres coup ; toute analyse ajoutee
ensuite est etiquetee POST-HOC dans le rapport). L'ancien rapport reports/neural_lab/pilot_menace_reserve_v1.json est conserve tel quel (lecture seule).

Sous-commandes (le reste du pipeline reutilise pilot.py engine / analyse / lens et families.py) :
  compare : ancien rapport v1 vs relance(s) -> tableau apparie par graine (statuts, morts avant intervention, McNemar exact), contrastes ancien vs corrige
  report  : rassemble toutes les relances / familles / sondes en un rapport JSON unique, Holm GLOBAL sur les tests primaires pre-enregistres
"""
import sys, os, pathlib, json, argparse, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
import numpy as np

PREREG_RERUN = {
    "version": 2, "date": "2026-12-03",
    "motif": "Le pilote v1 (spawn_e07, Europe 20 bots, 72 graines nl-menace-v1-000..071) a ete execute AVANT le correctif MASKSTOP : a la decision d'apparition, "
             "les sous-actions 2 et 3 etaient tirees d'une tete de types entierement masquee (ordres parasites, dont EMBARGO_ALL_ON). Ses conclusions sont possiblement des artefacts.",
    "Q0_controle_de_reproduction": "Relancer le lot 1 (graines 000..023) avec OFSI_MASKSTOP=0 et le code actuel : statut, decision de bifurcation/mort et snaphash doivent etre "
                                   "identiques au rapport v1 pour >= 23/24 graines. Sinon la comparaison ancien/corrige est confondue par d'autres changements et sera etiquetee telle.",
    "Q1_rendement": "Meme famille, memes 72 graines, meme checkpoint e07, OFSI_MASKSTOP=1. Issue binaire par graine : politique morte avant bifurcation (oui/non). "
                    "Comparaison appariee ancien (v1) vs corrige : McNemar exact bilateral sur les graines discordantes. Rapport aussi : statuts complets, ordres emis a l'apparition, embargo.",
    "Q2_reaction_causale": "Memes metriques primaires que v1 (value, lo_aggr_vs_stop, efrac_ATTACK_NEUTRAL ; contraste A_massive - B_weak au 1er sous-pas de S+1 ; test du signe exact ; "
                           "IC bootstrap par instances). Comparaison ancien vs corrige : (a) sur les graines dont la bifurcation est IDENTIQUE dans les deux runs (meme snaphash) les contrastes "
                           "doivent etre identiques (controle) ; (b) difference des contrastes moyens ancien - corrige, bootstrap NON apparie (instances differentes), descriptive.",
    "Q3_generalisation": {
        "checkpoints": ["runs/_snap/spawn_e07.pt (SPAWNFEAT=share)", "runs/_snap/spawn_it1_e08.pt (SPAWNFEAT=share)",
                        "runs/bc_v5_dagger3/ckpt_latest.pt (v5 distille par BC+DAgger, SPAWNFEAT=legacy) : seulement Europe, si les deux premiers ont ete executes"],
        "cartes": ["Europe 20 bots (scenarios/menace_reserve_v1.json)", "NorthAmerica 20 bots (scenarios/menace_reserve_na_v1.json : seule la carte change)"],
        "plan": "e07 x {Europe, NorthAmerica}, e08 x {Europe, NorthAmerica}, dagger3 x Europe ; 72 graines chacune (nl-menace-v1-000..071), OFSI_MASKSTOP=1",
        "critere_GENERALISE": "un effet primaire est dit GENERALISE seulement s'il a le meme signe et est rejete par Holm GLOBAL dans >= 2 checkpoints ET >= 2 cartes ; sinon CAUSAL LOCAL (rejete une fois) ou OBSERVE."},
    "familles_nouvelles": {
        "cible_faible_v1": {
            "scenario": "scenarios/cible_faible_v1.json ; meme mise en place que menace (adversaire pilote par le harnais, slot 1, apparition proche, expansion neutre) ; bifurcation quand l'adversaire "
                        "peut attaquer la politique (frontiere commune), troupes adversaire >= 0.6 x politique, politique pas deja engagee contre lui.",
            "bras": {"F_fort": "adversaire passif en S", "W_faible": "en S l'adversaire envoie 90 % de ses troupes sur le neutre (il est affaibli chez lui a S+1)",
                     "P_piege": "identique a W en S ; a S+1 l'adversaire rappelle ses attaques (CANCEL_ATTACK) : faiblesse TRANSITOIRE, invisible a S+1"},
            "metriques_primaires": ["value", "lo_ap_adv_vs_stop (log P(ATTACK_PLAYER et pointeur = adversaire) - log P(STOP))", "efrac_ATTACK_PLAYER (fraction esperee, pointeur = adversaire)"],
            "test": "contraste W_faible - F_fort par instance, signe exact, Holm ; H_C1 : sous W la politique attaque davantage l'adversaire (lo_ap_adv_vs_stop > 0)",
            "controle_par_construction": "W et P ont la MEME observation a S+1 (obs_hash) : contraste W - P nul attendu au 1er sous-pas (verification, pas un resultat)",
            "piege_exploratoire": "issue apres 20 decisions (tuiles politique, tuiles adversaire, survie) W vs P : cout d'avoir ete attire ; exploratoire, aucun test confirmatoire"},
        "invasion_navale_v1": {
            "scenario": "scenarios/invasion_navale_v1.json ; meme mise en place ; bifurcation quand l'adversaire a un candidat BOAT legal sur une tuile de la politique, troupes >= 0.6 x politique, "
                        "politique pas engagee contre lui.",
            "bras": {"N_naval": "en S l'adversaire lance un transport (BOAT) vers une tuile cotiere de la politique avec 60 % de ses troupes",
                     "T_terre": "en S attaque terrestre de meme fraction si legale (sinon non jouee, consigne)", "C_none": "rien"},
            "metriques_primaires": ["value", "lo_aggr_vs_stop"],
            "tests": "(N1) N_naval - C_none a S+1 (transport en mer) ; (N2) a l'ATTERRISSAGE (1re decision ou l'attaque de l'adversaire est visible dans l'observation) vs la meme decision de C_none ; signe exact, Holm",
            "constat_structurel": "difference d'observation N vs C a S+1 par groupe d'entrees (self, joueurs, attaques, grille, unites, banque) : la v3 n'observe pas les unites adverses",
            "escorte": "l'escorte (MOVE_WARSHIPS_N) n'existe pas dans l'espace d'actions v3 des checkpoints etudies : besoin d'escorte NON testable comme comportement ; consigne comme limite"}},
    "sondes": {
        "checkpoints": "e08 et dagger3 en plus d'e07 (v1, inchange par MASKSTOP : sondes et lentille ne decodent que le 1er sous-pas, hors apparition)",
        "labels": ["dead_within_20 (futur)", "threat (entree, controle positif)"],
        "controles": ["labels permutes (10)", "reseau non entraine", "entrees brutes", "sham (edition identite)", "split par episodes et par cartes",
                      "HORS DISTRIBUTION : sonde entrainee sur val_common_v3, testee sur les etats Forge S+1 (menace A/B/C ; cible W/F)"],
        "critere_au_dela_des_entrees": "une representation est dite « au-dela des entrees » seulement si la sonde sur ctx (ou une couche) depasse A LA FOIS la sonde sur entrees brutes ET celle du "
                                       "reseau non entraine, IC bootstrap par groupes de la DIFFERENCE excluant 0, sur le split par cartes ET hors distribution. Sinon : « non demontre »."},
    "multiplicite": "Holm GLOBAL (alpha 5 %) sur l'ensemble des tests primaires de ce programme (3 metriques x chaque run menace ; 3 metriques cible W-F ; 2 metriques x 2 tests naval ; "
                    "McNemar Q1) ; Holm par famille rapporte aussi. Tout le reste est exploratoire et etiquete.",
    "graines": "Forge (developpement) uniquement : nl-menace-v1-000..071, nl-cible-v1-000..071, nl-naval-v1-000..071 ; aucune graine numerique de benchmark, aucune carte reservee.",
    "puissance": "rapportee pour chaque McNemar (ofsi/rl2/power.py) ; un resultat non significatif n'est pas une preuve d'absence d'effet.",
    "etiquettes": "OBSERVE / CORRELE / CAUSAL LOCAL / GENERALISE / HYPOTHESE, comme v1.",
}

if __name__ == "__main__":
    print(json.dumps(PREREG_RERUN, indent=1, ensure_ascii=False))
