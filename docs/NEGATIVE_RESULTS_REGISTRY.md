# Registre des expériences négatives, suspendues ou non confirmées (STR-124)

Ce registre est tenu à jour à chaque verdict. Un résultat négatif obtenu sur un élève faible ne réfute pas forcément la méthode sur un élève plus fort. On distingue quatre causes :
- **défaut démontré** : ne pas répéter sans un changement pertinent ;
- **échec de mise en œuvre** ;
- **puissance insuffisante** ;
- **échec dépendant de la maturité** : réexaminer au prochain jalon.

Les déclencheurs de réexamen sont des jalons mesurables, jamais une simple durée. À chaque jalon, on choisit selon l'impact et le coût ; on ne relance pas toutes les pistes.

## Feuille de route en cinq objectifs (STR-124 ; chevauchements permis, pas de calendrier rigide)
1. Consolider les fondamentaux et la conversion en victoire. **En cours** : D1 a donné it4 > it3 ; DAgger it5 en collecte.
2. Généralisation géographique multicartes et anti-oubli (STR-122/123). **Planifié** après D2.
3. Dépasser le professeur sur un protocole comparable : D2 (it4 contre v5) en préparation, puis D3 (contre `sam_pression`).
4. Planification, anticipation, self-play et adaptation avancés.
5. Découverte autonome de stratégies nouvelles.

## Entrées (sources : `docs/PROOF_MATRIX.md`, verdicts publiés)

| Méthode / hypothèse | Checkpoint, profil | Budget, protocole | Résultat (IC) | Cause | Prérequis manquants | Déclencheur de réexamen | Arrêt |
|---|---|---|---|---|---|---|---|
| PPO depuis dagger3 (d3, d3b) contre v5 | dagger3, obs v3 | horizon 2500, 30 paires | 8/30 (p = 0,019) et 6/30 (p = 0,0023) sous v5 | maturité probable + défaut démontré (descripteur de spawn invisible, corrigé depuis) | élève compétent (≥ niveau professeur), valeur calibrée, ancre KL éprouvée | nouveau champion confirmé ≥ v5, ou critique calibrée mesurée | dégradation confirmée sur un élève compétent |
| H5 : DAgger long it3 > it2b | it2b → it3 | 270 paires, bloc 78 M | 120 contre 117/270, p = 0,82 : NON CONFIRMÉE | puissance insuffisante (270 paires) + professeur faible à l'époque | professeur plus fort (`sam_pression`), plus de paires | **dépassé** : D1 (distillation `sam_pression`) donne it4 > it3 | — |
| E1 : décodage de l'apparition (it3) | it3 | bloc 91 M | survie +9,0 pts, Holm 0,079 : NON CONFIRMÉE | puissance insuffisante | — | élève suivant (it5) avec un spawn appris différent | 2 non-confirmations à puissance suffisante |
| E2 : règle `hold` > v5 | professeur scripté | bloc 92 M | −1,94 pt, IC [−6,97 ; +3,10] : NON CONFIRMÉE | hétérogénéité NorthAmerica/Europe | modèle de menace par carte | généralisation géographique (objectif 2) | — |
| E6 : ablation de la rupture d'alliance | `sam_pression` | 1 080 paires, bloc 98 M | 0,00 pt, IC [−2,69 ; +2,69] : NON CONFIRMÉ | puissance 0,28 pour 2 pts | — | si la rupture devient coûteuse dans un autre contexte (cartes ou bots) | — |
| Professeurs spécialisés v4 (modules de mécaniques) | v4 | `benchmarks/t4prof_*.json` | neutres ou nuisibles | mise en œuvre ou maturité ? non tranché | élève capable d'utiliser les mécaniques (naval, SAM) | représentation enrichie validée (obs v4 entraînée) | — |
| World en parties complètes | v5, PPO d3, dagger3 | 6 parties chacun | 0/18 victoires (2ᵉ place au mieux) | descriptif (n = 6) | généralisation géographique | objectif 2 (STR-122) | — |
| Survie it4 contre it3 (secondaire D1) | it3 → it4 | 1 080 paires | +1,57 pt, IC [−2,37 ; +5,51] : NON CONFIRMÉ | puissance (secondaire) | — | D2/D3 (survie rapportée en secondaire) | — |
| D2 : élève it4 (distillé de `sam_pression`) contre v5 | it4 contre teacher5, obs v3 | 1 080 paires appariées, bloc 83 M, NorthAmerica 20/100 bots | victoires −3,80 pts, IC95 [−7,49 ; −0,09], p = 0,0500 : NON_CONCLUANT ; **survie −23,15 pts, p_holm = 1,4e-33 : PIRE** → it4 ne bat pas v5 | déficit de survie persistant (même symptôme que it2/it3) ; plafond du professeur possible | diagnostic des morts (proposition 1, CHALLENGES 19/12) | élève suivant (it5) ou garde-fou de survie, sur bloc neuf pré-enregistré | survie encore pire de > 10 pts après une correction ciblée |
| D2bis : élève it5 (DAgger) contre v5 | it5 (spawngreedy, SHA d0533cf1) contre teacher5 | 1 080 paires, bloc 84 M, NorthAmerica 20/100 bots | victoires +3,98 pts, IC95 [0,20 ; 7,75], p = 0,044 (fragile : une paire bascule p à 0,055) ; **survie −19,26 pts, p_holm = 3,1e-25 : PIRE** → it5 ne bat pas v5 | apparition concentrée et morts précoces (37 avant le pas 200 contre 3) ; déficit de survie persistant depuis it2 | contradicteur 21/12 (CHALLENGES) | garde-fou de survie ou diversité d'apparition, criblage sur bloc neuf | survie encore pire de > 10 pts après correction ciblée |
| S1 : garde-fou GUARD (v5 reprend la main en danger) | it5 + v5 contre teacher5 | criblage, 270 paires, bloc 85 M, NorthAmerica 20/100 bots | victoires +8,89 pts (p_holm = 0,048) mais **survie −11,48 pts, IC95 [−18,16 ; −4,71], p_holm = 0,0093 : ABANDON** | intervention peut-être trop tardive ; 38 % des décisions viennent de v5 | contradicteur S1 (CHALLENGES) | déclenchement plus précoce, ou élève it6 meilleur à l'ouverture, sur bloc neuf | survie encore pire de > 10 pts |

À compléter à chaque nouveau verdict (D2, D3, programme géographique).
