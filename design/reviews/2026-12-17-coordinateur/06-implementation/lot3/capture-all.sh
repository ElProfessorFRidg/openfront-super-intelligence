#!/bin/bash
# Captures du lot 3 : ./capture-all.sh <passe>   (serveur de démonstration sur 8803)
P=${1:-p2}; cd "$(dirname "$0")"; S=shots
OPEN='await p.click(\"[data-act=mc-open]:has-text(\\\"MSI\\\")\"); await sleep(700);'
for th in dark light; do
  for w in 390 768 1280; do
    h=844; [ $w = 768 ] && h=1024; [ $w = 1280 ] && h=900; tag=m; [ $w = 768 ] && tag=t; [ $w = 1280 ] && tag=d
    node shot.js $w $h $th $S/$P-$tag-machines-$th.png '#/machines' "" full
    node shot.js $w $h $th $S/$P-$tag-fiche-$th.png '#/machines' "await p.click('.pc:has-text(\"MSI\") [data-act=mc-open]'); await sleep(900)"
  done
  node shot.js 390 844 $th $S/$P-m-fiche-perf-$th.png '#/machines' "await p.click('.pc:has-text(\"MSI\") [data-act=mc-open]'); await sleep(600); await p.click('[data-tab=perf]'); await sleep(1500)"
  node shot.js 390 844 $th $S/$P-m-fiche-journal-$th.png '#/machines' "await p.click('.pc:has-text(\"MSI\") [data-act=mc-open]'); await sleep(600); await p.click('[data-tab=log]'); await sleep(1200)"
  node shot.js 390 844 $th $S/$P-m-fiche-maj-$th.png '#/machines' "await p.click('.pc:has-text(\"MSI\") [data-act=mc-open]'); await sleep(600); await p.click('[data-tab=upd]'); await sleep(900)"
  node shot.js 390 844 $th $S/$P-m-moteur-$th.png '#/machines' "await p.click('[data-act=rt]'); await sleep(1200)"
  node shot.js 390 844 $th $S/$P-m-ajout1-$th.png '#/machines' "await p.click('#am'); await sleep(700)"
  node shot.js 390 844 $th $S/$P-m-ajout2-$th.png '#/machines' "await p.click('#am'); await sleep(500); await p.click('.dlg button[type=submit]'); await sleep(1000)"
  node shot.js 390 844 $th $S/$P-m-pause-occupee-$th.png '#/machines' "await p.click('.pc:has-text(\"MSI\") [data-act=pc-sw]'); await sleep(800)"
  node shot.js 390 844 $th $S/$P-m-menu-$th.png '#/machines' "await p.click('.pc:has-text(\"MSI\") [data-act=mc-open]'); await sleep(700); await p.click('.drawer [data-act=pc-menu]'); await sleep(500)"
done
