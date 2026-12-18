# Direction visuelle (prototype et implémentation)

Objectif : une console sobre et lisible, qui ne ressemble ni à l'ancienne (bleu nuit + turquoise, cartes bordées imbriquées) ni à un tableau de bord généré. Le contenu est une liste, pas une mosaïque.

## Principes
1. **Lignes, pas cartes.** Les objets (tâche, machine, élément à traiter) sont des lignes séparées par un filet. Une seule surface par écran ; une carte uniquement pour un bloc qui flotte (feuille, menu, fenêtre).
2. **L'encre pour agir, la couleur pour l'état.** Bouton principal en encre pleine (noir en clair, blanc cassé en sombre). Les couleurs ne servent qu'aux états, toujours doublées d'une forme et d'un mot.
3. **Une couleur d'accent, rare** : bleu cobalt, réservé aux liens, à la sélection, au focus et à la barre de progression d'une tâche en cours.
4. **Hiérarchie par la taille et la graisse**, quatre tailles seulement. Pas de capitales décoratives, pas de titres de section génériques.
5. **Aucune ombre** sauf feuilles, menus et fenêtres. Rayons : 8 px (boutons, champs), 14 px (feuilles). Pas de dégradé, pas de flou d'arrière-plan sauf la barre d'onglets.
6. **Thème** : suit le système par défaut ; la préférence déjà enregistrée (`ofsi-theme`) reste prioritaire.

## Jetons
```css
:root{ /* clair */
  --bg:#f5f4f0; --surface:#ffffff; --sunken:#eeece6; --line:#e2dfd7; --line-strong:#b9b5aa; --field:#878378;
  --ink:#191917; --ink-2:#55534c; --ink-3:#6d6a62;            /* 17,6:1 · 7,7:1 · 5,4:1 sur --surface ; 16,0 · 7,0 · 4,9 sur --bg */
  --accent:#1f4fd1; --accent-weak:#e8eeff;
  --ok:#156b3c; --ok-weak:#e3f3ea; --warn:#8f5a00; --warn-weak:#fbefd5; --bad:#b3261e; --bad-weak:#fbe6e3;
  --btn:#191917; --btn-ink:#ffffff;
  --r:8px; --r-lg:14px; --tap:44px;
  --font:-apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,Roboto,"Helvetica Neue",Arial,sans-serif;
  --mono:ui-monospace,"SF Mono",Menlo,Consolas,monospace;
}
[data-theme=dark]{ /* sombre */
  --bg:#111110; --surface:#191918; --sunken:#222220; --line:#2d2d2a; --line-strong:#55544f; --field:#7a7972;
  --ink:#eeede8; --ink-2:#b3b1a8; --ink-3:#96948b;
  --accent:#8fb0ff; --accent-weak:#1c2740;
  --ok:#5fcf8f; --ok-weak:#16291f; --warn:#e9b44c; --warn-weak:#2e2412; --bad:#ff8a7f; --bad-weak:#33191a;
  --btn:#eeede8; --btn-ink:#191917;
}
```
Contrastes calculés (WCAG) : en clair, `--ink-3` 4,6:1 au minimum (sur `--sunken`), couleurs d'état ≥ 4,5:1 sur leur fond pâle, `--field` ≥ 3:1 sur `--surface` et `--bg`. En sombre, tout texte ≥ 5,2:1. `--line` et `--line-strong` sont des filets décoratifs ; le contour d'un champ utilise `--field`. À revérifier sur les captures.

## Typographie
Police système. Chiffres tabulaires partout. Tailles : 13 px (méta), 15 px sur PC et 16 px sur iPhone (corps, champs), 17 px graisse 600 (nom d'un objet), 28 px graisse 700 sur iPhone et 24 px sur PC (verdict, titre de page). Interligne 1,35 à 1,45. Monospace uniquement pour un message d'erreur brut ou un identifiant de version.

## États (forme + mot + couleur)
| état | forme | couleur |
|---|---|---|
| En cours, Occupée | disque plein | accent |
| Réussie, Libre, Approuvée | coche ou cercle vide | ok |
| En pause, En essai, En file, En attente | deux barres, demi-disque, carré vide | warn ou neutre |
| Échouée, Hors ligne, Révoquée | triangle, cercle barré | bad |

## Composants
- **Ligne** : pictogramme d'état à gauche, nom en 17/600, ligne de méta en 13 `--ink-2`, action ou chevron à droite. Hauteur minimale 56 px, zone tactile de toute la ligne.
- **Bouton** : 44 px de haut sur iPhone, 36 px sur PC. Principal (encre pleine), secondaire (contour `--line-strong`), discret (texte seul). Destructeur : contour et texte `--bad`, jamais plein avant la confirmation.
- **Segments** (filtres d'une liste) : défilement horizontal sur iPhone, sélection soulignée en encre.
- **Feuille** (iPhone) et **panneau latéral** (PC) : même contenu, même ordre ; poignée, titre, action principale collée en bas avec la zone sûre.
- **Barre d'onglets** (iPhone) : icône au trait + mot, entrée active en encre, badge numérique uniquement sur Accueil.
- **Rail** (PC, ≥ 900 px) : 220 px, sections de premier niveau puis second niveau de « Plus » toujours visible.
- **Champ** : 16 px, fond `--surface`, contour `--field`, valeur par défaut connue affichée en grisé (placeholder).
- **Progression** : barre de 4 px, `--accent` sur `--sunken`, toujours accompagnée de « 212/300 · 71 % ».

## Langue
Français, majuscule au premier mot seulement, pas de tiret cadratin, espace insécable avant « % », heures « 18:47 », durées « il y a 30 min », pas de « (s) », pas d'identifiant brut hors détail technique.
