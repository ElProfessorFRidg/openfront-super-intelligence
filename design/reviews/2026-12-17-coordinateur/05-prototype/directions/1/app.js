(function(){
const q=new URLSearchParams(location.search);
const ecran=q.get('ecran')||'accueil', theme=q.get('theme')||'clair';
document.body.dataset.ecran=ecran; if(q.get('plein'))document.body.dataset.plein='1'; document.body.dataset.theme=theme;
const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];

/* accueil et créer partagent le même fond */
const acc=$('#t-accueil').content;
$('#e-accueil').append(acc.cloneNode(true));
const cr=acc.cloneNode(true); $('#e-creer').append(cr);
const mC=$('#e-creer .m');
mC.insertAdjacentHTML('beforeend',`<div class="voile"></div>
<div class="feuille" role="dialog" aria-label="Créer"><div class="poignee"></div>
 <div class="creer-tete"><h2>Créer</h2><button class="rond" aria-label="Fermer"><i data-i="fermer"></i></button></div>
 <div class="choix">
  <a href="#"><span class="r"><i data-i="taches"></i></span><div><p class="titre">Créer une tâche</p></div><i data-i="chev" class="chev"></i></a>
  <a href="#"><span class="r"><i data-i="machines"></i></span><div><p class="titre">Ajouter un ordinateur</p></div><i data-i="chev" class="chev"></i></a>
  <a href="#"><span class="r"><i data-i="resultats"></i></span><div><p class="titre">Créer une évaluation</p></div><i data-i="chev" class="chev"></i></a>
 </div></div>`);

$$('[data-slot=statut]').forEach(s=>s.append($('#t-statut').content.cloneNode(true)));
$$('[data-slot=dock]').forEach(s=>{const d=$('#t-dock').content.cloneNode(true);const on=s.closest('#e-creer')?'creer':s.dataset.on;d.querySelector(`[data-k=${on}]`).classList.add(on==='creer'?'ouvert':'on');s.append(d)});

/* icônes au trait, 24 × 24, trait 1,75, bouts ronds */
const I={
 accueil:'<path d="M4 10.5 12 4l8 6.5V19a1 1 0 0 1-1 1h-4.5v-5.5h-5V20H5a1 1 0 0 1-1-1z"/>',
 taches:'<path d="M9 6.5h11M9 12h11M9 17.5h11"/><path d="m3.5 6.5 1.3 1.3L7 5.3M3.5 12l1.3 1.3L7 10.8"/><circle cx="5" cy="17.5" r="1.4"/>',
 machines:'<rect x="3" y="4.5" width="18" height="12" rx="2"/><path d="M9 20h6M12 16.5V20"/>',
 resultats:'<path d="M4 20V4M4 20h16"/><path d="m7.5 15 3.5-4 3 2.5 5-6"/>',
 plusmenu:'<circle cx="5.5" cy="12" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="18.5" cy="12" r="1.4"/>',
 plus:'<path d="M12 5v14M5 12h14"/>',
 loupe:'<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4 4"/>',
 chev:'<path d="m9.5 6 6 6-6 6"/>',
 points:'<circle cx="6" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="18" cy="12" r="1.3"/>',
 relancer:'<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3"/><path d="M19.5 4.5v4.2h-4.2"/>',
 ailleurs:'<rect x="2.5" y="5" width="8.5" height="7" rx="1.5"/><rect x="13" y="12" width="8.5" height="7" rx="1.5"/><path d="M6.7 15.5v1.5a2 2 0 0 0 2 2h2M17.3 8.5V7a2 2 0 0 0-2-2h-2"/>',
 journal:'<path d="M6 3.5h9l3 3V20.5H6z"/><path d="M9 10h6M9 13.5h6M9 17h3.5"/>',
 classer:'<path d="M4 7.5h16v3H4zM5.5 10.5V19a1 1 0 0 0 1 1h11a1 1 0 0 0 1-1v-8.5"/><path d="M10 14h4"/>',
 fermer:'<path d="m6.5 6.5 11 11M17.5 6.5l-11 11"/>',
 pause:'<path d="M9 6v12M15 6v12"/>',
 fleche:'<path d="M5 12h13M13 6.5l5.5 5.5-5.5 5.5"/>'
};
$$('i[data-i]').forEach(e=>{const s=`<svg class="ic${e.classList.contains('chev')?' chev':''}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${I[e.dataset.i]}</svg>`;e.outerHTML=s});
$$('.glisser .fleches').forEach(f=>f.innerHTML=`<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 6 6 6-6 6M12 6l6 6-6 6"/></svg>`);

/* pictogrammes d'état, 16 × 16 : une forme par famille d'état */
const P={
 echec:'<path d="M8 1.8 15 14H1z" fill="currentColor"/><path d="M8 6v3.6" stroke="var(--bg)" stroke-width="1.7" stroke-linecap="round"/><circle cx="8" cy="11.7" r="1" fill="var(--bg)"/>',
 horsligne:'<circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="m3.7 12.3 8.6-8.6" stroke="currentColor" stroke-width="1.8"/>',
 pause:'<circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.6"/><rect x="5.6" y="5" width="1.7" height="6" rx=".5" fill="currentColor"/><rect x="8.7" y="5" width="1.7" height="6" rx=".5" fill="currentColor"/>',
 encours:'<circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="8" cy="8" r="3.4" fill="currentColor"/>',
 libre:'<circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.8"/>',
 essai:'<circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 3.3a4.7 4.7 0 0 0 0 9.4z" fill="currentColor"/>',
 file:'<circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.6" stroke-dasharray="2.4 2.2"/>',
 direct:'<circle cx="8" cy="8" r="8" fill="currentColor"/>'
};
$$('i[data-p]').forEach(e=>{const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox','0 0 16 16');s.setAttribute('class','pi '+(e.className||''));s.setAttribute('aria-hidden','true');if(e.getAttribute('style'))s.setAttribute('style',e.getAttribute('style'));s.innerHTML=P[e.dataset.p];e.replaceWith(s)});
/* dans une pastille sombre, le trou du triangle prend la couleur du fond local */
$$('.chip-etat .pi path[stroke],.marques .pi path[stroke]').forEach(p=>p.setAttribute('stroke','var(--bg)'));

/* anneaux de progression */
$$('.anneau').forEach(a=>{const w=+(a.dataset.w||10),pct=+a.dataset.pct;const r=50-w/2-1;
 a.insertAdjacentHTML('afterbegin',`<svg viewBox="0 0 100 100" aria-hidden="true"><circle class="piste" cx="50" cy="50" r="${r}" fill="none" stroke-width="${w}"/><circle class="arc" cx="50" cy="50" r="${r}" fill="none" stroke-width="${w}" pathLength="100" stroke-dasharray="${pct} 100"/></svg>`)});

/* série du taux de victoire (synthétique, finit à 0,59, meilleur 0,62) */
const V=[.18,.21,.24,.27,.31,.33,.36,.40,.41,.45,.47,.49,.52,.51,.55,.56,.58,.57,.60,.62,.60,.58,.59];
const X=i=>i*212/(V.length-1);
$$('[data-spark]').forEach(s=>{const d=V.map((v,i)=>`${i?'L':'M'}${(X(i)/212*148+1).toFixed(1)} ${(24-(v-.15)/.5*22).toFixed(1)}`).join('');s.innerHTML=`<path d="${d}"/>`});
$$('[data-courbe]').forEach(s=>{
 const L=36,R=600,T=12,B=160,x=u=>L+u/300*(R-L),y=v=>B-(v/.8)*(B-T);
 let g='';[0,.2,.4,.6,.8].forEach(v=>{g+=`<line class="grid" x1="${L}" x2="${R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L-8}" y="${y(v)+4}" text-anchor="end">${v.toFixed(1).replace('.',',')}</text>`});
 [0,100,200,300].forEach(u=>g+=`<text x="${x(u)}" y="${B+20}" text-anchor="middle">${u}</text>`);
 const pts=V.map((v,i)=>[x(X(i)),y(v)]);const d=pts.map((p,i)=>(i?'L':'M')+p[0].toFixed(1)+' '+p[1].toFixed(1)).join('');
 const bi=19,last=pts[pts.length-1];
 g+=`<path class="aire" d="${d}L${last[0]} ${B}L${L} ${B}Z"/><path class="trait" d="${d}"/>`;
 g+=`<line class="nowl" x1="${last[0]}" x2="${last[0]}" y1="${T}" y2="${B}"/>`;
 g+=`<circle class="best" cx="${pts[bi][0]}" cy="${pts[bi][1]}" r="4"/><text class="lab" x="${pts[bi][0]}" y="${pts[bi][1]-10}" text-anchor="middle">meilleur 0,62</text>`;
 g+=`<circle class="now" cx="${last[0]}" cy="${last[1]}" r="5"/><text class="lab" x="${last[0]+10}" y="${last[1]+4}">0,59 maintenant</text>`;
 g+=`<text x="${x(256)}" y="${B-10}" text-anchor="middle">reste 88</text>`;
 s.innerHTML=g});
})();
