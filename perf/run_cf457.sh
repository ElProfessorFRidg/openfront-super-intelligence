# STR-004/STR-014/STR-015 : regenere la trace complete (champs enrichis) puis le contrefactuel avec portes de fidelite (etat initial, restauration sur toute la fenetre, hash d'observation)
export OFSI_OBS=v3 OFSI_FRACS=fine
python ofsi/rl2/trace_game.py --agent /tmp/bcv5_final.pt --map Europe --bots 20 --seed bg62000003 --id 3 --horizon 1000 --out traces/str003_bcv5_final_Europe20_bg62000003.jsonl
python ofsi/rl2/counterfactual_at.py --agent /tmp/bcv5_final.pt --map Europe --bots 20 --seed bg62000003 --id 3 --step 457 --trace traces/str003_bcv5_final_Europe20_bg62000003.jsonl --verify 15 --max-after 0 --out traces/cf_str004_step457.json
