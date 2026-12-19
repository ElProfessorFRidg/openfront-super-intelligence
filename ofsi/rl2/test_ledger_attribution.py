"""STR-035 : un effet observe n'est attribue qu'a un seul ordre."""
from ofsi.rl2.action_ledger import Ledger


def st(att=0, boats=0, gold=1000, troops=1000, cities=0):
    return {"self": {"gold": gold, "troops": troops, "tiles": 10, "units": {"Transport": boats, "City": cities}}, "outgoingAttacks": [{"id": i, "retreating": False} for i in range(att)], "units": [], "players": []}


def mk(name, **kw): return {"i": 1, "name": name, "before": st(), "costs": {"City": 100}, "it": {}, "acc": None, "eff": None, "ptr": 0, **kw}


def run(pend, b, a):
    L = Ledger(); L.i = 1; L.pending = pend; L.credit = L._credits(b, a)
    out = [L._accepted(p, a) for p in pend]; return out


def test_two_attack_orders_one_effect():
    assert run([mk("ATTACK_NEUTRAL"), mk("ATTACK_PLAYER")], st(att=0), st(att=1)) == [True, False]


def test_troop_drop_alone_is_not_acceptance():
    assert run([mk("ATTACK_PLAYER")], st(), st(troops=500)) == [False]


def test_two_boats_one_transport():
    assert run([mk("BOAT"), mk("BOAT")], st(), st(boats=1)) == [True, False]


def test_two_purchases_one_debit():
    assert run([mk("BUILD_City"), mk("BUILD_City")], st(), st(gold=900)) == [True, False]


def test_two_purchases_two_units():
    assert run([mk("BUILD_City"), mk("BUILD_City")], st(), st(cities=2)) == [True, True]


def test_purchase_with_unit_consumes_its_debit():
    # un achat confirme par l'unite (debit 100) ; un 2e achat sans unite ne doit pas etre valide par le meme debit
    assert run([mk("BUILD_City"), mk("BUILD_City")], st(), st(gold=900, cities=1)) == [True, False]


def test_two_nukes_one_unit():
    a = st(gold=1000); a["units"] = [{"type": "Atom Bomb", "id": 1}]
    assert run([mk("NUKE_Atom Bomb", costs={"Atom Bomb": 0}), mk("NUKE_Atom Bomb", costs={"Atom Bomb": 0})], st(), a) == [True, False]


def test_preexisting_nuke_not_credit():
    b = st(); b["units"] = [{"type": "Atom Bomb", "id": 1}]; a = st(); a["units"] = [{"type": "Atom Bomb", "id": 1}]
    assert run([mk("NUKE_Atom Bomb", costs={"Atom Bomb": 0})], b, a) == [False]


def test_donation_not_double_with_purchase():
    assert run([mk("BUILD_City"), mk("DONATE_GOLD")], st(), st(gold=900, cities=1)) == [True, False]


def test_cancel_boat_credit():
    assert run([mk("CANCEL_BOAT"), mk("CANCEL_BOAT")], st(boats=1), st(boats=0)) == [True, False]


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
