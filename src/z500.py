"""Géopotentiel à 500 hPa sur l'Atlantique Nord et l'Europe, chaque jour à 12 UTC, en mètres.

Grille : 20°N à 80°N, 90°O à 40°E, tous les 2,5°.
Historique : ERA5 (copie publique WeatherBench 2). Suivi : analyses du CEPMMT (IFS) et de la NOAA (GFS).
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from cep import BASE as CEP
from gfs import BASE as GFS
from gfs import lire

LATITUDES, LONGITUDES = np.arange(20, 80.1, 2.5), np.arange(-90, 40.1, 2.5)
ERA5 = "gs://weatherbench2/datasets/era5/1959-2023_01_10-6h-240x121_equiangular_with_poles_conservative.zarr"


def interpoler(champ, lat, lon):
    """Interpolation bilinéaire d'un champ global (lat décroissantes ou croissantes, lon 0-360) vers la grille."""
    from scipy.interpolate import RegularGridInterpolator
    if lat[0] > lat[-1]:
        lat, champ = lat[::-1], champ[::-1]
    lon, champ = np.append(lon, lon[0] + 360), np.concatenate([champ, champ[:, :1]], axis=1)
    y, x = np.meshgrid(LATITUDES, LONGITUDES % 360, indexing="ij")
    return RegularGridInterpolator((lat, lon), champ)((y, x))


def decoder(grib):
    import eccodes
    g = eccodes.codes_new_from_message(grib)
    ni, nj = eccodes.codes_get(g, "Ni"), eccodes.codes_get(g, "Nj")
    v = eccodes.codes_get_values(g).reshape(nj, ni)
    premiere = eccodes.codes_get(g, "longitudeOfFirstGridPointInDegrees") % 360
    eccodes.codes_release(g)
    v = np.roll(v, int(round(premiere / (360 / ni))), axis=1)
    return interpoler(v, 90 - np.arange(nj) * 180 / (nj - 1), np.arange(ni) * 360 / ni)


def jour_gfs(j):
    url = GFS.format(j=j, h=12, e="anl")
    lignes = lire(url + ".idx").decode().splitlines()
    i = next(k for k, l in enumerate(lignes) if ":HGT:500 mb:" in l)
    return decoder(lire(url, f"{lignes[i].split(':')[1]}-{int(lignes[i + 1].split(':')[1]) - 1}"))


def jour_cep(j):
    base = CEP.format(j=j, h=12, e=0, f="oper")
    for ligne in lire(base + ".index").decode().splitlines():
        m = json.loads(ligne)
        if m["param"] == "gh" and m.get("levelist") == "500":
            return decoder(lire(base + ".grib2", f"{m['_offset']}-{m['_offset'] + m['_length'] - 1}"))
    raise ValueError("Z500 absent")


def lire_jours(lecteur, dates, taches=8):
    def essai(j):
        try:
            return lecteur(j)
        except (OSError, ValueError, StopIteration) as e:
            print(f"Z500 {lecteur.__name__} {j:%Y-%m-%d} : {type(e).__name__} {e}", file=sys.stderr)
    with ThreadPoolExecutor(taches) as groupe:
        return {j: v for j, v in zip(dates, groupe.map(essai, dates)) if v is not None}


def sauver(nom, dates, z):
    np.savez_compressed(nom, dates=np.array(dates, dtype="datetime64[D]"), z=np.round((np.asarray(z) - 5500) * 10).astype("int16"))
    print(nom, len(dates), dates[0], dates[-1], float(np.mean(z).round(1)), flush=True)


if __name__ == "__main__":  # extraction de l'historique
    import xarray as xr
    d = xr.open_zarr(ERA5, storage_options={"token": "anon"})["geopotential"].sel(level=500)
    d = d.sel(time=slice("1979-01-01", "2022-12-31"))
    d = d.isel(time=d.time.dt.hour.values == 12).transpose("time", "latitude", "longitude")
    z = []
    for annee, bloc in d.groupby("time.year"):
        v = bloc.compute().values / 9.80665
        z += [interpoler(c, d.latitude.values, d.longitude.values) for c in v]
    sauver("z500_era5.npz", d.time.values.astype("datetime64[D]"), z)
    for nom, lecteur, debut in (("gfs", jour_gfs, "2022-01-01"), ("cep", jour_cep, "2025-02-15")):
        r = lire_jours(lecteur, pd.date_range(debut, sys.argv[1]), 24)
        sauver(f"z500_{nom}.npz", list(r), list(r.values()))
