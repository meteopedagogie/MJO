"""Prévisions passées du GEFS version 12, une par semaine (mercredi), 11 scénarios, 35 jours.

2000-2019 : rejeux de la NOAA (archive publique AWS). Depuis octobre 2020 : prévisions réelles.
Écrit gefs_AAAA.npz : dates de départ, moyenne des scénarios (jours, [OLR, U850, U200], 144 longitudes) et écart de chaque
scénario à cette moyenne, en RMM. La conversion en RMM étant linéaire, cela suffit pour corriger les biais ensuite.

Usage : rejeux.py ANNEE [ANNEE...]
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import previsions
import rmm
from calculer_rmm import charger_modele
from gfs import lire
from prevoir import convertir

BASE = "https://noaa-gefs-retrospective.s3.amazonaws.com/GEFSv12/reforecast/{j:%Y}/{j:%Y%m%d}00/{m}/Days%3A{p}/{v}_{j:%Y%m%d}00_{m}.grib2"
SCENARIOS, JOURS = ("c00", *(f"p{n:02d}" for n in range(1, 11))), 35
FICHIERS = [("1-10", "ulwrf_tatm"), ("1-10", "ugrd_pres"), ("1-10", "ugrd_pres_abv700mb"), ("10-35", "ulwrf_tatm"), ("10-35", "ugrd_pres")]


def bande(grib):
    """Moyenne 15°S-15°N, longitudes tous les 2,5° ; grilles de 0,25° ou 0,5°."""
    import eccodes
    g = eccodes.codes_new_from_message(grib)
    lire_cle = lambda c: eccodes.codes_get(g, c)
    ni, nj = lire_cle("Ni"), lire_cle("Nj")
    lat = np.linspace(lire_cle("latitudeOfFirstGridPointInDegrees"), lire_cle("latitudeOfLastGridPointInDegrees"), nj)
    assert lire_cle("longitudeOfFirstGridPointInDegrees") == 0 and ni in (720, 1440), ni
    v = eccodes.codes_get_values(g).reshape(nj, ni)
    eccodes.codes_release(g)
    zone, n = np.abs(lat) <= 15.01, ni // 144
    x = np.average(v[zone], axis=0, weights=np.cos(np.radians(lat[zone])))
    return np.roll(x, n // 2).reshape(144, n).mean(axis=1)


def place(champ, niveau, echeance):
    """(jour, rang du champ) d'un message utile, sinon None. Vents : 00 UTC (3 h le premier jour) et 12 UTC ; OLR : moyennes de 6 heures."""
    if champ == "ULWRF":
        debut, fin = (int(h) for h in echeance.split()[0].split("-"))
        return (debut // 24, 0) if fin - debut == 6 and debut % 6 == 0 else None
    if niveau in ("850 mb", "200 mb") and echeance.endswith("hour fcst"):
        h = int(echeance.split()[0])
        if h == 3 or (h % 12 == 0 and h < 24 * JOURS):
            return h // 24, 1 if niveau == "850 mb" else 2
    return None


def un_scenario(tache):
    run, m = tache
    r, compte = np.zeros((JOURS, 3, 144)), np.zeros((JOURS, 3), int)
    for p, v in FICHIERS:
        url = BASE.format(j=run, m=m, p=p, v=v)
        lignes = lire(url + ".idx").decode().splitlines()
        for i, l in enumerate(lignes):
            c = l.split(":")
            ou = place(c[3], c[4], c[5]) if c[3] in ("ULWRF", "UGRD") else None
            if ou:
                fin = int(lignes[i + 1].split(":")[1]) - 1 if i + 1 < len(lignes) else ""
                r[ou] += bande(lire(url, f"{c[1]}-{fin}"))
                compte[ou] += 1
    if (compte != [4, 2, 2]).any():
        raise ValueError(f"{run:%Y-%m-%d} {m} : champs manquants")
    return (r / compte[..., None]).astype("float32")


def ecarts_rmm(x, run, modele):
    """Écart de chaque scénario à la moyenne, en RMM."""
    avant = pd.date_range(end=run - pd.Timedelta(days=1), periods=120)
    nul = {c: pd.DataFrame(np.zeros((120, 144)), index=avant) for c in rmm.CHAMPS}
    r = convertir(x.astype(float), run, nul, modele, np.zeros((JOURS, 3, 144)))
    return r - r.mean(axis=0)


def main(annees):
    modele = charger_modele()
    with ProcessPoolExecutor(12) as groupe:
        for annee in map(int, annees):
            runs = [d for d in pd.date_range(f"{annee}-01-01", f"{annee}-12-31", freq="W-WED") if d.year < 2020 or pd.Timestamp("2020-10-01") <= d < pd.Timestamp("2025-03-01")]
            gardes, moyennes, ecarts = [], [], []
            for run in runs:
                try:
                    x = np.array(list(groupe.map(un_scenario, [(run, m) for m in SCENARIOS]))) if annee < 2020 else previsions.lire_gefs(run, list(range(11)), 48)
                except Exception as e:
                    print(f"{run:%Y-%m-%d} : {type(e).__name__} {e}", file=sys.stderr, flush=True)
                    continue
                gardes.append(run)
                moyennes.append(x.mean(axis=0).astype("float16"))
                ecarts.append(ecarts_rmm(x, run, modele).astype("float16"))
                print(f"{run:%Y-%m-%d}", x.mean(axis=(0, 1, 3)).round(1), np.std(ecarts[-1][:, 14]).round(2), flush=True)
            np.savez_compressed(f"gefs_{annee}.npz", runs=np.array(gardes, dtype="datetime64[D]"), moyenne=np.array(moyennes), ecarts=np.array(ecarts))
            print(annee, len(gardes), "sur", len(runs), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
