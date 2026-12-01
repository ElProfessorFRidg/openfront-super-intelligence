"""Tache `script` (liste blanche) : met a jour l'agent d'un worker ANCIEN (< 1.6, sans commande `agent_update`) depuis CETTE version signee.

Le worker execute ce script depuis le dossier de la version (signature et SHA-256 deja verifies par lui). Le script :
  1. retrouve le dossier de l'agent (variable OFSI_AGENT_DIR des agents recents, sinon parent du dossier de travail worker-data) ;
  2. prepare, VALIDE (import), sauvegarde et remplace les fichiers (distributed/worker/agent_update.py) ;
  3. fait redemarrer le worker pour charger le nouvel agent : agent >= 1.6 -> le coordinateur envoie `restart` apres la tache ;
     agent plus ancien -> un petit processus detache, sans fenetre, attend que le resultat soit transmis puis termine le worker ; son lanceur
     (START_WORKER.bat / demarrage automatique) le relance ~30 s plus tard avec le nouvel agent. Le resultat est deja dans la boite d'envoi sur disque.
Code de sortie 0 = a jour (ou deja a jour) ; rapport JSON dans runs/dist_<tache>/agent_update_report.json."""
import json, os, pathlib, subprocess, sys

VDIR = pathlib.Path.cwd()
sys.path.insert(0, str(VDIR))
from distributed.worker import agent_update as AU          # noqa: E402  (module de CETTE version signee)
from distributed.common.protocol import hidden_kwargs      # noqa: E402


def main():
    tid = os.environ.get("OFSI_DIST_TASK", "manuel"); out = VDIR / "runs" / f"dist_{tid}"; out.mkdir(parents=True, exist_ok=True)
    base = VDIR.parent.parent                                   # <work_dir>/versions/<vid> -> <work_dir>
    root = pathlib.Path(os.environ.get("OFSI_AGENT_DIR") or base.parent)
    rep = {"agent_dir": "<agent>", "work_dir": "<work_dir>"}
    try:
        r = AU.update_from(VDIR, root, base, sys.executable, log=lambda m: print(m, flush=True)); rep.update(r)
    except Exception as e:
        rep.update(ok=False, reason=f"{type(e).__name__}: {e}"); print("ECHEC :", rep["reason"], flush=True)
    restart = bool(rep.get("ok") and not rep.get("skipped"))
    rep["restart"] = "commande du coordinateur" if restart and os.environ.get("OFSI_AGENT_RESTART_BY_COMMAND") else ("arret differe du worker (relance par son lanceur)" if restart else "aucun")
    (out / "agent_update_report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    print(json.dumps(rep, ensure_ascii=False), flush=True)
    if restart and not os.environ.get("OFSI_AGENT_RESTART_BY_COMMAND"): schedule_restart(base, int(os.environ.get("OFSI_SELF_UPDATE_DELAY", "75")))
    return 0 if rep.get("ok") else 1


def schedule_restart(base, delay=75):
    """Processus detache : attend `delay` s (fin de la tache + envoi du resultat) puis termine (SIGKILL / taskkill /F : pas d'arret « propre » qui ecrirait STOPPED) le worker dont le PID est dans worker.pid.
    Sans fichier STOPPED, le lanceur le relance. Aucune fenetre."""
    pidf = base / "worker.pid"
    if not pidf.exists(): print("worker.pid absent : redemarrez le worker a la main pour utiliser le nouvel agent", flush=True); return
    pid = pidf.read_text().strip()                              # lu MAINTENANT : jamais le PID du worker relance entre-temps
    if not pid.isdigit(): print("worker.pid illisible : redemarrez le worker a la main", flush=True); return
    code = ("import os,sys,time,subprocess,signal;time.sleep(%d);p=sys.argv[1]\n"
            "if os.name=='nt':subprocess.run(['taskkill','/F','/PID',p],capture_output=True,creationflags=0x08000000)\n"
            "else:\n try:os.kill(int(p),signal.SIGKILL)\n except Exception:pass") % delay
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "close_fds": True}
    if os.name != "nt": kw["start_new_session"] = True
    subprocess.Popen([sys.executable, "-c", code, pid], **kw, **hidden_kwargs(0x00000008 | 0x00000200))     # sans fenetre, detache, nouveau groupe
    print(f"redemarrage du worker programme dans {delay} s (relance par son lanceur)", flush=True)


if __name__ == "__main__":
    sys.exit(main())
