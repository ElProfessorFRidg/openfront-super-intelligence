"""Pipeline REPRESENTATIF reprenable (MISSION §47) : collecte professeur -> BC (arret anticipe) -> PPO ancre -> evaluation sur cartes de VALIDATION.
Chaque etape est sautee si sa sortie existe (reprise cloud <-> PC). Aucun reseau. `--dry-run` affiche les commandes sans rien lancer.
Exemple PC (16 coeurs) : python ofsi/pipeline_real.py --name pc1 --envs 12 --collect 300000 --ppo-decisions 3000000"""
import sys, os, subprocess, argparse, pathlib, json, shlex
ROOT = pathlib.Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--name", required=True); ap.add_argument("--envs", type=int, default=4); ap.add_argument("--collect", type=int, default=45000)
    ap.add_argument("--ppo-decisions", type=int, default=200000); ap.add_argument("--maps", default="World,Europe,NorthAmerica,Africa,Britannia,Oceania,Iceland,BlackSea,Caucasus,Canada"); ap.add_argument("--bots", default="20,50,100,200")
    # 2026-12-07 : les cartes de CONFIRMATION FINALE (GiantWorldMap, Australia, MiddleEast) ne sont plus consommees par defaut (eval_big les refuse sans --final-confirmation)
    ap.add_argument("--eval-maps", default="Asia,SouthAmerica"); ap.add_argument("--eval-games", type=int, default=8); ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--device", default="")
    a = ap.parse_args(); env = dict(os.environ, OFSI_OBS="v3", OFSI_REWARD="log"); py = sys.executable; n = a.name
    data = f"data/pipe_{n}"; bc = f"runs/pipe_{n}_bc"; ppo = f"pipe_{n}_ppo"; ev = f"benchmarks/pipe_{n}"
    dev = ["--device", a.device] if a.device else []
    steps = [
        ("collecte", f"{data}/_done", [py, "ofsi/rl2/collect_v2.py", "--maps", a.maps, "--difficulties", "Medium", "--bots", a.bots, "--envs", str(a.envs), "--decisions", str(a.collect), "--max-steps", "600", "--overtime", "--eps", "0.05", "--out", data, "--seed", "7"]),
        ("bc", f"{bc}/ckpt_latest.pt", [py, "ofsi/rl2/pretrain.py", "--method", "bc", "--data", f"{data}/shard_*.npz", "--out", bc, "--epochs", "25", "--patience", "3", "--loser-weight", "0.3"]),
        ("ppo", f"runs/{ppo}/ckpt_latest.pt", [py, "ofsi/rl2/ppo2.py", "--name", ppo, "--real", "--init", f"{bc}/ckpt_latest.pt", "--envs", str(a.envs), "--T", "32", "--max-steps", "600", "--proc-env", "--ckpt-every", "5", "--lr", "3e-5", "--ent", "0.005",
                                                   "--value-warmup", "8", "--kl-ref", "1.0", "--bc-coef", "0.5", "--bc-data", f"{data}/shard_*.npz", "--max-decisions", str(a.ppo_decisions), "--resume"] + dev),
        ("eval_bc", f"{ev}_bc.json", [py, "ofsi/rl2/eval_big.py", "--agent", f"{bc}/ckpt_latest.pt", "--maps", a.eval_maps, "--bots", "20,100", "--games", str(a.eval_games), "--horizon", "600", "--workers", str(max(1, a.envs - 1)), "--out", f"{ev}_bc.json"]),
        ("eval_ppo", f"{ev}_ppo.json", [py, "ofsi/rl2/eval_big.py", "--agent", f"runs/{ppo}/ckpt_latest.pt", "--maps", a.eval_maps, "--bots", "20,100", "--games", str(a.eval_games), "--horizon", "600", "--workers", str(max(1, a.envs - 1)), "--out", f"{ev}_ppo.json"]),
        ("eval_teacher", f"{ev}_teacher.json", [py, "ofsi/rl2/eval_big.py", "--agent", "teacher", "--maps", a.eval_maps, "--bots", "20,100", "--games", str(a.eval_games), "--horizon", "600", "--workers", str(max(1, a.envs - 1)), "--out", f"{ev}_teacher.json"]),
    ]
    for name, out, cmd in steps:
        if (ROOT / out).exists() and name != "ppo": print(f"[{name}] deja fait ({out})"); continue
        print(f"[{name}] " + " ".join(shlex.quote(c) for c in cmd), flush=True)
        if a.dry_run: continue
        rc = subprocess.run(cmd, cwd=ROOT, env=env).returncode
        if rc != 0: sys.exit(f"etape {name} en echec (code {rc}) : relancer la meme commande reprend ici")
        if name == "collecte": (ROOT / out).write_text("ok")
    print("pipeline termine : comparer benchmarks/pipe_*_{bc,ppo,teacher}.json (appariement par _id/seed)")


if __name__ == "__main__":
    main()
