"""Entrainement PILOTE de la tete d'apparition sv5 (ofsi/rl2/sv5_head.py) sur la collecte riche (ofsi/rl2/sv5_collect.py).

Reseau de base GELE (it2b par defaut : runs/_snap/spawn_it2b_last.pt, SHA-256 verifie) ; seule la tete est entrainee. Pertes :
  - valeur : MSE entre la valeur predite et log10(part de terre) des branches contrefactuelles, a chaque horizon releve ;
  - politique (« amelioration par rollouts ») : entropie croisee entre les scores restreints aux K candidats evalues et la cible softmax(y_H / tau) ;
  - imitation v5 (poids faible) : entropie croisee du score sur l'etiquette du professeur v5 (masse maximale, tirage parmi les ex aequo).
Le DAgger n'a pas d'objet ici : l'etat d'apparition ne depend pas de la politique (une seule decision, au tick 1).
Bras : `sv5` (entrees sv5) et `ctrl` (MEME tete, entrees sv5 a zero : bras A du plan), memes graines, memes lots, memes epoques.
Decoupage PAR PARTIE (sha256 de l'indice de partie) : entrainement 70 % / validation 15 % (choix de l'epoque) / test 15 % (rapport, jamais utilise pour choisir).
Une perte ou une correlation hors ligne N'EST PAS une mesure de force (aucune partie complete ici).

Usage : OFSI_SPAWNVIEW=v5 bash perf/env_perception.sh ofsi/rl2/train_sv5_pilot.py --data "/home/user/sv5_pilot/data/sv5_shard_*.npz" --arm sv5 --out /home/user/sv5_pilot/runs/sv5_s0 --epochs 80 --seed 0
        ... --compare /home/user/sv5_pilot/runs/sv5_s0,/home/user/sv5_pilot/runs/ctrl_s0 --out rapport.json"""
import sys, os, json, time, glob, hashlib, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
import torch
import torch.nn.functional as F
from ofsi.rl2 import space as S, spawn_view as SV
from ofsi.rl2 import ckpt as C
from ofsi.rl2.sv5_head import SV5SpawnHead, value_target, save_head, load_head, base_spawn_scores, INPUT_KEYS

BASE_DEFAULT = "runs/_snap/spawn_it2b_last.pt"
BASE_KEYS = ("self", "players", "pmask", "units", "umask", "atts", "amask", "bank", "bmask", "type_mask", "ptr_mask", "grid")


def split_of(game):
    """0 = entrainement, 1 = validation, 2 = test ; deterministe, par partie."""
    u = int(hashlib.sha256(f"sv5pilot-split|{int(game)}".encode()).hexdigest()[:8], 16) / 2 ** 32
    return 0 if u < 0.70 else (1 if u < 0.85 else 2)


def load_data(pattern):
    from ofsi.rl2.sv5_collect import unpack_sv5
    files = sorted(glob.glob(pattern))
    if not files: raise SystemExit(f"aucun fragment : {pattern}")
    O = {k: [] for k in BASE_KEYS + INPUT_KEYS}; L = {k: [] for k in ("v5_idx", "cf_idx", "cf_share", "cf_alive", "cand_mass", "game", "n_cand")}; seen = set()
    for f in files:
        d = np.load(f)
        for i in range(len(d["game"])):
            g = int(d["game"][i])
            if g in seen: raise SystemExit(f"partie {g} en double ({f})")
            seen.add(g); o = unpack_sv5(d, i)
            for k in O: O[k].append(o[k])
            for k in L: L[k].append(d[k][i])
    O = {k: np.stack(v) for k, v in O.items()}; L = {k: np.stack(v) for k, v in L.items()}
    return O, L, files


def to_t(O, idx, keys):
    return {k: torch.from_numpy(O[k][idx]) for k in keys}


def precompute_base(O, base_path):
    pl = C.load(base_path, "cpu"); m = C.build_model(pl, "cpu").eval(); out = []
    for i in range(0, len(O["bank"]), 64):
        idx = np.arange(i, min(i + 64, len(O["bank"]))); out.append(base_spawn_scores(m, to_t(O, idx, BASE_KEYS)))
    return torch.cat(out).numpy(), C.sha(base_path)


def r2(pred, y):
    pred, y = np.asarray(pred, np.float64), np.asarray(y, np.float64)
    if len(y) < 3: return None
    ss = ((y - y.mean()) ** 2).sum(); return float(1 - ((y - pred) ** 2).sum() / ss) if ss > 0 else None


def evaluate(head, O, L, BS, Y, idx, tau, hmain):
    """Metriques hors ligne sur les parties `idx` : pertes, R2 de la valeur (tous horizons, horizon principal), exactitude de classement intra-partie,
    accord avec v5, part et regret (en log10 de part) du candidat choisi parmi les K evalues, comparee a v5 et au meilleur evalue."""
    head.eval(); res = {"n_parties": int(len(idx))}
    if len(idx) == 0: return res
    with torch.no_grad():
        sc, val = head(to_t(O, idx, INPUT_KEYS), torch.from_numpy(BS[idx]))
    sc, val = sc.numpy(), val.numpy(); cf = L["cf_idx"][idx].astype(np.int64); y = Y[idx]; mk = cf >= 0
    vp = np.take_along_axis(val, np.clip(cf, 0, None)[..., None].repeat(val.shape[-1], -1), 1)           # [n, K, n_val]
    yy, pp = y[mk], vp[mk]; res["r2_par_horizon"] = [r2(pp[:, h], yy[:, h]) for h in range(y.shape[-1])]; res["r2_principal"] = res["r2_par_horizon"][hmain]
    res["mse_valeur"] = float(np.nanmean((pp - yy) ** 2))
    # classement intra-partie (paires d'ecart > 0,05 en log10, horizon principal)
    ok = tot = 0; okb = 0; regret_head = []; regret_v5 = []; gain_vs_v5 = []; agree_v5 = 0
    for r in range(len(idx)):
        js = [j for j in range(cf.shape[1]) if cf[r, j] >= 0]; yr = y[r, js, hmain]; pr = vp[r, js, hmain]; sr = sc[r, cf[r, js]]
        for a in range(len(js)):
            for b in range(a + 1, len(js)):
                if abs(yr[a] - yr[b]) > 0.05: tot += 1; ok += int((pr[a] - pr[b]) * (yr[a] - yr[b]) > 0); okb += int((sr[a] - sr[b]) * (yr[a] - yr[b]) > 0)
        jh = int(np.argmax(sr)); regret_head.append(float(yr.max() - yr[jh])); regret_v5.append(float(yr.max() - yr[0])); gain_vs_v5.append(float(yr[jh] - yr[0]))       # cf[0] = choix de v5
        agree_v5 += int(int(np.argmax(sc[r])) == int(L["v5_idx"][idx[r]]))
    res.update({"paires_classees": tot, "classement_valeur": ok / tot if tot else None, "classement_score": okb / tot if tot else None, "regret_tete_parmi_K": float(np.mean(regret_head)), "regret_v5_parmi_K": float(np.mean(regret_v5)),
                "gain_tete_vs_v5_parmi_K": float(np.mean(gain_vs_v5)), "accord_argmax_v5": agree_v5 / len(idx),
                "note": "choix restreint aux K candidats evalues (etiquettes connues) ; log10 de part de terre a l'horizon principal ; proxy de croissance, PAS une mesure de force"})
    return res


def train(a):
    torch.manual_seed(a.seed); np.random.seed(a.seed); torch.set_num_threads(a.threads)
    out = pathlib.Path(a.out); assert out.is_absolute(); out.mkdir(parents=True, exist_ok=True)
    O, L, files = load_data(a.data); BS, base_sha = precompute_base(O, a.base)
    Y = value_target(L["cf_share"]); n_val = Y.shape[-1]; hmain = n_val - 1 if a.hmain < 0 else a.hmain
    sp = np.array([split_of(g) for g in L["game"]]); tr, va, te = (np.flatnonzero(sp == s) for s in (0, 1, 2))
    head = SV5SpawnHead(d=a.d, layers=a.layers, n_val=n_val, use_sv5=(a.arm == "sv5"))
    opt = torch.optim.AdamW(head.parameters(), lr=a.lr, weight_decay=a.wd)
    cfg = {"schema": "ofsi-sv5pilot-train-1", "args": vars(a), "fragments": [(f, hashlib.sha256(open(f, "rb").read()).hexdigest()) for f in files], "n_parties": int(len(L["game"])), "split": {"train": int(len(tr)), "val": int(len(va)), "test": int(len(te))},
           "base_ckpt": a.base, "base_sha256": base_sha, "n_val": n_val, "h_principal": hmain, "params_tete": sum(p.numel() for p in head.parameters()), "meta_ckpt": C.meta(), "obs": S.OBS_PROFILE, "spawnfeat": S.SPAWNFEAT, "sv5_version": SV.VERSION}
    rng = np.random.default_rng(a.seed); best = (-1e9, None); t0 = time.time(); step = 0; ep0 = 1; lp = out / "head_latest.pt"
    if lp.exists() and (out / "metrics.jsonl").exists():          # REPRISE apres redemarrage : poids, optimiseur, generateurs, meilleur critere ; metriques tronquees a l'epoque reprise
        pl = C.load(str(lp), "cpu"); prev = pl["config"]
        if prev["fragments"] != cfg["fragments"] or prev["args"] != cfg["args"]: raise SystemExit(f"reprise refusee : donnees ou arguments differents de {lp}")
        head.load_state_dict(pl["head"]); opt.load_state_dict(pl["opt"]); rng.bit_generator.state = pl["np_rng"]; torch.set_rng_state(pl["torch_rng"]); best = tuple(pl["best"]); step = pl["step"]; ep0 = pl["epoch"] + 1; cfg = prev
        keep = [l for l in open(out / "metrics.jsonl") if l.strip() and json.loads(l).get("epoch", -1) <= pl["epoch"] and "reprise" not in l]
        mlog = open(out / "metrics.jsonl", "w"); mlog.writelines(keep); mlog.write(json.dumps({"reprise": True, "depuis_epoque": pl["epoch"], "t": time.strftime("%Y-%m-%d %H:%M:%S")}) + "\n"); mlog.flush()
        print(f"reprise a l'epoque {ep0}", flush=True)
    else:
        (out / "config.json").write_text(json.dumps(cfg, indent=1, ensure_ascii=False)); mlog = open(out / "metrics.jsonl", "w")
        e0 = {"epoch": 0, "val": evaluate(head, O, L, BS, Y, va, a.tau, hmain)}; mlog.write(json.dumps(e0) + "\n"); mlog.flush()
    for ep in range(ep0, a.epochs + 1):
        head.train(); perm = rng.permutation(tr); acc = {"l_val": 0.0, "l_pol": 0.0, "l_bc": 0.0, "n": 0}
        for i in range(0, len(perm), a.bs):
            b = perm[i:i + a.bs]; o = to_t(O, b, INPUT_KEYS); bs = torch.from_numpy(BS[b]); sc, val = head(o, bs)
            cf = torch.from_numpy(L["cf_idx"][b].astype(np.int64)); mk = cf >= 0; y = torch.from_numpy(Y[b]); cfc = cf.clamp(min=0)
            vp = torch.gather(val, 1, cfc.unsqueeze(-1).expand(-1, -1, n_val))
            ym = torch.nan_to_num(y); l_val = (((vp - ym) ** 2).mean(-1) * mk).sum() / mk.sum()
            s_cf = torch.gather(sc, 1, cfc).masked_fill(~mk, -1e9); q = torch.softmax(torch.nan_to_num(y[..., hmain], nan=-1e9).masked_fill(~mk, -1e9) / a.tau, -1)
            l_pol = -(q * torch.log_softmax(s_cf, -1)).sum(-1).mean()
            l_bc = F.cross_entropy(sc, torch.from_numpy(L["v5_idx"][b].astype(np.int64)))
            loss = a.w_val * l_val + a.w_pol * l_pol + a.w_bc * l_bc
            opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(head.parameters(), 1.0); opt.step(); step += 1
            for k, v in (("l_val", l_val), ("l_pol", l_pol), ("l_bc", l_bc)): acc[k] += float(v) * len(b)
            acc["n"] += len(b)
        trm = {k: acc[k] / max(1, acc["n"]) for k in ("l_val", "l_pol", "l_bc")}
        ev = evaluate(head, O, L, BS, Y, va, a.tau, hmain); rec = {"epoch": ep, "step": step, "train": trm, "val": ev, "sec": round(time.time() - t0, 1)}
        mlog.write(json.dumps(rec) + "\n"); mlog.flush()
        crit = -ev["mse_valeur"] if ev.get("mse_valeur") is not None else -trm["l_val"]                       # critere de choix FIXE AVANT : MSE de valeur en validation (sans validation : perte d'entrainement, fumee seulement)
        if crit > best[0]: best = (crit, ep); save_head(str(out / "head_best.pt"), head, a.base, base_sha, {"epoch": ep, "step": step, "arm": a.arm, "config": cfg, "critere": "min MSE valeur (validation)"})
        save_head(str(lp), head, a.base, base_sha, {"epoch": ep, "step": step, "arm": a.arm, "config": cfg, "opt": opt.state_dict(), "np_rng": rng.bit_generator.state, "torch_rng": torch.get_rng_state(), "best": list(best)})      # APRES head_best (reprise sans perte)
        print(f"ep {ep:3d} | train val={trm['l_val']:.4f} pol={trm['l_pol']:.4f} bc={trm['l_bc']:.4f} | val mse={ev.get('mse_valeur', float('nan')):.4f} r2={ev.get('r2_principal')} rang={ev.get('classement_valeur')} gainK={ev.get('gain_tete_vs_v5_parmi_K')} | {time.time() - t0:.0f}s", flush=True)
    hb, _ = load_head(str(out / "head_best.pt")); fin = {"meilleure_epoque": best[1], "val": evaluate(hb, O, L, BS, Y, va, a.tau, hmain), "test": evaluate(hb, O, L, BS, Y, te, a.tau, hmain),
                                                       "init_identique_base_test": evaluate(SV5SpawnHead(d=a.d, layers=a.layers, n_val=n_val, use_sv5=(a.arm == "sv5")), O, L, BS, Y, te, a.tau, hmain)}
    (out / "final.json").write_text(json.dumps(fin, indent=1)); curves(out); print("termine", json.dumps({k: fin[k] for k in ("meilleure_epoque",)}), flush=True)


def curves(run):
    """Courbes de perte (SVG autonome, sans dependance) : entrainement et validation par epoque."""
    R = [json.loads(l) for l in open(pathlib.Path(run) / "metrics.jsonl") if l.strip()]; R = [r for r in R if "train" in r and "val" in r]
    if not R: return
    series = {"train l_val": [r["train"]["l_val"] for r in R], "train l_pol": [r["train"]["l_pol"] for r in R], "val mse_valeur": [r["val"].get("mse_valeur") for r in R], "train l_bc": [r["train"]["l_bc"] for r in R]}
    W, H, P = 720, 360, 40; cols = ["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd"]; allv = [v for s in series.values() for v in s if v is not None]; lo, hi = min(allv), max(allv)
    X = lambda i: P + (W - 2 * P) * i / max(1, len(R) - 1); Yf = lambda v: H - P - (H - 2 * P) * (v - lo) / max(1e-9, hi - lo)
    el = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}"><rect width="100%" height="100%" fill="white"/>', f'<text x="{P}" y="20" font-size="13">{pathlib.Path(run).name} : pertes par epoque (min {lo:.3f}, max {hi:.3f})</text>']
    for c, (name, s) in zip(cols, series.items()):
        el.append(f'<polyline fill="none" stroke="{c}" stroke-width="1.5" points="' + " ".join(f"{X(i):.1f},{Yf(v):.1f}" for i, v in enumerate(s) if v is not None) + '"/>')
        el.append(f'<text x="{W - 200}" y="{40 + 16 * list(series).index(name)}" font-size="12" fill="{c}">{name}</text>')
    el.append("</svg>"); (pathlib.Path(run) / "courbes.svg").write_text("\n".join(el))


def compare(a):
    """Bras sv5 vs ctrl (memes donnees, meme decoupage) sur le TEST : difference de MSE / R2 / classement, IC 95 % par bootstrap PAR PARTIE (2000 tirages)."""
    runs = a.compare.split(","); O, L, _ = load_data(a.data); BS, _ = precompute_base(O, a.base); Y = value_target(L["cf_share"]); sp = np.array([split_of(g) for g in L["game"]]); te = np.flatnonzero(sp == 2)
    preds = {}
    for r in runs:
        h, pl = load_head(str(pathlib.Path(r) / "head_best.pt"))
        with torch.no_grad(): _, val = h(to_t(O, te, INPUT_KEYS), torch.from_numpy(BS[te]))
        cf = L["cf_idx"][te].astype(np.int64); vp = np.take_along_axis(val.numpy(), np.clip(cf, 0, None)[..., None].repeat(val.shape[-1], -1), 1); preds[r] = (vp, pl.get("arm"))
    cf = L["cf_idx"][te]; mk = cf >= 0; hmain = Y.shape[-1] - 1; y = Y[te][..., hmain]
    se = {r: np.where(mk, (preds[r][0][..., hmain] - y) ** 2, np.nan) for r in runs}
    per_game = {r: np.nanmean(se[r], 1) for r in runs}; d = per_game[runs[1]] - per_game[runs[0]]                    # > 0 : le premier bras predit mieux
    rng = np.random.default_rng(0); bs = [float(np.mean(d[rng.integers(0, len(d), len(d))])) for _ in range(2000)]
    out = {"test_parties": int(len(te)), "bras": {r: preds[r][1] for r in runs}, "mse_test": {r: float(np.nanmean(se[r])) for r in runs}, "delta_mse_ctrl_moins_sv5": float(np.mean(d)),
           "ic95_bootstrap_par_partie": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], "horizon_principal": hmain,
           "portee": "prediction hors ligne de la croissance sous v5 (proxy) ; couverture/usage de l'information, PAS une mesure de force ni de gain en partie"}
    print(json.dumps(out, indent=1)); (pathlib.Path(a.out)).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True); ap.add_argument("--out", required=True); ap.add_argument("--arm", choices=["sv5", "ctrl"], default="sv5"); ap.add_argument("--base", default=BASE_DEFAULT)
    ap.add_argument("--epochs", type=int, default=80); ap.add_argument("--bs", type=int, default=32); ap.add_argument("--lr", type=float, default=1e-3); ap.add_argument("--wd", type=float, default=1e-4)
    ap.add_argument("--d", type=int, default=64); ap.add_argument("--layers", type=int, default=2); ap.add_argument("--tau", type=float, default=0.1); ap.add_argument("--hmain", type=int, default=-1)
    ap.add_argument("--w-val", dest="w_val", type=float, default=1.0); ap.add_argument("--w-pol", dest="w_pol", type=float, default=1.0); ap.add_argument("--w-bc", dest="w_bc", type=float, default=0.1)
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--threads", type=int, default=2); ap.add_argument("--compare", default="")
    a = ap.parse_args()
    if not SV.ON: raise SystemExit("OFSI_SPAWNVIEW=v5 requis (contrat sv5 verifie au chargement de la tete)")
    if S.SPAWNFEAT != "share" or S.OBS_PROFILE != "v3": raise SystemExit("profil attendu : OFSI_OBS=v3 OFSI_SPAWNFEAT=share (profil d'it2b)")
    compare(a) if a.compare else train(a)
