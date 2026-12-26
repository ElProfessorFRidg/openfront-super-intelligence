"""Couverture des MECANIQUES par un jeu de demonstrations (MISSION §47 : « couverture de toutes les mecaniques », au-dela de la diversite des types).
Pour chaque type d'action de l'espace d'actions : decisions executees, parties qui l'utilisent, part des decisions ; et les types JAMAIS utilises (= mecaniques qu'un imitateur ne peut pas apprendre de ces donnees).
Usage : OFSI_OBS=v3 python ofsi/rl2/coverage.py --data "data/demos_real_v3*/shard_*.npz" --out benchmarks/coverage_teacher.json"""
import sys, glob, json, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2 import space as S


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--out", default=""); a = ap.parse_args()
    cnt = np.zeros(S.NT, np.int64); eps = [set() for _ in range(S.NT)]; allep = set(); n = 0
    for f in sorted(glob.glob(a.data)):
        d = np.load(f); e = d["ep"]; allep.update(np.unique(e).tolist()); t = d["types"][:, 0]; n += len(t); cnt += np.bincount(t, minlength=S.NT)
        for k in range(S.NT):
            if (t == k).any(): eps[k].update(np.unique(e[t == k]).tolist())
    rows = [{"type": S.TYPES[k] if hasattr(S, "TYPES") else k, "decisions": int(cnt[k]), "part": float(cnt[k] / n), "parties": len(eps[k])} for k in range(S.NT)]
    never = [r["type"] for r in rows if r["decisions"] == 0]
    out = {"data": a.data, "decisions": int(n), "parties": len(allep), "types_total": S.NT, "types_utilises": S.NT - len(never), "jamais_utilises": never, "detail": rows}
    print(f"{n} decisions, {len(allep)} parties : {S.NT - len(never)}/{S.NT} types utilises ; JAMAIS : {never}")
    if a.out: pathlib.Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
