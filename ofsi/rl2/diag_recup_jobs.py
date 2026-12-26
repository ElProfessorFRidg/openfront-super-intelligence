"""Lots de rejeux du diagnostic de recuperation (docs/DIAGNOSTIC_RECUPERATION.md § 0) : au plus --par processus a la fois ; un rejeu deja ecrit n'est pas relance.
Phases :
  fidele : rejeu fidele (drapeaux du benchmark, voie rapide complete) des ids donnes -> reports/diag_recuperation/fidele_<id>.json (porte P1)
  trace  : rejeu trace (OFSI_FAST sans « view », OFSI_TICKS=1) de la decision --from (defaut S_chute-10, regle § 0.11) a la mort -> trace_<id>.json (porte P2)
  cf     : interventions aux points K de la regle § 0.6 (K_A, K_B pour l'id 1, K_bas) : v5 (graines 1,2,3) et temoins e08 (reseed 1,2,3), suivi K+300 -> cf_<id>_k<K>_<bras>.json
Usage : . reports/diag_recuperation/env.sh ; python ofsi/rl2/diag_recup_jobs.py --phase fidele --ids 8,15,17,21,54,58"""
import sys, os, json, pathlib, argparse, subprocess, time
from concurrent.futures import ThreadPoolExecutor
ROOT = pathlib.Path(__file__).resolve().parents[2]; OUT = ROOT / "reports/diag_recuperation"
E08 = "spawngreedy:runs/_snap/spawn_it1_e08.pt"; BENCH = ROOT / "benchmarks/sel74_e08_maskstop1_n108.json"
TRACE_FAST = {"OFSI_FAST": "border,inter,land,grid,build,spawn,boat,ghost", "OFSI_TICKS": "1"}


def bench():
    return {p["spec"]["_id"]: p for p in json.loads(BENCH.read_text())["parties"]}


def points(i, B=None):
    """Regles § 0.6 appliquees au rejeu fidele (journal `log`, etat vu a chaque decision) : S_chute, K_A, K_B, K_bas."""
    B = B or bench(); L = [x for x in json.loads((OUT / f"fidele_{i}.json").read_text())["log"] if not x["spawn"] and x["tiles"] is not None]
    pk = max(range(len(L)), key=lambda j: L[j]["tiles"]); sc = next((L[j]["s"] for j in range(pk + 1, len(L)) if L[j]["tiles"] <= 100), None)
    m = min(x["tiles"] for x in B[i]["fin_trace"]); kb = next((L[j]["s"] for j in range(pk + 1, len(L)) if L[j]["tiles"] == m), None)
    return {"pic": L[pk]["s"], "S_chute": sc, "K_A": (sc - 50 if sc else None), "K_B": (sc - 10 if sc else None), "K_bas": kb, "min_fin_trace": m}


def run(args, out, env_extra=None):
    if (OUT / out).exists(): return f"deja {out}"
    env = dict(os.environ); env.update(env_extra or {})
    t0 = time.time(); p = subprocess.run([sys.executable, "ofsi/rl2/diag_recup.py", *args, "--out", str(OUT / out)], cwd=ROOT, env=env, capture_output=True, text=True)
    msg = (p.stdout.strip().splitlines() or [""])[-1][:400]
    if p.returncode != 0: msg = f"ECHEC {out} : " + p.stderr[-800:]
    print(f"[{round(time.time() - t0)}s] {msg}", flush=True); return msg


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--phase", required=True, choices=["fidele", "trace", "cf"]); ap.add_argument("--ids", required=True); ap.add_argument("--par", type=int, default=2)
    ap.add_argument("--from", dest="frm", type=int, default=None); ap.add_argument("--points", default=None, help="liste de points pour cf (defaut : K_A,K_bas ; id 1 : K_A,K_B,K_bas)")
    a = ap.parse_args(); ids = [int(x) for x in a.ids.split(",")]; jobs = []; B = bench()
    for i in ids:
        if a.phase == "fidele": jobs.append((["--agent", E08, "--id", str(i)], f"fidele_{i}.json", None))
        elif a.phase == "trace":
            frm = a.frm if a.frm is not None else points(i, B)["K_B"]
            jobs.append((["--agent", E08, "--id", str(i), "--trace-from", str(frm)], f"trace_{i}.json", TRACE_FAST))
        else:
            P = points(i, B); names = (a.points.split(",") if a.points else (["K_A", "K_B", "K_bas"] if i == 1 else ["K_A", "K_bas"]))
            for nm in names:
                K = P[nm]
                if K is None or K < 1: print("point indisponible", i, nm, P); continue
                H = str(K + 300)
                for sd in (1, 2, 3):
                    jobs.append((["--agent", f"relay:{K}:100000:{E08}|teacher5", "--teacher-seed", str(sd), "--id", str(i), "--horizon", H], f"cf_{i}_k{K}_v5s{sd}.json", None))
                    jobs.append((["--agent", f"relay:{K}:{K}:{E08}|reseed{sd}", "--id", str(i), "--horizon", H], f"cf_{i}_k{K}_e08r{sd}.json", None))
    print(len(jobs), "rejeux", flush=True)
    with ThreadPoolExecutor(a.par) as ex: list(ex.map(lambda j: run(*j), jobs))


if __name__ == "__main__":
    main()
