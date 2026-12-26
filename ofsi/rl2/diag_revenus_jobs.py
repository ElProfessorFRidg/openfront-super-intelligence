"""Liste des rejeux du diagnostic des revenus (une ligne par rejeu : <sortie> <id> <agent> [options]) ; lue par run_revenus.sh.
Quatre rejeux par partie (ids des swap_* de reports/diag_morts) :
  e08_own    : e08 a SA apparition (rejeu fidele de la partie de mort)
  v5_at_e08  : v5 force sur l'apparition d'e08 (swap_v5_at_e08spawn_<id>)
  e08_at_v5  : e08 force sur l'apparition de v5 (swap_e08_at_v5spawn_<id>)
  v5_own     : v5 a sa propre apparition (v5_<id>.json ; pas de rejeu pour id 16)
Ids 2 et 4 (e08_own ET e08_at_v5) : flux RNG « cache froid » des rejeux d'origine (fichiers `cold` / swap non `warm`) -> OFSI_RNG_LEGACY=1.
Les coordonnees d'apparition demandees sont lues dans les rejeux enregistres (champ `demande`). Aucune graine >= 82 000 001."""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]; DM = ROOT / "reports/diag_morts"; E08 = "spawngreedy:runs/_snap/spawn_it1_e08.pt"
IDS = [2, 4, 5, 8, 9, 11, 12, 16, 17, 19, 20]


def demande(f):
    return next(x["demande"] for x in json.loads(f.read_text())["trajectoire"] if "spawn_force" in x)


def jobs(horizon=400):
    out = []
    for i in IDS:
        xy = lambda f: ",".join(str(v) for v in demande(f))
        legacy = "OFSI_RNG_LEGACY=1" if i in (2, 4) else ""
        out.append((f"rev_e08_own_{i}.json", i, E08, [], legacy))
        out.append((f"rev_v5_at_e08_{i}.json", i, "teacher5", ["--spawn-at", xy(DM / f"swap_v5_at_e08spawn_{i}.json")], ""))
        out.append((f"rev_e08_at_v5_{i}.json", i, E08, ["--spawn-at", xy(DM / f"swap_e08_at_v5spawn_{i}.json")], legacy))
        if (DM / f"v5_{i}.json").exists(): out.append((f"rev_v5_own_{i}.json", i, "teacher5", [], ""))
    return out


def jobs_cf():
    """CONTREFACTUEL (pas une lecture seule) : e08 a sa propre apparition, mais seul l'ordre SPAWN est transmis au moteur a la decision d'apparition (--spawn-only)."""
    return [(f"rev_e08_spawnonly_{i}.json", i, E08, ["--spawn-only"], "OFSI_RNG_LEGACY=1" if i in (2, 4) else "") for i in IDS]


if __name__ == "__main__":
    for o, i, ag, opt, env in (jobs_cf() if sys.argv[1:] == ["cf"] else jobs()): print(env or "-", ag, i, o, *opt)
