"""Controle TECHNIQUE (fumee) de l'agent sv5head en partie reelle : quelques parties sur des graines techniques NON NUMERIQUES (`sv5pilot-tech-smoke-<i>`),
cartes d'entrainement non finales (jamais Asia / GiantWorldMap / Australia / MiddleEast), meme code de partie qu'eval_big.play.
Verifie : aucune erreur, tuile d'apparition choisie = tuile acceptee par le moteur, journal de la tete present, decisions jouees jusqu'a l'horizon ou la fin.
N'EST PAS une evaluation : aucune issue n'est interpretee, aucun test statistique ; les issues sont enregistrees pour transparence seulement.
Usage : OFSI_SPAWNVIEW=v5 bash perf/env_perception.sh ofsi/rl2/sv5_smoke.py --agents "sv5head:argmax:/.../head_best.pt,spawngreedy:runs/_snap/spawn_it2b_last.pt" --out /home/user/sv5_pilot/smoke.json"""
import sys, json, argparse, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

FORBIDDEN = {"Asia", "GiantWorldMap", "Australia", "MiddleEast"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--agents", required=True); ap.add_argument("--maps", default="Britannia,Iceland"); ap.add_argument("--bots", type=int, default=20)
    ap.add_argument("--games", type=int, default=2); ap.add_argument("--horizon", type=int, default=150); ap.add_argument("--out", required=True); a = ap.parse_args()
    maps = a.maps.split(","); assert not (FORBIDDEN & set(maps)), "carte interdite"; assert pathlib.Path(a.out).is_absolute()
    from ofsi.rl2.eval_big import play
    res = []; t0 = time.time()
    for m in maps:
        for g in range(a.games):
            spec = {"map": m, "bots": a.bots, "difficulty": "Medium", "overtime": True, "_seed": f"sv5pilot-tech-smoke-{m}-{g}", "_id": g + 1}
            for ag in a.agents.split(","):
                r = play((spec, ag, a.horizon)); it = r.get("integrite") or {}
                row = {"carte": m, "graine": spec["_seed"], "agent": ag, "erreur": (r.get("error") or "")[:500] or None, "fin": r.get("end"), "decisions": r.get("steps"), "spawn": r.get("spawn"),
                       "spawn_identique": it.get("spawn_identique"), "adapter_sha256": (it.get("code") or {}).get("adapter_sha256"), "git_dirty": (it.get("code") or {}).get("git_dirty"),
                       "issue_non_interpretee": {"victoire": r.get("win"), "survit": r.get("survit"), "part_territoire": r.get("part_territoire")}, "secondes": r.get("secondes")}
                res.append(row); print(json.dumps(row, ensure_ascii=False), flush=True)
    ok = all(r["erreur"] is None and r["spawn_identique"] is True for r in res)
    out = {"schema": "ofsi-sv5-smoke-1", "portee": "controle TECHNIQUE seulement (graines techniques non numeriques, quelques parties) : AUCUNE mesure de force", "technique_ok": ok, "parties": res, "secondes": round(time.time() - t0)}
    pathlib.Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False)); print("technique_ok", ok)


if __name__ == "__main__":
    main()
