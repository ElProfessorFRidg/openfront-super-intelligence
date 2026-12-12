"""STR-065 : le processus de visualisation n'herite jamais de la voie « view ». PYTHONPATH=. python ofsi/viewer/test_viewer_fast.py"""
from ofsi.viewer.server import viewer_fast as f
assert "view" not in f(None).split(",") and "boat" in f(None).split(",")
assert "view" not in f("1").split(",") and "view" not in f("all").split(",")
assert f("0") == "0" and f("") == ""
assert f("view,boat") == "boat" and f("view") == "0" and f("border,view") == "border"
print("PASS viewer_fast (STR-065)")
