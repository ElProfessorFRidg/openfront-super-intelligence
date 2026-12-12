"""Enregistrement d'une trajectoire exploitable pour l'apprentissage (option, DESACTIVEE par defaut).
Format de shards IDENTIQUE a ofsi/rl2/collect_v2.py (observations compactees par `pack`, actions, recompenses de vecenv2, retours actualises gamma=0,997, victoire, fin d'episode) :
`ofsi.rl2.pretrain.Data("data/live/<run>/shard_*.npz")` les relit tels quels. Cles SUPPLEMENTAIRES (ignorees par Data) : logp, value, entropy (politique), has_logp.
Deux zones strictement separees :
  data/live/<run_id>/       role "train" : donnees d'apprentissage
  data/live_eval/<run_id>/  role "eval"  : evaluation ; JAMAIS lue par les scripts d'entrainement ; l'ecriture dans data/live/ est REFUSEE (PermissionError)."""
import os, json, time, zlib, hashlib, pathlib
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
LIVE, LIVE_EVAL = ROOT / "data" / "live", ROOT / "data" / "live_eval"
GAMMA = 0.997                                       # identique a collect_v2 (retour actualise)
KINDS = {"on_policy": "EN POLITIQUE : actions ECHANTILLONNEES par le checkpoint ; logp = log-probabilite sous la politique de comportement (valide pour un ratio PPO).",
         "off_policy_greedy": "HORS POLITIQUE : actions gloutonnes (argmax) du checkpoint ; logp n'est PAS la probabilite de comportement.",
         "off_policy_teacher": "HORS POLITIQUE : actions d'un agent script (professeur / aleatoire) ; aucune log-probabilite de politique neuronale (logp = NaN, has_logp = 0)."}


def _inside(p, base):
    try: pathlib.Path(p).resolve().relative_to(pathlib.Path(base).resolve()); return True
    except ValueError: return False


def guard(role, out_dir):
    """Refus ferme des melanges de zones : eval -> jamais data/live/ ; train -> jamais data/live_eval/ ; chaque role n'ecrit que dans SA zone."""
    if role not in ("train", "eval"): raise PermissionError(f"role inconnu : {role!r}")
    if role == "eval" and _inside(out_dir, LIVE): raise PermissionError(f"MODE EVALUATION : ecriture dans data/live/ interdite ({out_dir})")
    if role == "train" and _inside(out_dir, LIVE_EVAL): raise PermissionError(f"MODE ENTRAINEMENT : ecriture dans data/live_eval/ interdite ({out_dir})")
    zone = LIVE if role == "train" else LIVE_EVAL
    if not _inside(out_dir, zone): raise PermissionError(f"le role {role!r} n'ecrit que sous {zone} (recu : {out_dir})")
    return pathlib.Path(out_dir)


def ep_id(run_id): return int(zlib.crc32(run_id.encode()) & 0x3fffffff)       # identifiant d'episode UNIQUE entre runs (Data decoupe train/val par episode)


class Recorder:
    def __init__(self, role, run_id, trajectory_type, manifest_extra, root=None):
        from ofsi.rl2.collect_v2 import pack
        from ofsi.rl2 import space as S
        if trajectory_type not in KINDS: raise ValueError(trajectory_type)
        zone = LIVE if role == "train" else LIVE_EVAL
        self.dir = guard(role, (pathlib.Path(root) if root else zone) / run_id)
        self.dir.mkdir(parents=True, exist_ok=True)
        if role == "eval": (LIVE_EVAL / "NE_PAS_ENTRAINER.txt").write_text("Evaluation uniquement : les scripts d'entrainement ne doivent JAMAIS lire ce dossier.\n", encoding="utf-8") if _inside(self.dir, LIVE_EVAL) else None
        self.pack, self.S, self.role, self.run_id, self.type = pack, S, role, run_id, trajectory_type
        self.ep = ep_id(run_id); self.rows = []; self.extra = manifest_extra; self.t0 = time.time(); self.finalized = False
        self.manifest_path = self.dir / "manifest.json"; self._write_manifest({"status": "en_cours"})

    def _base(self):
        S = self.S
        return {"role": self.role, "trajectory_type": self.type, "trajectory_type_explication": KINDS[self.type], "usable_for_ppo_ratio": self.type == "on_policy",
                "run_id": self.run_id, "episode_id": self.ep, "format": "ofsi.rl2.collect_v2 shards (lisibles par ofsi.rl2.pretrain.Data) + cles supplementaires logp/value/entropy/has_logp",
                "obs_profile": S.OBS_PROFILE, "n_players": S.N_PLAYERS, "s_dim": S.S_DIM, "agg": bool(S.AGG), "env_OFSI_OBS": os.environ.get("OFSI_OBS"), "m_sub": S.M_SUB, "n_types": S.NT, "nb": S.NB,
                "gamma": GAMMA, "created": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.t0)), **self.extra}

    def _write_manifest(self, upd):
        m = {**self._base(), **upd}; tmp = self.manifest_path.with_suffix(".tmp"); tmp.write_text(json.dumps(m, indent=1, ensure_ascii=False, default=str), encoding="utf-8"); os.replace(tmp, self.manifest_path)

    def add(self, obs, types, ptrs, params, reward, logp=None, value=None, entropy=None):
        S = self.S; d = self.pack(obs)
        d.update(types=np.asarray(types, np.int64)[:S.M_SUB], ptrs=np.asarray(ptrs, np.int64)[:S.M_SUB], params=np.asarray(params, np.int64)[:S.M_SUB], reward=np.float32(reward),
                 logp=np.float32(np.nan if logp is None else logp), value=np.float32(np.nan if value is None else value), entropy=np.float32(np.nan if entropy is None else entropy), has_logp=np.int8(logp is not None))
        self.rows.append(d)

    def finalize(self, end, win, info):
        """Ecrit le shard (retours actualises calcules sur l'episode complet) puis le manifeste. `end` : win | loss_winner_other | dead | timeout | stopped | engine_error | spawn_failed."""
        if self.finalized: return
        self.finalized = True; n = len(self.rows); shard = None
        if n:
            ret = 0.0; rets = []
            for x in reversed(self.rows): ret = float(x["reward"]) + GAMMA * ret; rets.append(ret)
            rets.reverse(); buf = {}
            for j, x in enumerate(self.rows):
                for k, v in x.items(): buf.setdefault(k, []).append(v)
                buf.setdefault("ret", []).append(np.float32(rets[j])); buf.setdefault("ep", []).append(np.int32(self.ep)); buf.setdefault("step", []).append(np.int32(j))
                buf.setdefault("win", []).append(np.int8(win)); buf.setdefault("last", []).append(np.int8(j == n - 1))
            guard(self.role, self.dir); shard = "shard_0_0000.npz"
            np.savez_compressed(self.dir / shard, **{k: np.stack(v) for k, v in buf.items()})
        self._write_manifest({"status": "termine", "n_decisions": n, "shards": [shard] if shard else [], "truncated": end in ("stopped", "engine_error"),
                              "result": {"end": end, "win": bool(win), **info}, "seconds": round(time.time() - self.t0, 1)})
