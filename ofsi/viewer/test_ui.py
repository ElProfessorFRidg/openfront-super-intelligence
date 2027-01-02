"""Lance le superviseur puis ofsi/viewer/test_ui.js (Playwright/Chromium). Usage : python -m ofsi.viewer.test_ui [functional|perf] [carte] [bots]"""
import sys, os, subprocess, shutil
from ofsi.viewer import testlib as T


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "functional"; rest = sys.argv[2:]
    srv = T.Proc("ofsi.viewer.server", args=("--no-browser",))
    node = shutil.which("node22") or "/opt/node22/bin/node"
    try:
        env = {**os.environ, "NODE_PATH": os.environ.get("NODE_PATH", "/opt/node22/lib/node_modules")}
        r = subprocess.run([node, str(T.ROOT / "ofsi/viewer/test_ui.js"), str(srv.port), mode, *rest], cwd=str(T.ROOT), env=env)
    finally: srv.stop()
    sys.exit(r.returncode)


if __name__ == "__main__": main()
