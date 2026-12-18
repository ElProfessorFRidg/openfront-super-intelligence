// Maquette statique : choix de l'écran, du thème, et dessin du territoire et de la courbe.
(function () {
  var p = new URLSearchParams(location.search);
  var ecran = p.get('ecran') || 'accueil';
  var theme = p.get('theme') === 'sombre' ? 'sombre' : 'clair';
  document.documentElement.setAttribute('data-theme', theme);
  if (theme === 'sombre') document.querySelector('meta[name=theme-color]').content = '#131417';

  var ids = { accueil: 'e-accueil', creer: 'e-accueil', tache: 'e-tache', machines: 'e-machines', pc: 'e-pc' };
  var el = document.getElementById(ids[ecran] || 'e-accueil');
  el.hidden = false;

  if (ecran === 'creer') {
    document.getElementById('voile').hidden = false;
    document.getElementById('feuille-creer').hidden = false;
  }
  if (p.get('etat') === 'ok') {
    var v = document.getElementById('verdict');
    v.setAttribute('data-etat', 'ok');
    v.querySelector('.v-a').hidden = true;
    v.querySelector('.v-ok').hidden = false;
    document.getElementById('liste-atraiter').hidden = true;
    document.body.classList.add('tout-va-bien');
  }

  // Barre d'onglets : 5 destinations + Créer au centre
  var NS = 'http://www.w3.org/2000/svg';
  function ic(id) { return '<svg class="ic"><use href="#' + id + '"/></svg>'; }
  document.querySelectorAll('[data-onglets]').forEach(function (nav) {
    var cur = nav.getAttribute('data-onglets');
    var t = [['accueil', 'Accueil', 'i-accueil', 3], ['taches', 'Tâches', 'i-taches'], null,
             ['machines', 'Machines', 'i-machines'], ['resultats', 'Résultats', 'i-resultats'], ['plus', 'Plus', 'i-plus-menu']];
    nav.innerHTML = t.map(function (o) {
      if (!o) return '<div class="creer-cell"><button class="creer" aria-label="Créer">' + ic('i-creer') + '</button><span class="creer-lab">Créer</span></div>';
      return '<a href="#" class="onglet"' + (o[0] === cur ? ' aria-current="page"' : '') + '>' + ic(o[2]) + o[1] +
        (o[3] && !document.body.classList.contains('tout-va-bien') ? '<span class="pastille" aria-label="' + o[3] + ' à traiter">' + o[3] + '</span>' : '') + '</a>';
    }).join('');
  });

  // Territoire : une case par mise à jour, remplissage colonne par colonne
  document.querySelectorAll('[data-territoire]').forEach(function (svg) {
    var fait = +svg.dataset.fait, total = +svg.dataset.total;
    var cols = +(svg.dataset.cols || 30), rows = Math.ceil(total / cols);
    var c = 10, g = 2, s = c + g;
    svg.setAttribute('viewBox', '0 0 ' + (cols * s - g) + ' ' + (rows * s - g));
    var out = '';
    for (var i = 0; i < total; i++) {
      var x = Math.floor(i / rows), y = i % rows;
      var cl = i < fait - 1 ? 'plein' : (i === fait - 1 ? 'front' : 'vide');
      out += '<rect class="' + cl + '" x="' + x * s + '" y="' + y * s + '" width="' + c + '" height="' + c + '" rx="1.5"/>';
    }
    svg.innerHTML = out;
  });

  // Courbe du taux de victoire (illustrative, finit à 0,59, meilleur 0,62)
  var k = document.getElementById('courbe');
  if (k) {
    var W = 520, H = 170, L = 34, B = 146, T = 10, R = 510;
    var pts = [0.18,0.21,0.24,0.22,0.27,0.31,0.30,0.35,0.38,0.37,0.42,0.45,0.44,0.48,0.51,0.50,0.54,0.56,0.55,0.58,0.62,0.60,0.59];
    var X = function (u) { return L + (R - L) * u / 300; };
    var Y = function (v) { return B - (B - T) * v / 0.8; };
    var h = '';
    [0, 0.2, 0.4, 0.6, 0.8].forEach(function (v) {
      h += '<line class="axe" x1="' + L + '" x2="' + R + '" y1="' + Y(v) + '" y2="' + Y(v) + '"/>';
      h += '<text x="' + (L - 6) + '" y="' + (Y(v) + 4) + '" text-anchor="end">' + String(v).replace('.', ',') + '</text>';
    });
    [0, 100, 200, 300].forEach(function (u) { h += '<text x="' + X(u) + '" y="' + (H - 4) + '" text-anchor="middle">' + u + '</text>'; });
    h += '<line class="meilleur" x1="' + L + '" x2="' + R + '" y1="' + Y(0.62) + '" y2="' + Y(0.62) + '"/>';
    h += '<text class="lab-meilleur" x="' + R + '" y="' + (Y(0.62) - 6) + '" text-anchor="end">meilleur 0,62</text>';
    var d = pts.map(function (v, i) { return (i ? 'L' : 'M') + X(i * 212 / (pts.length - 1)).toFixed(1) + ' ' + Y(v).toFixed(1); }).join(' ');
    h += '<path class="trace" d="' + d + '"/>';
    h += '<line class="axe" x1="' + X(212) + '" x2="' + X(212) + '" y1="' + T + '" y2="' + B + '" style="stroke-dasharray:3 4"/>';
    h += '<circle class="point" cx="' + X(212) + '" cy="' + Y(0.59) + '" r="7"/>';
    k.innerHTML = h;
  }
})();
