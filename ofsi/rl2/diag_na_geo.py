"""Descripteurs GEOGRAPHIQUES d'une position d'apparition (diagnostic NorthAmerica, STR-087 ; RETROSPECTIF, lecture seule des fichiers de carte).

Aucun moteur, aucune partie : on lit `resources/maps/<carte>/manifest.json` (coordonnees des nations par defaut, nombre de tuiles terrestres)
et `map16x.bin` (1 octet par tuile, bits identiques a GameMapImpl : 7 = terre, 6 = rivage, 5 = ocean, 0-4 = magnitude ; 31 = infranchissable).
Les descripteurs sont GENERAUX (geographie/etat), jamais specifiques au nom d'une carte :
- `vor_terre` : part de la terre de la carte contenue dans la cellule de Voronoi GEODESIQUE (chemins terrestres 4-connexes) de l'apparition face aux
  nations par defaut (territoire « naturellement » accessible avant contact avec une nation) ; approximation : les bots (positions aleatoires,
  non journalisees) et les traversees maritimes sont ignores ;
- `d_nation` : distance geodesique terrestre a la nation la plus proche (tuiles pleine resolution, approx. x4) ; `nat_r200` / `nat_r400` : nations a moins de
  200 / 400 tuiles (euclidien) ; `cout_moy` : cout moyen de conquete des tuiles de la cellule (plaine 16,5 / hautes terres 20 / montagne 25, cf. teacher_v5) ;
  `rivage` : part de tuiles de rivage dans la cellule.
Echelle : map16x = carte pleine resolution / 4 par axe (une tuile 16x = 16 tuiles)."""
import json, pathlib, collections
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
MAPS = ROOT / "vendor/openfront-engine/resources/maps"
SCALE = 4
LAND_BIT, SHORE_BIT, MAG_MASK, IMPASSABLE = 7, 6, 0x1F, 31


def tile_cost(mag):
    """Cout de conquete neutre par type de terrain (valeurs reprises de teacher_v5 : plaine < 10, hautes terres < 20, montagne sinon)."""
    return np.where(mag < 10, 16.5, np.where(mag < 20, 20.0, 25.0))


def load_map(name, maps_dir=MAPS):
    """Retourne dict : land (bool HxW, terre franchissable), shore, mag, W, H (16x), nations [(x, y) pleine resolution], num_land_full, W_full, H_full."""
    d = maps_dir / name.lower(); mf = json.loads((d / "manifest.json").read_text())
    W, H = mf["map16x"]["width"], mf["map16x"]["height"]
    raw = np.frombuffer((d / "map16x.bin").read_bytes(), dtype=np.uint8)
    if raw.size != W * H: raise ValueError(f"map16x.bin : {raw.size} octets, attendu {W * H}")
    raw = raw.reshape(H, W); mag = (raw & MAG_MASK).astype(np.int16)
    land = ((raw >> LAND_BIT) & 1).astype(bool) & (mag != IMPASSABLE)
    return {"land": land, "shore": ((raw >> SHORE_BIT) & 1).astype(bool) & land, "mag": mag, "W": W, "H": H,
            "nations": [tuple(n["coordinates"]) for n in mf.get("nations", []) if n.get("coordinates")],
            "num_land_full": mf["map"]["num_land_tiles"], "W_full": mf["map"]["width"], "H_full": mf["map"]["height"]}


def _snap(land, x, y, r=6):
    """Tuile terrestre 16x la plus proche de (x, y) (16x) dans un carre de rayon r ; None sinon."""
    H, W = land.shape; best = None
    for yy in range(max(0, y - r), min(H, y + r + 1)):
        for xx in range(max(0, x - r), min(W, x + r + 1)):
            if land[yy, xx]:
                dd = (xx - x) ** 2 + (yy - y) ** 2
                if best is None or dd < best[0]: best = (dd, xx, yy)
    return None if best is None else (best[1], best[2])


def bfs_multi(land, sources):
    """Distance geodesique terrestre 4-connexe depuis plusieurs sources (16x). -1 = inaccessible."""
    H, W = land.shape; dist = np.full((H, W), -1, np.int32); q = collections.deque()
    for s in sources:
        if s is not None and dist[s[1], s[0]] < 0: dist[s[1], s[0]] = 0; q.append(s)
    while q:
        x, y = q.popleft(); d = dist[y, x] + 1
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < W and 0 <= ny < H and land[ny, nx] and dist[ny, nx] < 0: dist[ny, nx] = d; q.append((nx, ny))
    return dist


def voronoi_cell(land, dnat, src):
    """Cellule geodesique de `src` face au champ `dnat` : tuiles atteintes strictement plus tot que par toute nation (egalite = nation).
    BFS elague : une tuile hors de la cellule n'est pas developpee (la cellule est etoilee au sens geodesique). Retourne (masque, distance)."""
    H, W = land.shape; cell = np.zeros((H, W), bool)
    if src is None: return cell, None
    seen = {src: 0}; q = collections.deque([src])
    while q:
        x, y = q.popleft(); d = seen[(x, y)]
        dn = dnat[y, x]
        if dn >= 0 and d >= dn: continue
        cell[y, x] = True
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < W and 0 <= ny < H and land[ny, nx] and (nx, ny) not in seen: seen[(nx, ny)] = d + 1; q.append((nx, ny))
    return cell, seen


class Geo:
    """Calcule et met en cache les descripteurs d'apparition pour une carte."""
    def __init__(self, name, maps_dir=MAPS):
        self.name = name; self.m = load_map(name, maps_dir); m = self.m
        self.nat16 = [_snap(m["land"], int(x) // SCALE, int(y) // SCALE) for x, y in m["nations"]]
        self.dnat = bfs_multi(m["land"], self.nat16); self.land_n = int(m["land"].sum()); self.cost = tile_cost(m["mag"]); self._c = {}

    def features(self, x, y):
        key = (int(x), int(y))
        if key in self._c: return self._c[key]
        m = self.m; s = _snap(m["land"], int(x) // SCALE, int(y) // SCALE)
        nat = np.array(m["nations"], float).reshape(-1, 2); de = np.hypot(nat[:, 0] - x, nat[:, 1] - y) if len(nat) else np.array([])
        cell, _ = voronoi_cell(m["land"], self.dnat, s); n = int(cell.sum())
        out = {"vor_terre": n / max(1, self.land_n), "d_nation": (int(self.dnat[s[1], s[0]]) * SCALE if s is not None and self.dnat[s[1], s[0]] >= 0 else None),
               "nat_r200": int((de < 200).sum()), "nat_r400": int((de < 400).sum()),
               "cout_moy": (float(self.cost[cell].mean()) if n else None), "rivage": (float(m["shore"][cell].mean()) if n else None)}
        self._c[key] = out; return out

    def nation_cells(self):
        """Taille (part de la terre) de la cellule geodesique de chaque nation face aux AUTRES nations : repere de « terre par nation »."""
        lab = np.full(self.m["land"].shape, -1, np.int32); H, W = lab.shape; q = collections.deque(); d = np.full((H, W), -1, np.int32)
        for i, s in enumerate(self.nat16):
            if s is not None and d[s[1], s[0]] < 0: d[s[1], s[0]] = 0; lab[s[1], s[0]] = i; q.append(s)
        while q:
            x, y = q.popleft()
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < W and 0 <= ny < H and self.m["land"][ny, nx] and d[ny, nx] < 0: d[ny, nx] = d[y, x] + 1; lab[ny, nx] = lab[y, x]; q.append((nx, ny))
        cnt = np.bincount(lab[lab >= 0].ravel(), minlength=len(self.nat16))
        return cnt / max(1, self.land_n), float((self.m["land"] & (lab < 0)).sum() / max(1, self.land_n))      # (parts par nation, part de terre SANS nation accessible par voie terrestre)
