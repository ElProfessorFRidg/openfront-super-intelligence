"""Temps CPU de l'arbre de processus (processus courant + tous ses descendants vivants : moteurs Node, travailleurs VecEnv2Proc), en secondes.
Linux seulement (/proc) ; renvoie None ailleurs. Les descendants deja termines sont comptes via cutime/cstime de leur parent s'il les a attendus (sinon perdus : borne basse)."""
import os

_HZ = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100


def _stat(pid):
    with open(f"/proc/{pid}/stat") as f: s = f.read()
    f_ = s[s.rindex(")") + 2:].split()                     # champs a partir de l'etat (3e champ) : utime = 14e champ -> indice 11
    return int(f_[11]) + int(f_[12]) + int(f_[13]) + int(f_[14])


def _children(pid):
    out = []
    try:
        for t in os.listdir(f"/proc/{pid}/task"):
            try:
                with open(f"/proc/{pid}/task/{t}/children") as f: out += [int(x) for x in f.read().split()]
            except OSError: pass
    except OSError: pass
    return out


def tree_cpu_s(root=None):
    if not os.path.isdir("/proc"): return None
    root = root or os.getpid(); seen, stack, tot = set(), [root], 0
    while stack:
        p = stack.pop()
        if p in seen: continue
        seen.add(p)
        try: tot += _stat(p)
        except (OSError, ValueError, IndexError): continue
        stack += _children(p)
    return tot / _HZ
