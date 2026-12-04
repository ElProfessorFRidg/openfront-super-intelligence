"""Mises a jour distantes (canaux stable / beta / canary). Source : un dossier HTTPS (release privee, coordinateur autorise, miroir local file://) contenant
`<canal>.json` (INDEX SIGNE Ed25519) + le manifeste signe et le paquet de chaque version. Le serveur ne peut ni executer de commande ni imposer un telechargement arbitraire :
tout est verifie localement (signature, plateforme, protocole, taille, SHA-256) puis installe par updater.update (A/B, auto-test, rollback).
Index : {product, channel, sequence, issued, expires, version, manifest, package, rollout:{percent,salt}, halt, revoked[], min_version, urgent, notes}.
Anti-rejeu : `sequence` doit etre strictement croissante par canal, `expires` non depasse. Rollout progressif : bucket stable = SHA-256(machine_id|salt) % 100 < percent."""
import hashlib, json, os, pathlib, time, uuid
from distributed.common import bundle as B
from distributed.exe import core, transfer, updater

CHANNELS = ("stable", "beta", "canary")
STATE = "update-state.json"


def machine_id(home):
    f = home.supervisor_dir / "machine.json"; d = core.read_json(f, {}) or {}
    if not d.get("id"):
        st = core.read_json(home.data / "state.json", {}) or {}
        d = {"id": st.get("worker_id") or uuid.uuid4().hex}; home.ensure(); core.write_json_atomic(f, d)
    return d["id"]


def bucket(mid, salt=""): return int(hashlib.sha256(f"{mid}|{salt}".encode()).hexdigest()[:8], 16) % 100


def _state(home): return core.read_json(home.supervisor_dir / STATE, {}) or {}


def _join(base, name): return base.rstrip("/") + "/" + name


def fetch_index(home, base, channel, public_key, cfg=None, now=None, current=None):
    """Telecharge et valide l'index. Retourne la decision {'action': 'update'|'none'|'blocked', 'reason', 'index'...}. N'ecrit `sequence` qu'apres validation complete."""
    cfg = cfg or {}; now = now or time.time(); current = current or updater.read_pointer(home).get("current") or core.EXE_VERSION
    if channel not in CHANNELS: raise updater.UpdateError("UPD_MANIFEST", f"canal inconnu : {channel}")
    if channel == "canary" and cfg.get("update_channel") != "canary": return {"action": "blocked", "reason": "canary : opt-in volontaire requis (update_channel=canary dans worker.json)"}
    tmp = home.supervisor_dir / "dl"; home.ensure()
    try: p = transfer.download(_join(base, channel + ".json"), tmp / f"{channel}.json", proxy=cfg.get("proxy", ""), cafile=cfg.get("cafile"), timeout=30, retries=3)["path"]
    except transfer.TransferError as e: return {"action": "blocked", "reason": f"index inaccessible : {e}", "code": e.code}
    idx = json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    if not public_key: raise updater.UpdateError("UPD_NO_KEY", "aucune cle publique de confiance : mises a jour refusees")
    if not B.verify_manifest(idx, public_key): raise updater.UpdateError("UPD_SIGNATURE", "signature de l'index invalide")
    if idx.get("product") != updater.PRODUCT or idx.get("channel") != channel: raise updater.UpdateError("UPD_MANIFEST", "index d'un autre produit ou canal")
    if idx.get("expires", 0) < now: raise updater.UpdateError("UPD_EXPIRED", "index expire (rejeu d'un ancien index ?)")
    st = _state(home); last = st.get("sequence", {}).get(channel, -1)
    if idx.get("sequence", -1) < last: raise updater.UpdateError("UPD_REPLAY", f"sequence {idx.get('sequence')} < {last} deja vue : index rejoue")
    seq = {**st.get("sequence", {}), channel: idx["sequence"]}; core.write_json_atomic(home.supervisor_dir / STATE, {**st, "sequence": seq, "checked": core.now_iso()})
    v = idx["version"]
    if idx.get("halt"): return {"action": "none", "reason": "deploiement suspendu par l'operateur (halt)", "index": idx}
    if v in (idx.get("revoked") or []): return {"action": "none", "reason": f"version {v} revoquee", "index": idx}
    if v in updater.failed_versions(home): return {"action": "none", "reason": f"version {v} deja echouee sur cette machine (disjoncteur local) ; attendre une version corrigee", "index": idx}
    if cfg.get("update_pin") and cfg["update_pin"] != v: return {"action": "none", "reason": f"version epinglee localement ({cfg['update_pin']})", "index": idx}
    if cfg.get("update_defer_until") and now < float(cfg["update_defer_until"]) and not idx.get("urgent"): return {"action": "none", "reason": "mise a jour reportee localement", "index": idx}
    if updater.vkey(v) <= updater.vkey(current): return {"action": "none", "reason": f"deja a jour ({current})", "index": idx}
    r = idx.get("rollout") or {}
    if r.get("percent", 100) < 100 and not idx.get("urgent") and bucket(machine_id(home), r.get("salt", v)) >= r["percent"]:
        return {"action": "none", "reason": f"hors du deploiement progressif ({r['percent']} %)", "index": idx}
    return {"action": "update", "version": v, "urgent": bool(idx.get("urgent")), "notes": idx.get("notes", ""), "index": idx}


def apply(home, base, channel, public_key, cfg=None, drain=True, dry_run=False, now=None, first_install=False):
    cfg = cfg or {}; d = fetch_index(home, base, channel, public_key, cfg, now, current="0.0.0" if first_install else None)
    if d["action"] != "update": return {"ok": True, **{k: v for k, v in d.items() if k != "index"}}
    idx = d["index"]; tmp = home.supervisor_dir / "dl"; kw = dict(proxy=cfg.get("proxy", ""), cafile=cfg.get("cafile"), limit_bps=int(cfg.get("update_limit_kbps", 0)) * 1024 // 8)
    mp = transfer.download(_join(base, idx["manifest"]), tmp / f"manifest-{idx['version']}.json", **kw)["path"]
    manifest = json.loads(pathlib.Path(mp).read_text(encoding="utf-8"))
    if manifest.get("version") != idx["version"]: raise updater.UpdateError("UPD_MANIFEST", "le manifeste ne correspond pas a l'index")
    if dry_run: return {"ok": True, "dry_run": True, "action": "update", "version": idx["version"], "package": idx["package"]}
    pk = transfer.download(_join(base, idx["package"]), tmp / f"pkg-{idx['version']}.zip", sha256=manifest.get("package_sha256"), size=idx.get("size"), **kw)["path"]
    try: r = updater.update(home, mp, pk, public_key, drain=drain, current_version="0.0.0" if first_install else None)
    except updater.UpdateError as e:
        if e.code in ("UPD_SELFTEST", "UPD_HEALTH"): updater._record_failure(home, idx["version"], str(e))        # disjoncteur : pas de nouvelle tentative automatique de cette version
        raise
    for f in (mp, pk): pathlib.Path(f).unlink(missing_ok=True)
    return {**r, "channel": channel, "urgent": d["urgent"]}
