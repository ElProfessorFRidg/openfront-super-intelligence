import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2.hybrid_agent import fragile, Open5Agent, Guard5Agent, OpenRes5Agent, reserve_orders


def st(mine=100, inc=0, nb=0, allied=False, border=True, retreat=False, spawn=False):
    return {"spawnPhase": spawn, "self": {"id": 1, "troops": mine}, "incomingAttacks": [{"troops": inc, "retreating": retreat}], "players": [{"id": 2, "troops": nb, "border": border, "allied": allied}]}


class E:
    def act(self, *a): return "eleve"


class V:
    def __init__(self): self.t = self; self.asked, self.pending, self.last_boat, self.events, self.n = {}, {}, -1, [], 0
    def act(self, *a): self.n += 1; self.asked[self.n] = 1; self.last_boat = self.n; self.events.append(self.n); return "v5"


def test_fragile():
    assert not fragile(st(), .3, 1.5) and fragile(st(inc=30), .3, 1.5) and not fragile(st(inc=30, retreat=True), .3, 1.5)
    assert fragile(st(nb=150), .3, 1.5) and not fragile(st(nb=150, allied=True), .3, 1.5) and not fragile(st(nb=150, border=False), .3, 1.5)
    assert not fragile(st(nb=999, spawn=True), .3, 1.5) and not fragile({"spawnPhase": False}, .3, 1.5)


def test_open5():
    a = Open5Agent(E(), V(), 2); assert [a.act(None, st(), 0, 0) for _ in range(4)] == ["v5", "v5", "eleve", "eleve"] and a.diag == {"decisions": 4, "v5": 2}


def test_guard5_maintien_et_memoire():
    v = V(); a = Guard5Agent(E(), v, .3, 1.5, 2)
    assert a.act(None, st(), 0, 0) == "eleve" and v.asked == {} and v.last_boat == -1 and v.events == []      # ordres non joues : memoire restauree
    assert a.act(None, st(inc=50), 0, 0) == "v5" and v.asked == {2: 1}
    assert [a.act(None, st(), 0, 0) for _ in range(3)] == ["v5", "v5", "eleve"] and v.last_boat == 4 and v.n == 5
    assert a.diag == {"decisions": 5, "v5": 3, "entrees": 1}


def test_reserve_orders():
    import numpy as np
    from ofsi.rl2 import space as S
    T, po, bo = S.T, S.OFF["players"][0], S.OFF["boat"][0]
    def e(troops=100000, inc=0, D=0): return {"spawnPhase": False, "self": {"id": 1, "troops": troops, "maxTroops": 200000}, "incomingAttacks": [{"troops": inc, "retreating": False}], "players": [{"id": 2, "troops": D}]}
    c = {"boat": [{"ownerTroops": 50000}]}; big = len(S.FRACS) - 1; autre = (T["BUILD_City"], 3, None)
    assert reserve_orders([(T["ATTACK_NEUTRAL"], 0, 0), autre], e(), c, .3) == [(T["ATTACK_NEUTRAL"], 0, 0), autre]                     # tient dans le surplus : identique
    d = {}; r = reserve_orders([(T["ATTACK_NEUTRAL"], 0, big), autre, (T["ATTACK_NEUTRAL"], 0, big)], e(), c, .3, d)                     # surplus = 40 000, partage
    assert len(r) == 2 and r[0][:2] == (T["ATTACK_NEUTRAL"], 0) and isinstance(r[0][2], float) and abs(r[0][2] - .4) < 1e-9 and r[1] == autre and d == {"ordres_troupes": 2, "ecretes": 1, "retires": 1}
    assert reserve_orders([(T["ATTACK_PLAYER"], po, big)], e(D=40000), c, .3) == [] and len(reserve_orders([(T["ATTACK_PLAYER"], po, big)], e(D=30000), c, .3)) == 1      # 1,22 D
    assert reserve_orders([(T["BOAT"], bo, big)], e(), c, .3) == [] and reserve_orders([(T["ATTACK_NEUTRAL"], 0, big)], e(inc=80000), c, .0) == []                          # cible trop forte ; menace 1,3 x
    sp = {**e(), "spawnPhase": True}; assert reserve_orders([(T["SPAWN"], 0, None)], sp, c, .3) == [(T["SPAWN"], 0, None)]


def test_openres5_depart():
    from ofsi.rl2 import space as S
    o = [(S.T["ATTACK_NEUTRAL"], 0, len(S.FRACS) - 1)]
    class N:
        def act(self, *a): return list(o)
    s = {"spawnPhase": False, "self": {"id": 1, "troops": 10, "maxTroops": 100}, "incomingAttacks": [], "players": []}
    a = OpenRes5Agent(N(), N(), 1, .3, 2); assert [a.act(None, s, 0, {}) for _ in range(4)] == [o, o, [], []] and a.diag["retires"] == 2 and a.diag["v5"] == 1
