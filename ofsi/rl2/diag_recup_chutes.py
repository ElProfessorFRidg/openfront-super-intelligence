"""Resume des rejeux traces trace_<id>.json (porte P2) du diagnostic de recuperation (docs/DIAGNOSTIC_RECUPERATION.md § 0.5, § 0.9, § 0.11) :
pour les decisions tracees a <= 100 tuiles : comptes de decisions ou ATTACK_PLAYER / BOAT / ALLY_BREAK / ATTACK_NEUTRAL sont autorises, ou une conquete sans annexion
previsible existe (conquetes_sans_annexion > 0, voisins non allies), ou de la terre neutre est adjacente ; ordres emis par type ; probabilite moyenne (1re sous-action)
d'ATTACK_PLAYER quand il est autorise ; transports en mer ; voisins ; derniere decision et evenements de conquete. -> reports/diag_recuperation/chutes.json"""
import json, pathlib, argparse
from collections import Counter
OUT = pathlib.Path(__file__).resolve().parents[2] / "reports/diag_recuperation"


def resume(i, seuil=100):
    d = json.loads((OUT / f"trace_{i}.json").read_text()); R = [r for r in d["trace"] if (r.get("self") or {}).get("tiles") is not None and r["self"]["tiles"] <= seuil]
    if not R: return {"id": i, "n": 0}
    c = Counter(); emis = Counter(); pap = []; voisins = Counter(); ev = []; kbas_like = None
    for r in R:
        ta = set(r["types_autorises"]); v = r.get("voisinage") or {}
        for t in ("ATTACK_PLAYER", "BOAT", "ALLY_BREAK", "ATTACK_NEUTRAL", "CANCEL_BOAT"): c[t + "_autorise"] += t in ta
        c["conquete_sans_annexion"] += (v.get("conquetes_sans_annexion") or 0) > 0
        c["terre_neutre_adjacente"] += (v.get("terre_neutre_adjacente") or 0) > 0
        c["enclave_E_b"] += v.get("enclave_de") is not None
        c["voisin_non_allie"] += any(not w["ami"] for w in (v.get("voisins_joueurs") or {}).values())
        c["seulement_allies"] += bool(v.get("voisins_joueurs")) and all(w["ami"] for w in v["voisins_joueurs"].values())
        c["attaque_entrante"] += bool(r.get("inc"))
        for o in r["ordres"]: emis[o["type"]] += 1
        if "ATTACK_PLAYER" in ta and r["dist_agent"]: pap.append(dict(r["dist_agent"][0]["types_top"]).get("ATTACK_PLAYER", 0.0))
        for k, w in (v.get("voisins_joueurs") or {}).items(): voisins[(k, w["type"], w["ami"])] += 1
        for e in (r.get("apres") or {}).get("evenements") or []:
            if e.get("k") == "conquest": ev.append({"s": r["s"], **e})
    last = R[-1]
    return {"id": i, "n": len(R), "s_premiere": R[0]["s"], "s_derniere": last["s"], "comptes": dict(c), "ordres_emis": dict(emis),
            "p_attack_player_moyenne_si_autorise": (round(sum(pap) / len(pap), 4) if pap else None), "n_autorise_attack_player": len(pap),
            "voisins": [[k[0], k[1], k[2], n] for k, n in voisins.most_common()], "conquetes_moteur": ev,
            "etat_derniere": {k: last["self"].get(k) for k in ("tiles", "troops", "maxTroops", "gold", "boats", "boatsMax", "units")},
            "transports_derniere": last.get("transports"), "ordres_derniere": last["ordres"], "fin": d["resultat"]["end"], "decisions": d["resultat"]["steps"]}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ids", default="1,8,15,17,21,54,58"); a = ap.parse_args()
    out = {i: resume(int(i)) for i in a.ids.split(",")}
    (OUT / "chutes.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    for i, x in out.items():
        print("id", i, {k: x.get(k) for k in ("n", "s_premiere", "s_derniere", "p_attack_player_moyenne_si_autorise", "n_autorise_attack_player")})
        print("   comptes", x.get("comptes")); print("   emis", x.get("ordres_emis")); print("   voisins", (x.get("voisins") or [])[:6])
        print("   conquetes", x.get("conquetes_moteur")); print("   derniere", x.get("etat_derniere"), "transports", [(t["troupes"], t["cible"]) for t in x.get("transports_derniere") or []])
        print("   ordres derniere", [(o["type"], o.get("troupes"), (o.get("cible") or {}).get("troupes") if isinstance(o.get("cible"), dict) else None) for o in x.get("ordres_derniere") or []])


if __name__ == "__main__":
    main()
