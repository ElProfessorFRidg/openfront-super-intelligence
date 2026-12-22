import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2.hybrid_agent import fragile, Open5Agent, Guard5Agent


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
