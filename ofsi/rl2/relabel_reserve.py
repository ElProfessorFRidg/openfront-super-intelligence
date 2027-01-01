"""Re-etiquette hors ligne une collecte du professeur sam_pression_complet (reserve 0,15) comme si le professeur avait une reserve plus haute (P1 : 0,30).
Possible car la reserve n'intervient qu'en aval (TeacherV5.act puis _pression) : elle ne change ni l'aleatoire ni la memoire du professeur, elle rabote ou retire un ordre, et la collecte est conduite par l'ELEVE (beta 0).
Calcul fait sur les observations stockees (float16) : approche, donc a VALIDER contre une vraie collecte avant usage.
  relabel_reserve.py --verite DOSSIER_ANCIEN DOSSIER_VRAI --seed N [--out f.json]     memes etats ? accord des etiquettes ?
Aucune issue de partie n'est lue."""
import os, sys, json, glob, argparse, pathlib
os.environ.setdefault("OFSI_OBS", "v3"); os.environ.setdefault("OFSI_FRACS", "fine"); os.environ.setdefault("OFSI_SPAWNFEAT", "share")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2 import space as S
T = S.T; AN, AP, BO = T["ATTACK_NEUTRAL"], T["ATTACK_PLAYER"], T["BOAT"]; PO, PS = S.OFF["players"]; OB, BS = S.OFF["boat"]
BORDER, ALLIED = 11 + 3, 11                      # player_feat : 4 + 4 relation + 3 type, puis allied, traitor, immune, border


def relabel(z, floor=0.30, def_mult=1.3, trig=0.25, seuil=0.60):
    """z : champs d'un fragment. Rend (types, ptrs, params, frac, modifiee)."""
    ty, pt, pa, fr = (z[k].copy() for k in ("types", "ptrs", "params", "frac")); n = len(ty); ch = np.zeros(n, bool)
    sv = z["self"].astype(np.float64); r, inc, troops = sv[:, 2], sv[:, 17], np.expm1(sv[:, 1] * 15); avail = (r - np.maximum(def_mult * inc, floor)) / np.maximum(r, 1e-9)     # en fraction de MES troupes
    att = np.isin(ty, (AN, AP, BO)) & (fr > avail[:, None] + 1e-4)
    pm = None
    for i in np.flatnonzero(att.any(1) & (sv[:, 20] == 0)):
        keep = []; av = avail[i]; tr = troops[i]; pl = z["players"][i].astype(np.float64); bk = z["bank"][i].astype(np.float64)
        for k in range(ty.shape[1]):
            t, p, f = int(ty[i, k]), int(pt[i, k]), float(fr[i, k])
            if t == T["STOP"]: break
            if t in (AN, AP, BO) and f > av:
                D = 0.0 if t == AN else (pl[p - PO, 2] * 4 if t == AP else (bk[p, 6] * 4))
                if (t != AP and av * tr < 1500) or av < 1.22 * D: continue
                f = min(0.95, av)
            keep.append((t, p, int(np.abs(S.FRACS - f).argmin()) if t in (AN, AP, BO) else int(pa[i, k]), f))
        lead = pl[:, 3].max() < 1 - 1e-3                  # tuiles / max(tous listes, moi) : 1 chez un autre = je ne mene pas (les joueurs NON listes sont ignores)
        if lead and sv[i, 3] >= trig and r[i] >= seuil and len(keep) < S.M_SUB and not any(x[0] == AP for x in keep):        # regle _pression de TeacherV5E2 : voisin attaquable le plus faible, sinon bateau
            m = np.unpackbits(z["ptr_mask"][i])[:S.NT * S.NB].reshape(S.NT, S.NB); js = [j for j in range(PO, PO + PS) if m[AP, j]]; fr_ = bool((pl[:, BORDER] > 0.5).any())
            if js: j = min(js, key=lambda j: pl[j - PO, 1]); D = pl[j - PO, 2] * 4; f = min(av, 1.67 * D); t = AP
            elif not fr_ and not any(x[0] == BO for x in keep) and (jb := [j for j in range(OB, OB + BS) if m[BO, j] and bk[j, 3] < 0.5]): j = min(jb, key=lambda j: bk[j, 5]); D = bk[j, 6] * 4; f = min(av, max(1500 / tr, 1.67 * D)); t = BO
            else: j = None
            if j is not None and f >= 1.22 * D and f * tr >= 1500: f = min(0.95, f); keep.append((t, j, int(np.abs(S.FRACS - f).argmin()), f))
        keep += [(0, 0, 0, 0.0)] * (S.M_SUB - len(keep)); new = np.array(keep)
        ty[i], pt[i], pa[i], fr[i] = new[:, 0], new[:, 1], new[:, 2], new[:, 3]; ch[i] = True
    return ty, pt, pa, fr, ch


def load(d, seed):
    Z = [np.load(f) for f in sorted(glob.glob(f"{d}/shard_{seed}_*.npz"))]; return {k: np.concatenate([z[k] for z in Z]) for k in Z[0].files}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--verite", nargs=2, required=True); ap.add_argument("--seed", type=int, required=True); ap.add_argument("--out"); a = ap.parse_args()
    A, B = load(a.verite[0], a.seed), load(a.verite[1], a.seed); ix = {(int(e), int(s)): i for i, (e, s) in enumerate(zip(B["ep"], B["step"]))}
    p = [(i, ix[k]) for i, k in enumerate(zip(A["ep"].tolist(), A["step"].tolist())) if k in ix]; i, j = map(np.array, zip(*p)); A, B = {k: v[i] for k, v in A.items()}, {k: v[j] for k, v in B.items()}
    etats = {k: bool(np.array_equal(A[k], B[k])) for k in ("self", "players", "units", "atts", "bank", "grid", "ptr_mask", "type_mask", "x_types", "x_ptrs", "x_params")}
    ty, pt, pa, fr, ch = relabel(A); n = len(ty); same = lambda a_, b_: np.all(a_ == b_, 1)
    vrai = same(A["types"], B["types"]) & same(A["ptrs"], B["ptrs"]) & same(A["params"], B["params"]); ok = same(ty, B["types"]) & same(pt, B["ptrs"]) & same(pa, B["params"])
    r = {"seed": a.seed, "decisions": n, "etats_identiques": etats, "etiquettes_changees_par_la_reserve_pct": round(100 * float((~vrai).mean()), 3), "accord_sans_reetiquetage_pct": round(100 * float(vrai.mean()), 3), "accord_apres_reetiquetage_pct": round(100 * float(ok.mean()), 3),
         "accord_sur_les_changees_pct": round(100 * float(ok[~vrai].mean()), 3) if (~vrai).any() else None, "accord_types_pct": round(100 * float(same(ty, B["types"]).mean()), 3), "abimees_a_tort": int((vrai & ~ok).sum()), "ecart_frac_max_si_accord": float(np.abs(fr - B["frac"])[ok].max())}
    r["exemples_desaccord"] = [{"avant": A["types"][k].tolist(), "vrai": B["types"][k].tolist(), "calcule": ty[k].tolist(), "frac_avant": A["frac"][k].round(4).tolist(), "frac_vrai": B["frac"][k].round(4).tolist(), "frac_calcule": fr[k].round(4).tolist(), "r": float(A["self"][k][2]), "part": float(A["self"][k][3])} for k in np.flatnonzero(~ok)[:12]]
    print(json.dumps(r, indent=1, ensure_ascii=False)); a.out and pathlib.Path(a.out).write_text(json.dumps(r, indent=1, ensure_ascii=False))


if __name__ == "__main__": main()
