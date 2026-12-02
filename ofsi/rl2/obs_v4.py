"""Profil d'observation v4 (OPT-IN, OFSI_OBS=v4) : demarrage depuis un checkpoint v3 et resume du suivi des transports.

DEMARRAGE A CHAUD (v3 -> v4) : toutes les couches v3 sont copiees telles quelles ; les modules ajoutes (conv_x, conv_reg, conv_loc, e_nav, slots, kind4) sont neufs.
  * conv_x (canaux V1 supplementaires) et les colonnes BOATX de la 1re couche de bank_emb[boat] sont mis a ZERO -> ouvrir g1x / boatx ne change pas la sortie ;
  * les jetons regionaux, locaux et navals sont FERMES (v4_gate = 0 : absents du transformeur) -> sortie identique a v3 tant qu'ils restent fermes.
  Identite verifiee par ofsi/rl2/test_obs_v4.py (logits au bit pres, memes observations v3).
Usage :
  OFSI_OBS=v4 OFSI_FRACS=fine python ofsi/rl2/obs_v4.py warm --src runs/X/ckpt_latest.pt --out runs/Y/ckpt_latest.pt [--open reg,loc,naval]
  python ofsi/rl2/obs_v4.py naval <eval_big.json>          (resume du suivi des transports des parties)"""
import sys, pathlib, json, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import torch
from ofsi.rl2 import space as S

V3_KEYS_DEFAULT_OPEN = ("g1x", "boatx")     # ouvrables sans changer la sortie (poids neufs a zero)


def warm_start(payload, open_views=V3_KEYS_DEFAULT_OPEN):
    """Checkpoint v3 (payload torch : model + arch) -> PolicyV2 v4 FONCTIONNELLEMENT IDENTIQUE (vues neuves fermees ou a poids nuls). Exige OFSI_OBS=v4."""
    assert S.V4, "lancer avec OFSI_OBS=v4"
    from ofsi.rl2 import ckpt as C
    from ofsi.rl2.model import PolicyV2, v4_arch, V4_VIEWS
    a3 = dict(payload.get("arch") or C.arch_from_state(payload["model"]))
    assert a3.get("obs") != "v4", "le checkpoint source est deja v4"
    assert a3.get("n_players") == S.N_PLAYERS and bool(a3.get("agg")) == bool(S.AGG), f"source n_players={a3.get('n_players')} agg={a3.get('agg')} : seul un checkpoint v3 (64 joueurs + agregat) peut demarrer un v4"
    m = PolicyV2(**a3, **v4_arch())
    res = m.load_state_dict(payload["model"], strict=False)
    new = ("conv_x.", "conv_reg.", "conv_loc.", "slot_reg.", "slot_loc.", "slot_nav.", "e_nav.", "kind4.", "v4_gate")
    assert not res.unexpected_keys, f"cles inattendues : {res.unexpected_keys[:5]}"
    assert all(k.startswith(new) for k in res.missing_keys), f"cles v3 manquantes : {[k for k in res.missing_keys if not k.startswith(new)][:5]}"
    with torch.no_grad():
        m.conv_x.weight.zero_()
        ib = [n for n, _ in S.DOM].index("boat"); m.bank_emb[ib][0].weight[:, S.BOATX_OFF:S.BOATX_OFF + S.BOATX] = 0.0      # colonnes toujours nulles en v3 : sortie inchangee
        m.v4_gate.zero_()
        for k in open_views: m.v4_gate[V4_VIEWS.index(k)] = 1.0
    return m


def naval_summary(log, max_records=200):
    """Resume additif du suivi des transports (Session.naval_log) pour une partie : issues, issues selon le danger au depart, ecart avec les compteurs du moteur."""
    if not log: return None
    done = log.get("done") or []; started = log.get("started") or []; c = collections.Counter(d["issue"] for d in done)
    danger = lambda d: (d.get("hostile_ws_depart", 0) + d.get("hostile_ws_cible", 0)) > 0
    by = {k: collections.Counter(d["issue"] for d in done if danger(d) == k) for k in (True, False)}
    et = log.get("engine_trans")
    return {"schema": 1, "vus": len(started), "termines": len(done), "actifs_fin": log.get("active", 0), "issues": dict(c),
            "issues_danger": dict(by[True]), "issues_sans_danger": dict(by[False]), "departs_danger": sum(1 for d in started if (d.get("hostile_ws_depart", 0) + d.get("hostile_ws_cible", 0)) > 0),
            "moteur_trans": ({"envoyes": et[0], "arrives_ou_retours": et[1] if len(et) > 1 else 0, "captures": et[2] if len(et) > 2 else 0, "detruits_par_moi": et[3] if len(et) > 3 else 0, "perdus": et[4] if len(et) > 4 else 0} if et else None),
            "non_vus_estimes": (et[0] - len(started)) if et else None, "appels": log.get("calls", 0), "transports": done[:max_records]}


def _main():
    import argparse
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    w = sp.add_parser("warm"); w.add_argument("--src", required=True); w.add_argument("--out", required=True); w.add_argument("--open", default=",".join(V3_KEYS_DEFAULT_OPEN))
    n = sp.add_parser("naval"); n.add_argument("files", nargs="+")
    a = ap.parse_args()
    if a.cmd == "warm":
        from ofsi.rl2 import ckpt as C
        pl = C.load(a.src, "cpu"); m = warm_start(pl, tuple(x for x in a.open.split(",") if x))
        C.save(a.out, {"model": m.state_dict(), "arch": m.arch, "update": 0, "env_steps": 0, "warm_start": {"src": a.src, "src_sha256": C.sha(a.src), "open": a.open}}, keep=0)
        print(json.dumps({"out": a.out, "arch": m.arch, "gate": m.v4_open()}))
    else:
        for f in a.files:
            d = json.load(open(f)); tot = collections.Counter(); n_ = 0
            for p in d.get("parties", []):
                s = p.get("naval_transports")
                if s: n_ += 1; tot.update(s["issues"])
            print(f, "parties suivies", n_, dict(tot))


if __name__ == "__main__":
    _main()
