#!/bin/bash
# lance une commande dans l'environnement des rejeux du diagnostic de recuperation (env.sh), depuis la racine du depot
cd "$(dirname "$0")/../.." || exit 1
source reports/diag_recuperation/env.sh
exec "$@"
