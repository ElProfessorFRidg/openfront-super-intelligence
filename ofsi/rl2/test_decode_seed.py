"""STR-079 : graine de decodage = f(graine moteur) ; unique entre blocs 75M/76M/77M, identique entre bras, change si seule la graine moteur change, modes legacy."""
import os, sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2.eval_big import specs, decode_seed
A = "Europe,NorthAmerica,Asia".split(","); kw = dict(maps=A, bots=[20, 100], diffs=["Medium"], games=18)
os.environ.pop("OFSI_DECODE_SEED", None)
b = {s0: [decode_seed(x) for x in specs(seed0=s0, **kw)] for s0 in (75000000, 76000000, 77000000)}
allv = [v for l in b.values() for v in l]
assert len(allv) == 324 and len(set(allv)) == 324, "graines effectives uniques entre les 3 blocs"
assert b[75000000] == [decode_seed(x) for x in specs(seed0=75000000, **kw)], "identique entre bras / relances"
sp = specs(seed0=75000000, **kw)[0]; sp2 = dict(sp, _seed="bg75000999"); assert decode_seed(sp) != decode_seed(sp2), "change si seule la graine moteur change"
assert decode_seed(dict(sp, _id=999)) == decode_seed(sp), "independante de l'identifiant de partie"
os.environ["OFSI_DECODE_SEED"] = "0"; assert decode_seed(sp) == 0
os.environ["OFSI_DECODE_SEED"] = "game"; assert decode_seed(sp) == sp["_id"]
print("test_decode_seed : OK (324 graines uniques sur 3 blocs)")
