# Direction 9 · Matière et profondeur

**Intention.** Le fond est une couleur unie et calme qui prend la teinte de l'état global : ambre quand il y a quelque chose à traiter, vert d'eau quand tout tourne (`?etat=calme`). Au-dessus flottent des surfaces crème avec de vraies ombres larges, et trois surfaces seulement sont en verre dépoli. Le premium vient de la matière (lumière, couches, capsules) et pas de la décoration.

**Jetons clair (ambre).** Fond `#F0C987` (en haut `#F6D8A6`, léger éclaircissement ton sur ton). Encre `#241607` : 11,2:1 sur le fond, 16,8:1 sur la surface `#FFF9F0`. Encre secondaire `#5A3D16` : 6,3:1 sur le fond, 9,5:1 sur la surface. Accent (bouton plein) `#9A4407`, texte blanc 6,6:1 ; accent en texte `#8A3C05` 7,4:1. Échouée `#B0281A` sur `#FBE3DC` : 5,4:1. À approuver `#1C5797` sur `#E2ECF7` : 6,1:1. En cours `#0C6558` 6,6:1 sur la surface ; bloc vedette `#D6EEE5` avec encre `#0A3530` (11,0:1). Gris d'état `#6A5E50` 6,0:1.
**Jetons sombre.** Fond `#24180B`, surface `#382814`, encre `#FFF3E2` (15,8:1), encre secondaire `#D8BF9C` (8,0:1 sur la surface), accent `#F0A048` avec texte `#2A1504` (8,1:1), Échouée `#FF8E7C` (6,4:1), À approuver `#93C2F4` (7,6:1), En cours `#74D6C1` (8,2:1), vedette `#15362F` avec encre `#D8F6EE` (11,5:1).
**Calme.** Fond `#BEDFD6`, encre secondaire `#2D4D46` (6,5:1), accent `#0C6558` (texte blanc 7,0:1).
**Mesure sur le rendu réel** (`contraste.js` : 513 textes, 14 écrans dont l'en-tête en verre au défilement, la feuille et le dock) : minimum **5,4:1**, aucun texte sous le seuil.

**Typographie.** Pile système (`-apple-system`, SF Pro sur iPhone ; Inter apparaît seulement parce que c'est la police système du conteneur de capture). Verdict en 46 px graisse 800, approche -0,035 em ; titres de section 22 px 750 ; titres de carte 17 px 700 ; texte 16 px ; méta 14 px. Tous les chiffres en `ui-rounded`, chiffres tabulaires. Cause technique en monospace système.
**Rayons.** Cartes 26 px, tuiles 22 px, feuille 30 px, dock 34 px, boutons et champs en capsule. **Espacements** sur une base de 4 : 12 entre cartes, 16 de marge intérieure, 30 entre sections.
**Ombres.** Trois couches (contact 1 px, 26 px, 60 px), teintées de brun en clair et noires en sombre, plus un liseré de lumière en haut. Jamais de halo coloré.

**Règles des composants.**
- Verre dépoli (flou 22 à 30 px) seulement sur trois surfaces : le dock d'onglets, l'en-tête qui se réduit au défilement (il ne montre plus que le verdict) et la feuille modale. Les boutons « en verre » sont translucides mais sans flou.
- Une carte à traiter = une forme d'état dans un carré arrondi + un mot d'état coloré + un bouton principal en capsule pleine + « Autres actions » en verre. La version à approuver se valide avec « Glisser pour approuver » (la poignée est aussi un bouton qui ouvre la confirmation, donc pas de geste caché).
- L'entraînement en cours est le bloc vedette vert d'eau : anneau 71 % sans halo, 212/300, fin vers 18:47, petite courbe avec le meilleur score en pointillé, actions rondes en verre avec libellé dessous.
- Dock flottant en capsule : 5 destinations + « + » central rempli de l'accent, qui pivote en × quand la feuille Créer est ouverte. L'onglet actif est marqué par une pastille de fond + un trait plus gras + un libellé en gras, pas seulement par la couleur.
- Machines : interrupteur iOS « Recevoir des tâches » sur chaque fiche (désactivé hors ligne) ; mettre en pause une machine occupée passe par la même capsule à glisser.
- Onglets de détail en contrôle segmenté en pilule ; état appuyé = réduction à 96 % de la taille + fond plus dense ; transitions courtes en `transform` et `opacity`, coupées par `prefers-reduced-motion`.
- PC : rail posé directement sur le fond coloré, liste au centre, détail dans un grand panneau flottant (rayon 30 px).

**Ce que cette direction fait moins bien.**
- Le flou coûte cher sur les vieux iPhone, et le rendu du verre change selon ce qui défile dessous. Le contraste a été mesuré sur trois positions, pas sur toutes.
- Les grands rayons et les ombres prennent de la place : il faut défiler davantage que dans une liste dense, et au premier écran de l'iPhone on voit 2 éléments à traiter et demi.
- Le fond ambre attire l'œil en permanence. Si les alertes restent longtemps, il peut devenir pesant, et il n'existe que deux teintes : pas de nuance entre un échec grave et une version à approuver.
- La courbe de l'entraînement est une forme d'illustration : le jeu de données ne donne que 0,59 et le meilleur, 0,62.
