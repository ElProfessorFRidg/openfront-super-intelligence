# PPO ancre depuis BC dagger3 (final) : reference KL = point de depart (ref_init.pt), perte d'imitation auxiliaire sur l'agregat v5 ; curriculum REEL (cartes officielles de developpement) ; 4 moteurs en processus. Budget borne : 40 000 decisions. Comparaison apparie ensuite sur les graines de selection.
export OFSI_OBS=v3 OFSI_FRACS=fine
python ofsi/rl2/ppo2.py --name real_v3_ppo_d3 --real --init runs/bc_v5_dagger3/ckpt_latest.pt --kl-ref 1.0 --bc-coef 0.5 --bc-data "data/agg_v5_it2/*.npz" --lr 3e-5 --value-warmup 8 --envs 4 --proc-env --max-decisions 40000 --ckpt-every 10
