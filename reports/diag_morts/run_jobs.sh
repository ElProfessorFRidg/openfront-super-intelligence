#!/bin/bash
# lit des lignes "<agent> <id> <sortie> [options...]" sur stdin ; 2 processus en parallele au plus
cd /home/user/openfront-super-intelligence/.claude/worktrees/agent-aa9a57c4dcb3cd5d7; . reports/diag_morts/env.sh
xargs -P 2 -L 1 bash -c '[ -s "$2" ] && { echo "deja $2"; exit 0; }; '"$P"' ofsi/rl2/diag_deaths.py --agent "$0" --id "$1" --out "$2" "${@:3}" 2>&1 | tail -n 1'
