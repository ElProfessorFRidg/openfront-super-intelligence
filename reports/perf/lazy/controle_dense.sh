set -u
c(){ n=$1; shift; timeout 1500 nice -n 5 tools/node24/node_modules/node/bin/node --import tsx osi_lazy/scripts/lazy_check.mts "$@" 2>&1 | grep -v GameImpl | tail -6 > $O/$n.txt; echo "sortie ${PIPESTATUS[0]}" >> $O/$n.txt; }
(c break Europe 20 600 300 break; c na NorthAmerica 100 3000 1500 seed=lzy00002; c iceland Iceland 100 4000 800 compact seed=lzy00004) &
(c world World 100 2400 1200 seed=lzy00003; c brit Britannia 100 3000 1000 seed=lzy00005; c japan Japan 60 3000 1000 seed=lzy00006) &
wait
