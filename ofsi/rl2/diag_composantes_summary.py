"""Resume du contrefactuel par composante : porte de fidelite, issue locale, decisions sous attaque, compteurs d'intervention ; ecrit reports/diag_composantes/summary.json (+ imprime les tableaux).
Criteres fixes d'avance (docs/DIAGNOSTIC_COMPOSANTES.md) : (1) survie locale a mort d'origine + 150 decisions ; (2) decisions sous attaque entrante entre K1+1 et la fin du suivi (avec le nombre de decisions observees).
Usage : python ofsi/rl2/diag_composantes_summary.py"""
import json, gzip, pathlib, collections, re

ROOT = pathlib.Path(__file__).resolve().parents[2]; DC = ROOT / "reports/diag_composantes"; DM = ROOT / "reports/diag_morts"
KEYS = ("tick", "tiles", "troops", "gold", "units")
ARMS = ("ctrl", "capped", "cap5", "hold", "city", "all", "city2")


def load(p): return json.loads((gzip.open(p, "rb") if str(p).endswith(".gz") else open(p, "rb")).read())
def traj(d): return [x for x in d["trajectoire"] if "tick" in x]


def win(W):
    if not W: return None
    c = collections.Counter(a for x in W for a in x.get("acts", []))
    return {"n": len(W), "ATTACK_PLAYER": c["ATTACK_PLAYER"], "ATTACK_NEUTRAL": c["ATTACK_NEUTRAL"], "BOAT": c["BOAT"], "BUILD_City": c["BUILD_City"], "BUILD_Defense Post": c["BUILD_Defense Post"],
            "reserve_moy": round(sum(x["troops"] / max(1, x["maxTroops"]) for x in W) / len(W), 3), "sous_attaque": sum(1 for x in W if x["inc"]), "villes_fin": W[-1]["units"].get("City", 0)}


def main():
    rows = []
    for p in sorted((DC / "runs").glob("c_*.json.gz")):
        d = load(p); i, k1, arm, sd = d["id"], d["K1"], d["bras"], d["graine_decodage"]
        ref = traj(load(DM / f"e08_{i}_warm.json")); tr = traj(d); m = k1 - 1                  # enregistrement j = appel d'agent n j+2 : les decisions 1..K1 = enregistrements 0..K1-2 ; l'apres-K1 commence a l'enregistrement K1-1
        bad = [j for j in range(min(m, len(ref), len(tr))) if any(tr[j][k] != ref[j][k] for k in KEYS)]; fid = (not bad) and len(tr) >= m
        end = d["resultat"]["end"]; post = tr[m:]; w = win(post); w100 = win(post[:100]); w50 = win(post[:50])
        old = None
        if arm == "ctrl":                                                                      # le temoin doit reproduire EXACTEMENT l'ancien bras `reseed<N>` de reports/diag_morts (meme graine, meme K1)
            f = DM / f"cf_{i}_k{k1}_reseed{sd}.json"
            if f.exists(): od = json.loads(f.read_text()); old = (od["resultat"]["tuiles_hist"] == d["resultat"]["tuiles_hist"] and od["resultat"]["steps"] == d["resultat"]["steps"] and od["resultat"]["end"] == end)
        rows.append({"id": i, "K1": k1, "bras": arm, "graine": sd, "fichier": p.name, "fidele": fid, "premier_ecart": (bad[0] if bad else None), "ctrl_identique_ancien_reseed": old,
                     "fin": end, "decisions": d["resultat"]["steps"], "vivant_fin_suivi": end in ("horizon", "win"), "horizon": d["horizon"], "tuiles_fin": (tr[-1]["tiles"] if tr else 0), "tuiles_K1+50": (tr[m + 49]["tiles"] if m + 49 < len(tr) else 0),
                     "tuiles_hist": d["resultat"]["tuiles_hist"], "fenetre_post_K1": w, "fenetre_50": w50, "fenetre_100": w100, "compteurs": d["composante"]["compteurs"], "n_evenements": d["composante"]["n_evenements"]})
    (DC / "summary.json").write_text(json.dumps(rows, indent=1))
    print(f"{len(rows)} rejeux ; non fideles : {[ (r['fichier']) for r in rows if not r['fidele']]}")
    print("temoins identiques a l'ancien bras reseed :", collections.Counter(r["ctrl_identique_ancien_reseed"] for r in rows if r["bras"] == "ctrl"))
    ids = sorted({r["id"] for r in rows}); by = {(r["id"], r["bras"], r["graine"]): r for r in rows}
    print("\nSURVIE locale (vivants / 3 graines) et decisions sous attaque (s/obs, sommees sur 3 graines)")
    print("id   " + "".join(f"{a:>16}" for a in ARMS))
    tot = {a: [0, 0, 0, 0] for a in ARMS}                                                      # vivants, runs, sous_attaque, observees
    for i in ids:
        line = f"{i:<5}"
        for a in ARMS:
            rr = [by[(i, a, s)] for s in (1, 2, 3) if (i, a, s) in by]
            if not rr: line += f"{'-':>16}"; continue
            v = sum(r["vivant_fin_suivi"] for r in rr); sa = sum(r["fenetre_post_K1"]["sous_attaque"] for r in rr); ob = sum(r["fenetre_post_K1"]["n"] for r in rr)
            line += f"{f'{v}/{len(rr)} {sa}/{ob}':>16}"; t = tot[a]; t[0] += v; t[1] += len(rr); t[2] += sa; t[3] += ob
        print(line)
    print("tot  " + "".join(f"{(f'{tot[a][0]}/{tot[a][1]} {tot[a][2]}/{tot[a][3]}'):>16}" for a in ARMS))
    print("\nhors id 12 (3/3 temoins survivent : toute perturbation suffit) :")
    for a in ARMS:
        rr = [r for r in rows if r["bras"] == a and r["id"] != 12]
        if rr: print(f"  {a:<8} vivants {sum(r['vivant_fin_suivi'] for r in rr)}/{len(rr)}  sous attaque {sum(r['fenetre_post_K1']['sous_attaque'] for r in rr)}/{sum(r['fenetre_post_K1']['n'] for r in rr)}")
    print("\nappariement par (id, graine) contre le temoin : [bras vivant & temoin mort] / [bras mort & temoin vivant]")
    for a in ARMS[1:]:
        up = dn = 0
        for (i, b, s), r in by.items():
            if b != a or (i, "ctrl", s) not in by: continue
            c = by[(i, "ctrl", s)]; up += r["vivant_fin_suivi"] and not c["vivant_fin_suivi"]; dn += (not r["vivant_fin_suivi"]) and c["vivant_fin_suivi"]
        print(f"  {a:<8} {up} / {dn}")
    print("\nfenetre fixe : 100 premieres decisions apres K1 (sommes sur toutes les graines ; n = decisions observees ; reserve = moyenne des moyennes)")
    for a in ARMS:
        rr = [r for r in rows if r["bras"] == a]
        if not rr: continue
        W = [r["fenetre_100"] for r in rr]
        print(f"  {a:<8} n={sum(w['n'] for w in W):>4}  sous attaque {sum(w['sous_attaque'] for w in W):>4}  ATTACK_PLAYER {sum(w['ATTACK_PLAYER'] for w in W):>4}  ATTACK_NEUTRAL {sum(w['ATTACK_NEUTRAL'] for w in W):>4}  BOAT {sum(w['BOAT'] for w in W):>3}  BUILD_City {sum(w['BUILD_City'] for w in W):>3}  "
              f"Defense Post {sum(w['BUILD_Defense Post'] for w in W):>3}  reserve {sum(w['reserve_moy'] for w in W) / len(W):.2f}  villes_fin_moy {sum(w['villes_fin'] for w in W) / len(W):.1f}")
    print("\nissues par bras (fin du suivi)")
    for a in ARMS:
        c = collections.Counter(r["fin"] for r in rows if r["bras"] == a)
        if c: print(f"  {a:<8} {dict(c)}")
    print("\ncompteurs d'intervention (sommes sur les rejeux du bras)")
    for a in ARMS:
        c = collections.Counter()
        for r in rows:
            if r["bras"] == a: c.update(r["compteurs"])
        print(f"  {a:<8} {dict(c)}")


if __name__ == "__main__":
    main()
