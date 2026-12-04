# environnement des rejeux du diagnostic de recuperation (memes drapeaux que benchmarks/sel74_e08_maskstop1_n108.json ;
# tsconfig du moteur donne par chemin reel car vendor/ est un lien symbolique dans le worktree). A sourcer depuis la racine du depot.
. .venv/bin/activate
export PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share OFSI_MASKSTOP=1
export TSX_TSCONFIG_PATH=/home/user/openfront-super-intelligence/vendor/openfront-engine/tsconfig.json
E08=spawngreedy:runs/_snap/spawn_it1_e08.pt
