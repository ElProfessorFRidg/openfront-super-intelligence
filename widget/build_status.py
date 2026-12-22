#!/usr/bin/env python3
"""Regenerate widget/status.json (read by the iPhone widget "OpenFront IA").

Run by .github/workflows/widget-status.yml every hour. Standard library only.
It reads the most recently active branch (or WIDGET_BRANCH if set):
- the newest reports/*_telemetrie/ETAT.md  -> "live" path, state, current run
- docs/JOURNAL.md                          -> phase, latest activity, next steps
- the newest reports/*/verdict.json        -> wins per cell, reference, maps, open issues
Fields it cannot find are kept from the previous status.json.

Live state comes from the COORDINATOR's own telemetry (written by the coordinator every 5 minutes, nobody types it):
1. GET <OFSI_COORD_URL>/api/v1/public/widget (public, read-only, numbers only), then
2. reports/coordinateur/widget.json on the telemetry branch (OFSI_TELEMETRY_BRANCH, default ofsi-distributed-results), published by the coordinator.
"at" is the time of THAT snapshot. A snapshot (or an old reports/*telemetrie* file) older than STALE_S (2 h) is never shown as a running run: state "idle", run null.
"""
import collections
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "status.json")
STALE_S = 2 * 3600  # a telemetry snapshot older than this is not "now": never displayed as a run in progress
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # git runs from the repo root


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def arms_of(v):
    """(tested arm, control arm, tested arm kept?, cell key of the tested arm, of the control) from a verdict.
    The primary key names the arms (primaire_victoires_sans_rupture_vs_complet, primaire_victoires_it4_vs_it3).
    E verdicts count wins as victoires_bras / victoires_temoin, D1 as victoires_it4 / victoires_it3.
    The tested arm replaces the control only on success: SUCCES ... or <ARM>_MEILLEUR."""
    key = next((k for k in v if k.startswith("primaire_victoires_") and "_vs_" in k), "")
    a, _, b = key[len("primaire_victoires_"):].partition("_vs_")
    # D2 and later call the arms A and B and name the agents apart: {"A": "spawngreedy:.../spawn_it5_last.pt", "B": "teacher5"}
    agents = v.get("bras") if isinstance(v.get("bras"), dict) else {}

    def name(x):
        ag = str(agents.get(x) or "")
        m = re.search(r"_(it\d+)_", ag) or re.fullmatch(r"teacher(\d+)", ag)
        if m:
            return m[1] if m[1].startswith("it") else "v" + m[1]
        return {"temoin": "témoin", "pression": "sam_pression"}.get(x, x).replace("_", " ")
    txt = str(v.get("verdict", "")).upper()
    # the exact class only: A_MEILLEUR_VICTOIRES_MAIS_SURVIE_PIRE is NOT a win (the control stays the reference)
    won = txt.startswith("SUCC") or (bool(a) and bool(re.match(re.escape(a.upper()) + r"_MEILLEUR(?!_)", txt)) and not v.get("survie_pire"))
    cells = cells_of(v)
    one = next(iter(cells.values()), {})
    ka, kb = (f"victoires_{a}", f"victoires_{b}") if f"victoires_{a}" in one else ("victoires_bras", "victoires_temoin")
    return name(a) or "bras", name(b) or "témoin", won, ka, kb


def cells_of(v):
    """Per-cell counts of a verdict: descriptif.cellules (E verdicts) or descriptif itself (D1)."""
    d = v.get("descriptif") or {}
    d = d.get("cellules") if isinstance(d.get("cellules"), dict) else d
    return {k: c for k, c in d.items() if isinstance(c, dict) and c.get("n") and any(x.startswith("victoires_") for x in c)}


def show(ref, path):
    r = subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def seq(x):
    """Order of the experiments: the E series (E1, E2, ... E6), then the D series (D1, ...) that came after it.
    File dates cannot order them: several verdicts were re-written on the same day."""
    return ({"E": 0, "D": 1}.get(x[:1].upper(), 2), int(re.sub(r"\D", "", x) or 0), x.lower().endswith("bis"))


def xname(x):
    """d2bis -> D2bis"""
    return x[:1].upper() + x[1:].lower()


def ctime(ref, path=None):
    out = git("log", "-1", "--format=%ct", ref, *(["--", path] if path else [])).strip()
    return int(out) if out.isdigit() else 0


def cut(s, n):
    s = re.sub(r"\s+", " ", s.replace("`", "").replace("**", "")).strip(" .;:—-")
    if len(s) <= n:
        return s
    s = s[: n + 1].rsplit(" ", 1)[0].rstrip(" ,;:(—-'")
    # rather end at the last clause break than in the middle of the next clause
    b = max(s.rfind(", "), s.rfind(" ; "), s.rfind(" : "))
    if b >= n * 0.5:
        s = s[:b].rstrip(" ,;:")
    while re.search(r"\s(dans|de|du|des|la|le|les|et|à|en|sur|avec|pour|d'|l')$", s):
        s = s.rsplit(" ", 1)[0].rstrip(" ,;:(—-'")
    return s


def num(path):
    m = re.search(r"(\d+)", path.split("/")[1])
    return int(m.group(1)) if m else -1


def abbr(name):
    caps = re.findall(r"[A-Z]", name)
    return "".join(caps) if len(caps) >= 2 else name[:3]


def parse_iso(s):
    """ISO 8601 UTC string -> epoch seconds, or 0."""
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0


WIDGET_NUM = ("done", "total", "rate", "eta", "end")


def sane_widget(d):
    """Keep only what the widget shows, with the expected types (a malformed document is ignored, never half-applied)."""
    if not isinstance(d, dict) or d.get("state") not in ("run", "idle", "done") or not parse_iso(d.get("at")):
        return None
    run = d.get("run")
    if run is not None:
        if not isinstance(run, dict) or not all(isinstance(run.get(k, 0), (int, float)) and not isinstance(run.get(k, 0), bool) for k in WIDGET_NUM):
            return None
        run = {k: run[k] for k in ("name", "done", "total", "rate", "unit", "per", "eta", "end") if k in run}
        run["name"] = str(run.get("name", ""))[:48]
        run["unit"] = str(run.get("unit", "parties"))[:12]
        run["per"] = "/h"
    out = {"at": d["at"], "state": d["state"], "now": str(d.get("now", ""))[:80], "run": run}
    for k in ("tasks", "machines", "experiments", "interruptions_24h", "autonomy"):
        if k in d:
            out[k] = d[k]
    return out


def coordinator_snapshot(url, ref):
    """Newest live snapshot of the coordinator: public endpoint first, else the document it published. -> dict or None."""
    import urllib.request
    best = None
    try:
        with urllib.request.urlopen(urllib.request.Request(url + "/api/v1/public/widget", headers={"User-Agent": "ofsi-widget"}), timeout=10) as r:
            best = sane_widget(json.loads(r.read().decode("utf-8")))
            if best:
                best["src"] = "endpoint"
    except Exception as e:
        print(f"coordinator widget endpoint: {e}", file=sys.stderr)
    if ref:
        try:
            pub = sane_widget(json.loads(show(ref, "reports/coordinateur/widget.json") or "null"))
        except ValueError:
            pub = None
        if pub and (not best or parse_iso(pub["at"]) > parse_iso(best["at"])):
            best = {**pub, "src": "published"}
    return best


def apply_coordinator(st, snap, now):
    """Put the coordinator snapshot into status.json. at = the snapshot time; older than STALE_S -> idle, no run."""
    age = now - parse_iso(snap["at"])
    st["at"] = snap["at"]
    if age <= STALE_S:
        st["state"], st["run"] = snap["state"], snap["run"]
        if snap["now"]:
            st["now"] = snap["now"]
        run = st["run"]
        if run and run.get("total"):
            # expected end from what is really left and the measured rate (the coordinator only counts the tasks already submitted)
            left, rate = run["total"] - run.get("done", 0), run.get("rate", 0)
            run.pop("eta", None)
            run.pop("end", None)
            if left > 0 and rate > 0:
                run["eta"] = run["end"] = int((parse_iso(snap["at"]) + left / rate * 3600) * 1000)
    else:
        st["state"], st["run"] = "idle", None
    st["live_src"] = {"src": snap.get("src"), "age_min": round(max(age, 0) / 60), "stale": age > STALE_S}
    for k in ("tasks", "machines", "interruptions_24h", "autonomy", "experiments"):
        if k in snap:
            st["co_" + k] = snap[k]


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
    st.pop("health", None)
    st["live"] = []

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
        fresh = datetime.now(timezone.utc).timestamp() - t_live < STALE_S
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
                # provisional wins, when the owner chose to publish them during the run ("victoires eval it4" columns):
                # shown as such, never used as a verdict
                wcols = {}
                for i, h in enumerate(head):
                    m = re.match(r"victoires eval (\S+)", h, re.I)
                    if m:
                        wcols.setdefault(m[1], []).append(i)
                st["live"] = []
                for a, ix in wcols.items():
                    w = sum(int(last[i]) for i in ix if i < len(last) and last[i].isdigit())
                    n = sum(int(last[i]) for i in cols.get(a, []) if i < len(last) and last[i].isdigit())
                    if n:
                        st["live"].append({"a": a, "w": w, "n": n})
                prereg = show(ref, f"docs/PREREGISTRATION_{exp}.md") or ""
                tot = re.search(r"([\d  ]+)\s*paires", prereg)
                total = int(re.sub(r"\D", "", tot[1])) if tot and re.sub(r"\D", "", tot[1]) else 1080
                vals = lambda r, ix: sum(int(r[i]) for i in ix if i < len(r) and r[i].isdigit())
                cur = next(((i, a) for i, a in arms if vals(last, i) < total), None)
                if cur and vals(last, cur[0]) > 0:
                    i, a = cur
                    # total throughput: every arm and every machine (the telemetry counts the merged games of the cloud
                    # and of the PCs together), averaged over the last 3 h, so that packets merged once an hour
                    # do not make it jump. The ETAs below divide what is left by this total.
                    rate = 0
                    allix = [j for ix, _ in arms for j in ix]
                    when = []
                    for r in rows:
                        try:
                            when.append((datetime.strptime(r[0], "%Y-%m-%d %H:%M"), vals(r, allix)))
                        except (ValueError, IndexError):
                            pass
                    if len(when) > 1:
                        t1, d1 = when[-1]
                        t0, d0 = when[-2]
                        for tr, dr in reversed(when[:-1]):
                            if (t1 - tr).total_seconds() > 3 * 3600:
                                break
                            t0, d0 = tr, dr
                        h = (t1 - t0).total_seconds() / 3600
                        rate = round((d1 - d0) / h) if h > 0 else 0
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
                # run health: games per hour between consecutive checks (all arms together), and pauses
                pts = []
                for r in rows:
                    try:
                        pts.append((datetime.strptime(r[0], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp(), sum(vals(r, ix) for ix, _ in arms)))
                    except ValueError:
                        pass
                rates, gaps = [], 0
                for (t0, d0), (t1, d1) in zip(pts, pts[1:]):
                    h = (t1 - t0) / 3600
                    if h <= 0:
                        continue
                    if t1 > pts[-1][0] - 86400 and h > 1.5:
                        gaps += 1
                    if d1 >= d0 and arms:
                        rates.append(round((d1 - d0) / h))
                if pts:
                    st["health"] = {"rates": rates[-8:], "gaps": gaps, "last": int(pts[-1][0] * 1000)}

    if teles and not fresh:
        st["run"] = None  # an old telemetry file is a past run, not the current one
        st["state"] = "idle"
        tele_now = None
        # nothing of that past run is "now": its rates, step, provisional wins, name and decision rule go too
        exp, errs, st["live"] = None, 0, []
        st.pop("health", None)
        st.pop("step", None)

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
    starts = [m.start() for m in re.finditer(r"^#{2,3} ", journal, re.M)]
    recent = journal[starts[-2]:] if len(starts) >= 2 else journal  # older "next steps" are already done
    st["next"] = []
    nxt = re.findall(r"(?:Prochaine étape|Suite)[^:\n]*:\s*([^\n]+)", recent)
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
        cells = cells_of(v)
        if not cells:
            continue
        several = len({k.rsplit("-", 1)[0] for k in cells}) > 1

        def lab(k):
            if not re.search(r"-\d+$", k):
                return k
            m, b = k.rsplit("-", 1)
            return f"{abbr(m)} {b}" if several else f"{b} bots"
        st["src"] = xname(vf.split("/")[1].split("_")[0])[:6]
        # the ring shows the version KEPT after this verdict (the tested arm only if it won), the white mark the other one
        bras, temoin, won, ka, kb = arms_of(v)
        kk, ok_ = (ka, kb) if won else (kb, ka)
        st["keep"], st["other"] = (bras, temoin) if won else (temoin, bras)
        st["wins"] = [{"d": lab(k)[:10], "w": c.get(kk, 0), "n": c["n"]} for k, c in cells.items()][:4]
        st["ref"] = [{"d": lab(k)[:10], "w": c.get(ok_, 0), "n": c["n"]} for k, c in cells.items()][:4]
        maps = {}
        for k, c in cells.items():
            m = maps.setdefault(k.rsplit("-", 1)[0], [0, 0])
            m[0] += c.get(kk, 0)
            m[1] += c["n"]
        st["maps"] = [{"m": m[:18], "w": w, "n": n} for m, (w, n) in sorted(maps.items(), key=lambda x: -x[1][0] / x[1][1])][:3]
        for name, s in (v.get("secondaires") or {}).items():
            # a drop matters only for the version that is kept: the tested arm on success (diff = tested - control)
            if isinstance(s, dict) and s.get("rejet_holm") and won and (s.get("diff_pts") or 0) < 0:
                errors.append({"t": cut(f"{name.split('_')[0].capitalize()} en baisse : {str(s['diff_pts']).replace('.', ',')} pt ({vf.split('/')[1].upper()})", 60), "open": True})
        break
    # outcome split of the source experiment, read with a byte regex (no JSON decoding of the traces).
    # Raw files: reports/<x>/*.json (E) or benchmarks/<x>_*.json (D1); identity checks are left out.
    # Every outcome is counted, so the boxes add up to n: won, another player won, dead, cut (horizon, timeout, max ticks), other.
    st["split"] = []
    if st.get("src"):
        x = st["src"].lower()
        raws = [f for f in files if f.endswith(".json") and "verdict" not in f and "ident" not in f and "partial" not in f
                and (re.match(rf"reports/{x}/[^/]+$", f) or re.match(rf"benchmarks/{x}_[^/]+$", f))]
        for f in sorted(raws):
            raw = (show(ref, f) or "").encode()
            ends = [e.decode() for e in re.findall(rb'"end":\s*"(\w+)"[^{}]{0,400}?"win":\s*(?:true|false)', raw)]
            if len(ends) < 50:
                continue
            c = {"win": 0, "other": 0, "dead": 0, "cut": 0, "else": 0}
            for e in ends:
                c[{"win": "win", "winner": "win", "loss_winner_other": "other", "dead": "dead",
                   "horizon": "cut", "timeout": "cut", "max_ticks": "cut"}.get(e, "else")] += 1
            lab = re.sub(rf"^{x}_|_n\d+$", "", f.rsplit("/", 1)[1][:-5]).replace("_", " ")
            st["split"].append({"a": cut(lab, 14), "n": len(ends), **c})
        st["split"] = st["split"][:3]

    # every finished experiment: its verdict in a few words
    past = []
    for f in verdicts:
        m = re.match(r"reports/([a-z]\d+(?:bis|ter)?)/verdict\.json$", f)
        if not m:
            continue
        try:
            txt = str(json.loads(show(ref, f) or "{}").get("verdict") or "")
        except ValueError:
            continue
        if not txt:
            continue
        a, b, ok, _, _ = arms_of(json.loads(show(ref, f) or "{}"))
        detail = f"{a} {'>' if ok else 'contre'} {b}"
        verdict_word = "succès" if ok else ("en baisse" if "PIRE" in txt.upper() else "non confirmé")
        vj = json.loads(show(ref, f) or "{}")
        dv = next((x for k, x in vj.items() if k.startswith("primaire_victoires_") and isinstance(x, dict)), {}).get("diff_pts")
        ds = next((x for k, x in (vj.get("secondaires") or {}).items() if k.startswith("survie") and isinstance(x, dict)), {}).get("diff_pts")
        if vj.get("survie_pire") and dv is not None and ds is not None:
            verdict_word, detail = f"{a} ne bat pas {b}", f"victoires {dv:+.0f} pts, survie {ds:+.0f}".replace("-", "−")
        past.append({"x": xname(m[1]), "ok": ok, "t": cut(verdict_word + (", " + detail if detail else ""), 52)})
    st["past"] = sorted(past, key=lambda p: seq(p["x"]), reverse=True)[:5]

    # latest journal entries, with their UTC date
    st["log"] = []
    # titles are "## 2026-12-17 06:00 UTC — ..." or, since 17/12, "## 21/12 15:45 UTC — ..."
    ents = re.findall(r"^#{2,3} (?:\d{4}-(\d\d)-(\d\d)|(\d\d)/(\d\d))(?: ~?(\d\d:\d\d) UTC)? — (.+)$", journal, re.M)
    for m1, d1, d2, m2, hm, title in ents[-4:][::-1]:
        st["log"].append({"d": f"{d1 or d2}/{m1 or m2}" + (f" {hm}" if hm else ""), "t": cut(re.sub(r"\([^)]*\)", "", title).strip(), 44)})

    # newest strategy notes (review/strategy-notes branch)
    notes = ""
    for nref in ("origin/review/strategy-notes", "review/strategy-notes"):
        notes = show(nref, "docs/STRATEGY_NOTES.md") or ""
        if notes:
            break
    st["notes"] = [{"id": i, "t": cut((lambda x: x.split(" : ")[0] if len(x.split(" : ")[0]) >= 12 else x)(re.sub(r"\([^)]*\)", "", t).strip()), 34)} for i, t in re.findall(r"^## [\d-]+ — (STR-\d+) — (.+)$", notes, re.M)[-3:][::-1]]

    # answers to the strategy notes (docs/strategy_notes_state.json, kept by the dev session)
    try:
        ns = json.loads(show(ref, "docs/strategy_notes_state.json") or "{}").get("notes") or {}
    except ValueError:
        ns = {}
    statut = {k: (v or {}).get("statut") for k, v in ns.items() if isinstance(v, dict)}
    for n in st.get("notes", []):
        n["s"] = (statut.get(n["id"]) or "").replace("_", " ")
    counts = {}
    for v in statut.values():
        if v:
            counts[v] = counts.get(v, 0) + 1
    st["answers"] = counts

    # the decision rule fixed before the current experiment's verdict
    rule = []
    pre_txt = show(ref, f"docs/PREREGISTRATION_{exp}.md") or "" if exp else ""
    sec = re.search(r"^## *5\..*?(?=^## )", pre_txt, re.M | re.S)
    for line in (sec[0] if sec else "").splitlines():
        m = re.match(r"\s*- \*\*([A-Z0-9_ ]{4,})\*\*\s*(.+)", line)
        if m:
            rule.append(cut(re.sub(r"\s*\([^)]*\)?", "", re.sub(r"[*`]", "", f"{m[1]} {m[2]}")).rstrip(" ,;."), 60))
        elif re.match(r"\s*- Sinon \*\*", line):
            rule.append(cut(re.sub(r"[*`-]", "", line).strip(), 60))
    st["rule"] = rule[:3]

    # proof matrix: how many requirements per status
    proof = show(ref, "docs/PROOF_MATRIX.md") or ""
    pc = {}
    for line in proof.splitlines():
        if line.startswith("|") and not re.match(r"^\|\s*-", line):
            last = line.strip().strip("|").split("|")[-1]
            for key in ("PASS", "PARTIEL", "NON FAIT", "BLOQUÉ", "FAIL"):
                if key in last.upper():
                    pc[key] = pc.get(key, 0) + 1
                    break
    st["proof"] = pc

    # the wall: per difficulty, the LATEST file of 90 games or more, for the scripted teacher and for the neural student
    # apart (never the best of hundreds of files: that would overrate the level). The agent comes from the file,
    # the map is the one most played in it. An experiment with no verdict yet is never read (blind).
    wall = {}
    try:
        newest = {}
        for line in git("log", "--format=%ct", "--name-only", ref, "--", "benchmarks", "reports").splitlines():
            if line.isdigit():
                t = int(line)
            elif line and line not in newest:
                newest[line] = t
        done = {f.split("/")[1] for f in verdicts}
        ls = [l.split("\t") for l in git("ls-tree", "-r", ref, "--", "benchmarks", "reports").splitlines()]
        def readable(pa):
            if not pa.endswith(".json") or re.search(r"partial|ident|verdict", pa):
                return False
            m = re.match(r"reports/([^/]+)/", pa) or re.match(r"benchmarks/([a-z]\d+(?:bis|ter)?)_", pa)
            return not m or m[1] in done  # an experiment without its verdict stays blind
        blobs = [(a_.split()[2], b_) for a_, b_ in ls if readable(b_)]
        proc = subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        import threading
        def feed():
            proc.stdin.write("".join(x + "\n" for x, _ in blobs).encode()); proc.stdin.close()
        threading.Thread(target=feed, daemon=True).start()
        game = re.compile(rb'"difficulty": ?"(Easy|Medium|Hard|Impossible)"[^{]{0,300}?"win": ?(true|false)')
        for sha, path in blobs:
            size = int(proc.stdout.readline().split()[2]); data = proc.stdout.read(size); proc.stdout.read(1)
            ag = re.search(rb'"agent": ?"([^"]{1,200})"', data)
            ag = (ag[1].decode() if ag else "") or path.rsplit("/", 1)[1]
            kind = ("élève" if re.search(r"\.pt\b|ckpt", ag) else
                    "prof" if re.match(r"(teacher|e\d+:|sam|spawndec:.*teacher)", ag) or "teacher" in path else "")
            if not kind:
                continue  # outside agents (ext:, Conqueror...) or unknown ones
            mp = collections.Counter(re.findall(rb'"map": ?"(\w+)"', data)).most_common(1)
            mp = mp[0][0].decode() if mp else "?"
            c = {}
            diffs = set(re.findall(rb'"difficulty": ?"(Easy|Medium|Hard|Impossible)"', data))
            if len(diffs) == 1:  # one difficulty in the file: every game row counts, whatever the key order
                rows_ = re.findall(rb'"end":\s*"\w+"[^{}]{0,400}?"win":\s*(true|false)', data)
                if rows_:
                    c[diffs.pop().decode()] = [rows_.count(b"true"), len(rows_)]
            else:
                for m in game.finditer(data):
                    w = c.setdefault(m[1].decode(), [0, 0]); w[0] += m[2] == b"true"; w[1] += 1
            for k, (w, n) in c.items():
                key = (kind, k)
                if n >= 90 and (key not in wall or newest.get(path, 0) > wall[key]["t"]):
                    wall[key] = {"w": w, "n": n, "t": newest.get(path, 0), "m": mp}
        proc.wait()
    except Exception as e:
        print(f"wall: {e}", file=sys.stderr)
    st["wall"] = [{"k": kind, "d": d, "w": wall[(kind, d)]["w"], "n": wall[(kind, d)]["n"],
                   "m": "NA" if wall[(kind, d)]["m"] == "NorthAmerica" else ("petites" if wall[(kind, d)]["m"] in ("Onion", "Pangaea", "Caucasus", "BosphorusStraits") else wall[(kind, d)]["m"][:8])}
                  for kind in ("prof", "élève") for d in ("Easy", "Medium", "Hard", "Impossible") if (kind, d) in wall]

    # the curve: overall win rate of each experiment's arm and its control, oldest first
    curve = []
    for f in verdicts:
        m = re.match(r"reports/([a-z]\d+(?:bis|ter)?)/verdict\.json$", f)
        if not m:
            continue
        try:
            vv = json.loads(show(ref, f) or "{}")
        except ValueError:
            continue
        cells = cells_of(vv)
        _, _, won, ka, kb = arms_of(vv)
        kk, ok_ = (ka, kb) if won else (kb, ka)
        # NorthAmerica only: E4 also played Europe, an easier map, which would lift its point
        cells = [c for k, c in cells.items() if k.startswith("NorthAmerica")]
        n = sum(c["n"] for c in cells)
        if n:
            curve.append({"x": xname(m[1]), "a": round(100 * sum(c.get(kk, 0) for c in cells) / n, 1),
                          "b": round(100 * sum(c.get(ok_, 0) for c in cells) / n, 1), "n": n})
    st["curve"] = sorted(curve, key=lambda p: seq(p["x"]))[-6:]

    # open pull requests (public API, token of the Action when there is one)
    st["prs"] = None
    try:
        import urllib.request
        rq = urllib.request.Request("https://api.github.com/repos/ElProfessorFRidg/openfront-super-intelligence/pulls?state=open&per_page=10",
                                    headers={"Accept": "application/vnd.github+json", "User-Agent": "ofsi-widget",
                                             **({"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]} if os.environ.get("GITHUB_TOKEN") else {})})
        prs = json.load(urllib.request.urlopen(rq, timeout=10))
        st["prs"] = [{"n": p["number"], "t": cut(p["title"], 44), "u": p["html_url"]} for p in prs][:6]
    except Exception as e:
        print(f"prs: {e}", file=sys.stderr)

    # coordinator: machines and tasks with the read token (secret of the Action), else only whether it answers
    url = os.environ.get("OFSI_COORD_URL", "https://ofsi.57.128.183.60.sslip.io").rstrip("/")
    co = {"up": False}
    try:
        import urllib.request
        co["up"] = bool(json.load(urllib.request.urlopen(url + "/healthz", timeout=8)).get("ok"))
        tok = os.environ.get("OFSI_READ_TOKEN")
        if tok:
            rq = urllib.request.Request(url + "/api/v1/status", headers={"Authorization": "Bearer " + tok})
            sd = json.load(urllib.request.urlopen(rq, timeout=10))
            ws = []
            for w in sd.get("workers") or []:
                if not isinstance(w, dict):
                    continue
                name = str(w.get("name") or w.get("hostname") or w.get("id") or "?")
                online = bool(w.get("online", w.get("state") in ("online", "busy", "idle")))
                task = w.get("task") or w.get("current_task") or ""
                if isinstance(task, dict):
                    task = task.get("id") or ""
                ws.append({"m": cut(name, 16), "on": online, "t": cut(str(task), 28)})
            co["workers"] = ws[:6]
            tasks = sd.get("tasks") or {}
            if isinstance(tasks, dict):
                co["tasks"] = {k: v for k, v in tasks.items() if isinstance(v, int) and v}
    except Exception as e:
        print(f"coordinator: {e}", file=sys.stderr)
    st["coord"] = co

    # live state from the coordinator itself: wins over any hand-written telemetry file
    try:
        tref = "origin/" + os.environ.get("OFSI_TELEMETRY_BRANCH", "ofsi-distributed-results")
        tref = tref if git("rev-parse", "--verify", "-q", tref).strip() else None
        snap = coordinator_snapshot(url, tref)
        if snap:
            apply_coordinator(st, snap, datetime.now(timezone.utc).timestamp())
    except Exception as e:
        print(f"coordinator telemetry: {e}", file=sys.stderr)

    if errs:
        errors.insert(0, {"t": cut(f"{errs} erreurs isolées sur {exp or 'le run'}", 60), "open": True})
    st["errors"] = errors

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"status.json from {ref}: phase={st.get('phase')!r} live={st.get('live')!r}", file=sys.stderr)


if __name__ == "__main__":
    main()
