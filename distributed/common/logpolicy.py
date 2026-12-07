"""Journaux sur disque : DESACTIVES par defaut. Rien n'est ecrit (worker.log, journaux des taches, installation.log, journal pip, launch.log)
tant qu'ils ne sont pas actives, par une seule cle :
  - `logs: true` dans worker.json OU dans worker-data/limits.json (ce dernier est reglable depuis le tableau de bord, « Mode et performances ») ;
  - ou la variable d'environnement OFSI_LOGS=1 (OFSI_LOGS=0 force la desactivation).
Sans journal, rien n'est perdu pour le fonctionnement : les erreurs de tache sont lues dans un fichier temporaire supprime aussitot apres l'envoi au
coordinateur, et la console (lancement manuel) affiche toujours les messages."""
import json, os, pathlib


def _flag(v):
    if isinstance(v, bool): return v
    if isinstance(v, str): return v.strip().lower() in ("1", "true", "on", "oui", "yes")
    return False


def enabled(cfg=None):
    """cfg = dict de configuration deja fusionne (worker.json + limits.json)."""
    env = os.environ.get("OFSI_LOGS")
    if env is not None and env.strip() != "": return _flag(env)
    return _flag((cfg or {}).get("logs"))


def enabled_home(root):
    """Meme regle a partir du dossier d'installation (EXE : setup, superviseur, diagnostic du lancement)."""
    env = os.environ.get("OFSI_LOGS")
    if env is not None and env.strip() != "": return _flag(env)
    root = pathlib.Path(root); merged = {}
    for f in (root / "worker.json", root / "worker-data" / "limits.json"):
        try: merged.update(json.loads(f.read_text(encoding="utf-8-sig")))
        except (OSError, ValueError): pass
    return _flag(merged.get("logs"))
