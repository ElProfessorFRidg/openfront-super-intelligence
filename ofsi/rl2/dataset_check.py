"""VALIDATION de corpus de demonstrations (STR-018) : identites globales d'episodes, continuite (episode, step), trajectoires tronquees (pas de marqueur `last`), doublons identiques ou CONTRADICTOIRES entre shards, melange de profils d'observation,
episodes presents dans deux shards de collectes differentes. Produit un rapport JSON avec la liste d'episodes a mettre en QUARANTAINE ; ne modifie jamais les shards. Usage : python ofsi/rl2/dataset_check.py "data/xxx/shard_*.npz" --out rapport.json [--profile-players 64 --profile-self 56]"""
import sys, glob, json, hashlib, argparse, pathlib
import numpy as np


def check(pattern, profile=None):
    files = sorted(glob.glob(pattern)); rows = {}; problems = {"profil_incompatible": [], "doublon_identique": [], "doublon_contradictoire": [], "episode_dans_deux_shards": [], "step_discontinu": [], "tronque_sans_last": [], "champs_manquants": []}
    need = ("ep", "step", "last", "types", "ptrs", "params")
    for f in files:
        z = np.load(f)
        miss = [k for k in need if k not in z.files]
        if miss: problems["champs_manquants"].append({"shard": f, "manque": miss}); continue
        if profile and "players" in z.files and "self" in z.files and (z["players"].shape[1], z["self"].shape[1]) != tuple(profile): problems["profil_incompatible"].append({"shard": f, "dims": [int(z["players"].shape[1]), int(z["self"].shape[1])], "attendu": list(profile)})
        for i in range(len(z["ep"])):
            h = hashlib.sha1(z["types"][i].tobytes() + z["ptrs"][i].tobytes() + z["params"][i].tobytes()).hexdigest()[:12]
            rows.setdefault((int(z["ep"][i]), int(z["step"][i])), []).append((f, h, bool(z["last"][i])))
    eps = {}
    for (ep, st), lst in rows.items():
        shards = {x[0] for x in lst}
        if len(lst) > 1:
            same = len({x[1] for x in lst}) == 1
            problems["doublon_identique" if same else "doublon_contradictoire"].append({"ep": ep, "step": st, "shards": sorted(shards)})
        eps.setdefault(ep, {}).setdefault(st, lst)
    quarantaine = set()
    for ep, d in eps.items():
        steps = sorted(d); files_ep = {x[0] for lst in d.values() for x in lst}
        if len(files_ep) > 1 and len({pathlib.Path(f).name.split("_")[1] for f in files_ep if "_" in pathlib.Path(f).name}) > 1: problems["episode_dans_deux_shards"].append({"ep": ep, "shards": sorted(files_ep)}); quarantaine.add(ep)
        if steps != list(range(steps[0], steps[0] + len(steps))): problems["step_discontinu"].append({"ep": ep, "steps_manquants": sorted(set(range(steps[0], steps[-1] + 1)) - set(steps))[:10]}); quarantaine.add(ep)
        if not any(x[2] for lst in d.values() for x in lst): problems["tronque_sans_last"].append({"ep": ep, "decisions": len(steps)}); quarantaine.add(ep)
    for k in ("doublon_contradictoire",): quarantaine |= {x["ep"] for x in problems[k]}
    return {"shards": len(files), "episodes": len(eps), "decisions": len(rows), "problemes": {k: len(v) for k, v in problems.items()}, "details": {k: v[:20] for k, v in problems.items() if v}, "quarantaine_episodes": sorted(quarantaine), "propre": not any(problems.values())}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("pattern"); ap.add_argument("--out", default=""); ap.add_argument("--profile-players", type=int, default=0); ap.add_argument("--profile-self", type=int, default=0); a = ap.parse_args()
    rep = check(a.pattern, (a.profile_players, a.profile_self) if a.profile_players else None); print(json.dumps({k: rep[k] for k in ("shards", "episodes", "decisions", "problemes", "propre")}, ensure_ascii=False))
    if a.out: pathlib.Path(a.out).write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    sys.exit(0 if rep["propre"] else 3)
