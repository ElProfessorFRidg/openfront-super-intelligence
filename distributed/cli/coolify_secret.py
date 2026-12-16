"""Lit UNE variable de l'application du coordinateur dans Coolify (le jeton Coolify est injecte par le proxy de la session Claude Cloud) et
l'ecrit sur la sortie standard, POUR CAPTURE UNIQUEMENT :  export OFSI_COORD_TOKEN="$(python3 distributed/cli/coolify_secret.py OFSI_ADMIN_TOKEN)"
Ne jamais afficher ni journaliser la valeur. Coolify reste l'unique endroit ou les secrets du coordinateur sont stockes."""
import json, os, sys, urllib.request
URL = os.environ.get("OFSI_COOLIFY_MCP", "https://coolify.57.128.183.60.sslip.io/mcp"); APP = os.environ.get("OFSI_COOLIFY_APP", "j8w8ldsdm0wz0yx9bc2zi86m")
req = urllib.request.Request(URL, method="POST", headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"},
                             data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_env_values", "arguments": {"action": "list", "resource": "application", "uuid": APP}}}).encode())
body = urllib.request.urlopen(req, timeout=60).read().decode()
if "data:" in body and not body.lstrip().startswith("{"): body = "\n".join(l[5:] for l in body.splitlines() if l.startswith("data:"))
txt = "".join(c.get("text", "") for c in json.loads(body)["result"]["content"]); d = json.loads(txt)["data"]
rows = d if isinstance(d, list) else d.get("variables", d.get("envs", []))
v = [r["value"] for r in rows if r.get("key") == sys.argv[1] and not r.get("is_preview")] or [r["value"] for r in rows if r.get("key") == sys.argv[1]]
if not v: sys.exit(f"variable {sys.argv[1]} introuvable")
sys.stdout.write(v[0])
