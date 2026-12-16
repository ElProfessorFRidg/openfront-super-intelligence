#!/usr/bin/env python3
"""Regenerate widget/status.json (read by the iPhone widget "OpenFront IA").

Run by .github/workflows/widget-status.yml every hour. Standard library only.
It reads the most recently active branch (or WIDGET_BRANCH if set):
- the newest reports/*_telemetrie/ETAT.md  -> "live" path, state, current run
- docs/JOURNAL.md                          -> phase, latest activity, next steps
- the newest reports/*/verdict.json        -> wins per cell, reference, maps, open issues
Fields it cannot find are kept from the previous status.json.
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "status.json")
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # git runs from the repo root


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def show(ref, path):
    r = subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def ctime(ref, path=None):
    out = git("log", "-1", "--format=%ct", ref, *(["--", path] if path else [])).strip()
    return int(out) if out.isdigit() else 0


def cut(s, n):
    s = re.sub(r"\s+", " ", s.replace("`", "").replace("**", "")).strip(" .;:—-")
    if len(s) <= n:
        return s
    s = s[: n + 1].rsplit(" ", 1)[0].rstrip(" ,;:(—-'")
    while re.search(r"\s(dans|de|du|des|la|le|les|et|à|en|sur|avec|pour|d'|l')$", s):
        s = s.rsplit(" ", 1)[0].rstrip(" ,;:(—-'")
    return s


def num(path):
    m = re.search(r"(\d+)", path.split("/")[1])
    return int(m.group(1)) if m else -1


def abbr(name):
    caps = re.findall(r"[A-Z]", name)
    return "".join(caps) if len(caps) >= 2 else name[:3]


def pick_branch():
    if os.environ.get("WIDGET_BRANCH"):
        return "origin/" + os.environ["WIDGET_BRANCH"]
    refs = git("for-each-ref", "--sort=-committerdate", "--format=%(refname:short)", "refs/remotes/origin").split()
    for ref in refs:
        if ref in ("origin", "origin/HEAD", "origin/main"):
            continue
        if re.search(r"_telemetrie/ETAT\.md$", git("ls-tree", "-r", "--name-only", ref, "reports"), re.M):
            return ref
    return "origin/main"


def main():
    try:
        prev = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        prev = {}
    ref = pick_branch()
    branch = ref.split("/", 1)[1]
    files = git("ls-tree", "-r", "--name-only", ref).splitlines()
    st = dict(prev)
    st["at"] = datetime.fromtimestamp(ctime(ref) or 0, timezone.utc).isoformat()
    st["run"] = None
    st["hist"] = []

    # live telemetry: the newest telemetry file of any experiment, whatever its format
    # (reports/eX_telemetrie/ETAT.md for the E runs, reports/<exp>/telemetrie.md for D1 and later)
    st.pop("live", None)  # the widget now reads everything from this file
    st.pop("step", None)
    teles = [f for f in files if re.match(r"reports/[^/]+(_telemetrie/ETAT|/telemetrie)\.md$", f)]
    exp, errs, tele_now = None, 0, None
    if teles:
        live = max(teles, key=lambda f: ctime(ref, f))
        txt = show(ref, live) or ""
        t_live = ctime(ref, live)
        st["at"] = datetime.fromtimestamp(t_live, timezone.utc).isoformat()
        fresh = datetime.now(timezone.utc).timestamp() - t_live < 3 * 3600
        folder = live.split("/")[1]
        exp = (re.search(r"Télémétrie (\w+)", txt) or [None, None])[1] or folder.split("_")[0].upper()
        if "Pipeline actif" in txt:
            # E-run format: one row per arm with valid / planned games
            actif = "Pipeline actif : **oui**" in txt
            st["state"] = "run" if actif and fresh else "idle"
            rows = re.findall(r"^\|\s*([\w-]+)\s*\|\s*(\d+)\s*/\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(oui|non)\s*\|", txt, re.M)
            errs = sum(int(r[3]) for r in rows)
            cur = next((r for r in rows if r[5] == "non"), rows[-1] if rows else None)
            if cur:
                rate = float((re.search(r"Débit[^:\n]*:\s*([\d.]+)", txt) or [0, 0])[1] or 0)
                st["run"] = {"name": f"{exp} {cur[0]}"[:20], "done": int(cur[1]), "total": int(cur[2]), "rate": round(rate), "unit": "parties", "per": "/h"}
                tele_now = f"{exp} : {sum(r[5] == 'oui' for r in rows)}/{len(rows)} bras finis"
                st["step"] = cut(f"{exp} · {cur[0]}", 32)
        else:
            # generic format: a markdown table, one row per check, the newest last
            lines = [l for l in txt.splitlines() if l.startswith("|") and not re.match(r"^\|\s*-", l)]
            head = [c.strip() for c in lines[0].strip("|").split("|")] if lines else []
            rows = [[c.strip() for c in l.strip("|").split("|")] for l in lines[1:] if re.match(r"^\|\s*\d{4}-", l)]
            st["state"] = "run" if fresh else "idle"
            if rows and head:
                last = rows[-1]
                stage = re.split(r"\s*[(;]", last[1])[0].strip() if len(last) > 1 else ""
                st["step"] = cut(f"{exp} · {stage}", 32)
                nums = [f"{h} {v}" for h, v in zip(head[2:], last[2:]) if v.isdigit() and v != "0" and "erreur" not in h.lower()]
                errs = sum(int(v) for h, v in zip(head, last) if "erreur" in h.lower() and v.isdigit())
                tele_now = f"{exp} : {stage}" + (" · " + " · ".join(nums[:2]) if nums else "")
                # evaluation arms: "lignes eval it4", "lignes eval it3"... counts only, never outcomes
                # one arm per name; extra columns of the same arm (e.g. "lignes eval it4 PC" for another machine) are added up
                cols = {}
                for i, h in enumerate(head):
                    m = re.match(r"lignes eval (\S+)", h, re.I)
                    if m: cols.setdefault(m[1], []).append(i)
                arms = [(tuple(ix), a) for a, ix in cols.items()]
                prereg = show(ref, f"docs/PREREGISTRATION_{exp}.md") or ""
                tot = re.search(r"([\d  ]+)\s*paires", prereg)
                total = int(re.sub(r"\D", "", tot[1])) if tot and re.sub(r"\D", "", tot[1]) else 1080
                vals = lambda r, ix: sum(int(r[i]) for i in ix if i < len(r) and r[i].isdigit())
                cur = next(((i, a) for i, a in arms if vals(last, i) < total), None)
                if cur and vals(last, cur[0]) > 0:
                    i, a = cur
                    rate = 0
                    if len(rows) > 1:
                        try:
                            t1 = datetime.strptime(rows[-1][0], "%Y-%m-%d %H:%M")
                            t0 = datetime.strptime(rows[-2][0], "%Y-%m-%d %H:%M")
                            h = (t1 - t0).total_seconds() / 3600
                            rate = round((vals(last, i) - vals(rows[-2], i)) / h) if h > 0 else 0
                        except ValueError:
                            pass
                    k = arms.index(cur) + 1
                    st["run"] = {"name": f"{exp} éval {a}", "done": vals(last, i), "total": total, "rate": max(rate, 0), "unit": "parties", "per": "/h"}
                    if rate > 0:
                        # expected end, at the current rate: this arm, then all arms (the verdict follows)
                        t_last = datetime.strptime(last[0], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp()
                        left_arm = total - vals(last, i)
                        left_all = sum(max(total - vals(last, j), 0) for j, _ in arms)
                        st["run"]["eta"] = int((t_last + left_arm / rate * 3600) * 1000)
                        st["run"]["end"] = int((t_last + left_all / rate * 3600) * 1000)
                    st["step"] = cut(f"{exp} · éval {a} ({k}/{len(arms)})", 32)

    # journal
    journal = show(ref, "docs/JOURNAL.md") or ""
    heads = [h.split(" — ", 1)[-1] for h in re.findall(r"^#{2,3} (.+)$", journal, re.M)]
    if heads:
        st["now"] = cut(heads[-1], 60)
        pre = [h for h in heads if exp and re.match(rf"{exp}\b.*pré-enregistr", h)]
        if pre:
            topic = re.sub(r"\([^)]*\)", "", pre[-1].split(":", 1)[-1])
            st["phase"] = cut(f"{exp} : {topic}", 48)
        else:
            st["phase"] = cut(heads[-1], 48)
    if tele_now:
        st["now"] = cut(tele_now, 60)
    nxt =re.findall(r"(?:Prochaine étape|Suite)[^:\n]*:\s*([^\n]+)", journal)
    if nxt:
        txt = re.sub(r"\([^)]*\)", "", nxt[-1])
        parts = re.split(r",?\s+puis\s+|\s*;\s*|\.\s+|\s+et\s+(?=lancer)", txt)
        items = [cut(p, 60) for p in parts if len(p.strip()) > 3]
        st["next"] = [i[0].upper() + i[1:] for i in items if i][:3]

    # newest verdict with per-cell results
    errors = []
    verdicts = [f for f in files if re.match(r"reports/[^/]+/verdict[^/]*\.json$", f)]
    for vf in sorted(verdicts, key=lambda f: (ctime(ref, f), num(f)), reverse=True):
        try:
            v = json.loads(show(ref, vf) or "{}")
        except ValueError:
            continue
        cells = (v.get("descriptif") or {}).get("cellules") or {}
        cells = {k: c for k, c in cells.items() if isinstance(c, dict) and "victoires_bras" in c and c.get("n")}
        if not cells:
            continue
        several = len({k.rsplit("-", 1)[0] for k in cells}) > 1

        def lab(k):
            if not re.search(r"-\d+$", k):
                return k
            m, b = k.rsplit("-", 1)
            return f"{abbr(m)} {b}" if several else f"{b} bots"
        st["src"] = vf.split("/")[1].split("_")[0].upper()[:4]
        st["wins"] = [{"d": lab(k)[:10], "w": c["victoires_bras"], "n": c["n"]} for k, c in cells.items()][:4]
        st["ref"] = [{"d": lab(k)[:10], "w": c.get("victoires_temoin", 0), "n": c["n"]} for k, c in cells.items()][:4]
        maps = {}
        for k, c in cells.items():
            m = maps.setdefault(k.rsplit("-", 1)[0], [0, 0])
            m[0] += c["victoires_bras"]
            m[1] += c["n"]
        st["maps"] = [{"m": m[:18], "w": w, "n": n} for m, (w, n) in sorted(maps.items(), key=lambda x: -x[1][0] / x[1][1])][:3]
        for name, s in (v.get("secondaires") or {}).items():
            if isinstance(s, dict) and s.get("rejet_holm") and (s.get("diff_pts") or 0) < 0:
                errors.append({"t": cut(f"{name.split('_')[0].capitalize()} en baisse : {str(s['diff_pts']).replace('.', ',')} pt ({vf.split('/')[1].upper()})", 60), "open": True})
        break
    # outcome split of the source experiment, read with a byte regex (no JSON decoding of the traces)
    st["split"] = []
    if st.get("src"):
        d = f"reports/{st['src'].lower()}/"
        for f in sorted(x for x in files if x.startswith(d) and x.endswith(".json") and "verdict" not in x and "/" not in x[len(d):]):
            raw = (show(ref, f) or "").encode()
            ends = re.findall(rb'"end":\s*"(\w+)"[^{}]{0,400}?"win":\s*(?:true|false)', raw)
            if len(ends) < 50:
                continue
            n = len(ends)
            c = {k: sum(e == k.encode() for e in ends) for k in ("win", "loss_winner_other", "dead")}
            st["split"].append({"a": cut(f.rsplit("/", 1)[1][:-5].replace("_", " "), 14), "n": n,
                                "win": c["win"], "other": c["loss_winner_other"], "dead": c["dead"]})
        st["split"] = st["split"][:3]

    # every finished experiment: its verdict in a few words
    past = []
    for f in verdicts:
        m = re.match(r"reports/(e\d+)/verdict\.json$", f)
        if not m:
            continue
        try:
            txt = str(json.loads(show(ref, f) or "{}").get("verdict") or "")
        except ValueError:
            continue
        if not txt:
            continue
        ok = txt.upper().startswith("SUCC")
        detail = txt.split(":", 1)[1] if ok and ":" in txt else ""
        detail = re.sub(r"\([^)]*\)", "", detail).replace("sur les victoires", "").strip()
        if not detail:  # what the experiment tested, from its pre-registration entry in the journal
            pre = re.findall(rf"^#{{2,3}} .*? — {m[1].upper()} pré-enregistré\s*:\s*([^(\n]+)", journal, re.M)
            detail = pre[-1].strip().rstrip(".") if pre else ""
        past.append({"x": m[1].upper(), "ok": ok, "t": cut(("succès" if ok else "non confirmé") + (", " + detail if detail else ""), 52)})
    st["past"] = sorted(past, key=lambda p: -int(p["x"][1:]))[:5]

    # latest journal entries, with their UTC date
    st["log"] = []
    for h in re.findall(r"^#{2,3} (\d{4}-\d\d-\d\d)(?: (\d\d:\d\d) UTC)? — (.+)$", journal, re.M)[-4:][::-1]:
        st["log"].append({"d": f"{h[0][8:10]}/{h[0][5:7]}" + (f" {h[1]}" if h[1] else ""), "t": cut(re.sub(r"\([^)]*\)", "", h[2]).strip(), 44)})

    # newest strategy notes (review/strategy-notes branch)
    notes = ""
    for nref in ("origin/review/strategy-notes", "review/strategy-notes"):
        notes = show(nref, "docs/STRATEGY_NOTES.md") or ""
        if notes:
            break
    st["notes"] = [{"id": i, "t": cut(re.sub(r"\([^)]*\)", "", t).strip(), 44)} for i, t in re.findall(r"^## [\d-]+ — (STR-\d+) — (.+)$", notes, re.M)[-3:][::-1]]

    if errs:
        errors.insert(0, {"t": cut(f"{errs} erreurs isolées sur {exp or 'le run'}", 60), "open": True})
    st["errors"] = errors

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"status.json from {ref}: phase={st.get('phase')!r} live={st.get('live')!r}", file=sys.stderr)


if __name__ == "__main__":
    main()
