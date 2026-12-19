#!/bin/bash
# usage: runj.sh "<parts>" <mode>
cd /home/user/openfront-super-intelligence; Q=design/reviews/2026-12-17-coordinateur/07-qa/passe1; export NODE_PATH=$(npm root -g)
for part in $1; do pkill -f "seed_server.py 8795"; sleep 1; (nohup python3 design/reviews/2026-12-17-coordinateur/00-baseline/seed_server.py 8795 >/dev/null 2>&1 &); sleep 3.5; (cd $Q && timeout 110 node journey.js $part $2 8795 2>&1 | sed "s/^/[$part$2] /"); done
