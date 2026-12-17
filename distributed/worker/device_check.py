"""Verification du peripherique AU DEMARRAGE d'une tache (device_mode) : une sonde lancee avec EXACTEMENT l'environnement et le Python de la tache
indique ce que le processus de la tache verra (torch.cuda.is_available(), nom du GPU). Elle tourne AVANT le script : en mode `cpu`, un GPU encore
visible fait echouer la tache en classe `config` sans jouer une seule partie ; en mode `gpu`, un GPU invisible aussi.

La sonde n'ecrit rien et ne modifie pas l'environnement de la tache ; ses erreurs (Python inutilisable, delai depasse) ne sont jamais prises pour
« GPU visible » : le resultat est alors `None` (inconnu) et le mecanisme de masquage (CUDA_VISIBLE_DEVICES=-1) reste la protection."""
import json, subprocess
from distributed.common.protocol import hidden_kwargs
from distributed.common import device_mode as DM

CODE = ("import json\n"
        "try:\n"
        " import torch\n"
        " c = bool(torch.cuda.is_available())\n"
        " d = {'torch': True, 'cuda': c, 'name': torch.cuda.get_device_name(0) if c else '', 'count': torch.cuda.device_count() if c else 0}\n"
        "except Exception as e:\n"
        " d = {'torch': False, 'cuda': False, 'error': (type(e).__name__ + ': ' + str(e))[:200]}\n"
        "print(json.dumps(d))\n")


class DeviceMismatch(Exception):
    """Peripherique vu par la tache incompatible avec son device_mode : erreur de configuration (classe `config`, pas de reprise a l'identique)."""


def probe(python, env, cwd=None, timeout=180, run=None):
    """-> {'torch', 'cuda', 'name', 'count'} ou None si la sonde n'a pas pu conclure."""
    run = run or (lambda cmd: subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env, errors="replace", **hidden_kwargs()))
    try:
        r = run([str(python), "-c", CODE])
        return json.loads((r.stdout or "").strip().splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def verify(mode, placed, result):
    """Leve DeviceMismatch si le peripherique vu contredit le placement. `placed` : 'cpu' | 'gpu' (decide par le coordinateur)."""
    if not mode or result is None: return
    if placed == "cpu" and result.get("cuda"):
        raise DeviceMismatch(f"device_mode={mode} place sur CPU mais le GPU reste visible pour la tache ({result.get('name') or 'CUDA'}) : "
                             f"CUDA_VISIBLE_DEVICES={DM.CPU_MASK} sans effet ; tache arretee avant de jouer")
    if mode == "gpu" and not result.get("cuda"):
        raise DeviceMismatch("device_mode=gpu mais aucun GPU CUDA n'est visible pour la tache"
                             + (f" ({result['error']})" if result.get("error") else " (torch.cuda.is_available() faux)"))


def label(result, placed=None):
    """Peripherique rapporte : 'cpu' | 'cuda:<nom>' ; sonde inconclusive -> peripherique decide + « (non verifie) »."""
    if result is None: return (("cuda" if placed == "gpu" else "cpu") + " (non verifie)") if placed else ""
    return DM.device_label(result)
