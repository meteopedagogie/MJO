"""Moyennes quotidiennes 15°S-15°N du GFS (NOAA, archive publique AWS) : OLR, U850 et U200.

Vents : analyses de 00, 06, 12 et 18 UTC. OLR : moyenne prévue sur les 6 premières heures de
chacun de ces quatre cycles, soit la journée complète.
"""
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np

BASE = "https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{j:%Y%m%d}/{h:02d}/atmos/gfs.t{h:02d}z.pgrb2.1p00.{e}"
CYCLES = (0, 6, 12, 18)
LONGITUDES = np.arange(0, 360, 2.5)
CHAMPS = {"u850": ("anl", ":UGRD:850 mb:"), "u200": ("anl", ":UGRD:200 mb:"),
          "olr": ("f006", ":ULWRF:top of atmosphere:")}


def lire(url, octets=None, essais=4):
    for essai in range(essais):
        try:
            entetes = {"Range": f"bytes={octets}"} if octets else {}
            with urllib.request.urlopen(urllib.request.Request(url, headers=entetes), timeout=60) as r:
                return r.read()
        except OSError as e:
            if essai == essais - 1 or getattr(e, "code", None) in (403, 404):
                raise
            time.sleep(2 ** essai)


def message(url, motif):
    lignes = lire(url + ".idx").decode().splitlines()
    i = next(k for k, l in enumerate(lignes) if motif in l)
    fin = int(lignes[i + 1].split(":")[1]) - 1 if i + 1 < len(lignes) else ""
    return lire(url, f"{lignes[i].split(':')[1]}-{fin}")


def bande(grib):
    import eccodes
    g = eccodes.codes_new_from_message(grib)
    v = eccodes.codes_get_values(g).reshape(181, 360)  # 90°N à 90°S, 0° à 359°E
    eccodes.codes_release(g)
    lat = np.arange(90, -91, -1)
    zone = np.abs(lat) <= 15
    x = np.average(v[zone], axis=0, weights=np.cos(np.radians(lat[zone])))
    return np.interp(LONGITUDES, np.arange(361), np.append(x, x[0]))


def un_jour(jour):
    """{champ: 144 longitudes}, ou None si un des quatre cycles manque."""
    try:
        return {c: np.mean([bande(message(BASE.format(j=jour, h=h, e=e), motif)) for h in CYCLES], axis=0)
                for c, (e, motif) in CHAMPS.items()}
    except (OSError, StopIteration) as erreur:
        print(f"GFS {jour:%Y-%m-%d} : {type(erreur).__name__} {erreur}", file=sys.stderr)
        return None


def lire_jours(dates, taches=8):
    with ThreadPoolExecutor(taches) as groupe:
        return {j: v for j, v in zip(dates, groupe.map(un_jour, dates)) if v is not None}


if __name__ == "__main__":  # extraction d'une archive : gfs.py DEBUT FIN
    import pandas as pd
    r = lire_jours(pd.date_range(*sys.argv[1:3]), 32)
    np.savez_compressed("gfs.npz", dates=np.array(list(r), dtype="datetime64[D]"),
                        **{c: np.array([v[c] for v in r.values()], dtype="float32") for c in CHAMPS})
    print("GFS", len(r), "jours", min(r), max(r))
