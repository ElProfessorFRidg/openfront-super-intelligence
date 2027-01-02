#!/bin/bash
# Comparaisons appariees (memes 108 graines 74 000 001+), exploratoires : lancees par lot une fois les 3 passes terminees.
cd "$(dirname "$0")/.."; . .venv/bin/activate
B=benchmarks; OUT=reports/maskstop_compare.txt; : > $OUT
c() { echo "=== $1 (ref) vs $2 (cand) $3" | tee -a $OUT; python ofsi/rl2/compare_big.py $3 --mde 0.10 $B/$1 $B/$2 2>&1 | tee -a $OUT; }
c sel74_v5_n108.json sel74_e08_maskstop1_n108.json ""                       # e08 corrige vs v5
c sel74_v5_n108.json sel74_e08_maskstop0_n108.json ""                       # e08 ancien vs v5
c sel74_e08_maskstop0_n108.json sel74_e08_maskstop1_n108.json "--allow-profile-mismatch"   # effet isole du correctif (meme checkpoint, memes graines)
