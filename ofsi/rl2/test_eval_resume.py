"""STR-044 : reprise sure des evaluations (manifeste d'identite, lignes tronquees, erreurs, idempotence)."""
import json, tempfile, pathlib, types, os
from ofsi.rl2.eval_resume import load_partial, make_manifest, ResumeRefused

SPECS = [{"_id": f"g{i}", "_seed": f"s{i}", "map": "Europe"} for i in range(4)]


def args(**kw):
    d = dict(agent="teacher5", horizon=1000, seed0=1, maps="Europe", bots="20", difficulties="Medium", games=4); d.update(kw); return types.SimpleNamespace(**d)


def setup(tmp, rows):
    out = pathlib.Path(tmp) / "r.json"; part = pathlib.Path(str(out) + ".partial.jsonl"); meta = pathlib.Path(str(out) + ".partial.meta.json")
    part.write_text("".join(json.dumps(r) + "\n" for r in rows)); return part, meta


def row(i, **kw): return {"spec": SPECS[i], "end": "win", **kw}


def refused(f):
    try: f()
    except ResumeRefused as e: return e.code == 4
    return False


def test_unmanifested_partial_refused_then_adopted():
    with tempfile.TemporaryDirectory() as t:
        part, meta = setup(t, [row(0)]); m = make_manifest(args(), SPECS)
        assert refused(lambda: load_partial(part, meta, m)); assert len(load_partial(part, meta, m, adopt=True)) == 1 and meta.exists()


def test_changed_parameters_refused():
    with tempfile.TemporaryDirectory() as t:
        part, meta = setup(t, [row(0)]); load_partial(part, meta, make_manifest(args(), SPECS), adopt=True)
        for kw in ({"horizon": 2500}, {"agent": "teacher4"}, {"seed0": 2}, {"maps": "Asia"}): assert refused(lambda: load_partial(part, meta, make_manifest(args(**kw), SPECS))), kw
        assert refused(lambda: load_partial(part, meta, make_manifest(args(), SPECS[::-1])))


def test_checkpoint_replaced_at_same_path_refused():
    with tempfile.TemporaryDirectory() as t:
        ck = pathlib.Path(t) / "m.pt"; ck.write_bytes(b"A"); part, meta = setup(t, [row(0)]); load_partial(part, meta, make_manifest(args(agent=str(ck)), SPECS), adopt=True)
        ck.write_bytes(b"B"); assert refused(lambda: load_partial(part, meta, make_manifest(args(agent=str(ck)), SPECS)))


def test_truncated_errors_duplicates_and_idempotence():
    with tempfile.TemporaryDirectory() as t:
        part, meta = setup(t, [row(0), row(1), {"spec": SPECS[2], "error": "boom"}, row(1)]); part.write_text(part.read_text() + '{"spec": {"_id": "g3"')   # derniere ligne tronquee
        m = make_manifest(args(), SPECS); r = load_partial(part, meta, m, adopt=True); ids = sorted(x["spec"]["_id"] for x in r)
        assert ids == ["g0", "g1"], ids                                                  # erreur rejouee, doublon retire, ligne tronquee ignoree
        assert pathlib.Path(str(part).replace(".partial.jsonl", "") + ".errors.jsonl").exists()
        assert sorted(x["spec"]["_id"] for x in load_partial(part, meta, m)) == ids      # idempotent


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
