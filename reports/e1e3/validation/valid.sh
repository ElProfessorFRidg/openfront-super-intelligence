#!/bin/bash
# Validation technique E1/E3 : 6 parties Asia-20, graine bg99900001 (bloc technique 99,9 M), 2 voies, nice 15, 1 travailleur par voie.
cd /home/user/openfront-super-intelligence; . .venv/bin/activate
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share PYTHONPATH=. OMP_NUM_THREADS=1 OFSI_E1E3_VALIDATION=1
V=reports/e1e3/validation; CK=runs/_snap/spawn_it3_last.pt; A="--maps Asia --bots 20 --games 1 --seed0 99900000 --horizon 2500 --workers 1"
lane1() {
  nice -n 15 python ofsi/rl2/eval_big.py --agent spawngreedy:$CK $A --out $V/G1_legacy_it3.json
  nice -n 15 python ofsi/rl2/eval_e1e3.py --agent spawndec:argmax:spawngreedy:$CK $A --out $V/G2_argmax_it3.json
  nice -n 15 python ofsi/rl2/eval_e1e3.py --agent spawndec:forced:$V/forced/it3_argmax_natif.json:spawngreedy:$CK $A --out $V/G5_forced_own_it3.json
}
lane2() {
  nice -n 15 python ofsi/rl2/eval_big.py --agent teacher5 $A --out $V/G3_legacy_v5.json
  nice -n 15 python ofsi/rl2/eval_e1e3.py --agent spawndec:forced:$V/forced/v5_natif.json:teacher5 $A --out $V/G4_forced_own_v5.json
  nice -n 15 python ofsi/rl2/eval_e1e3.py --agent spawndec:sample:spawngreedy:$CK $A --out $V/G6_sample_it3.json
}
lane1 > $V/lane1.log 2>&1 &
lane2 > $V/lane2.log 2>&1 &
wait; touch $V/done
