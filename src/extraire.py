"""Extrait les moyennes 15°S-15°N (jours x 144 longitudes) nécessaires au calcul du RMM.

Usage : extraire.py olr | vents_historiques | vents_recents DEBUT [FIN]
"""
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np

LON = np.arange(0, 360, 2.5)
OLR = "https://downloads.psl.noaa.gov/Datasets/cpc_blended_olr-2.5deg/olr.cbo-2.5deg.day.mean.nc"
HISTORIQUE = "gs://weatherbench2/datasets/era5/1959-2023_01_10-6h-64x32_equiangular_conservative.zarr"
ERA5 = "gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"


def bande(champ):
    """Moyenne 15°S-15°N pondérée par la surface, puis longitudes tous les 2,5°."""
    c = champ.sel(latitude=np.abs(champ.latitude) <= 15.01)
    c = c.weighted(np.cos(np.radians(c.latitude))).mean("latitude")
    n = c.sizes["longitude"]
    if n == 1440:  # 0,25° : moyenne de 10 points centrée sur chaque longitude
        c = c.roll(longitude=5, roll_coords=False).coarsen(longitude=10).mean()
        return c.assign_coords(longitude=LON)
    periodique = c.isel(longitude=[0]).assign_coords(longitude=[float(c.longitude[0]) + 360])
    import xarray as xr
    return xr.concat([c, periodique], "longitude").interp(longitude=LON)


def olr():
    import xarray as xr
    urllib.request.urlretrieve(OLR, "olr_source.nc")
    d = xr.open_dataset("olr_source.nc").rename(lat="latitude", lon="longitude")
    b = bande(d["olr"]).transpose("time", "longitude")
    np.savez_compressed("olr.npz", dates=b.time.values.astype("datetime64[D]"), olr=b.values)
    print(b.shape, b.time.values[-1], "NaN", int(np.isnan(b.values).sum()))


def vents_historiques():
    import xarray as xr
    d = xr.open_zarr(HISTORIQUE, storage_options={"token": "anon"})
    u = d["u_component_of_wind"].sel(level=[850, 200], time=slice("1990-06-01", "2022-12-31"))
    b = bande(u).transpose("time", "level", "longitude").compute()
    midi = b.sel(time=b.time.dt.hour == 12)
    j = b.resample(time="1D").mean()
    np.savez_compressed("vents_historiques.npz", dates=j.time.values.astype("datetime64[D]"),
                        u850=j.sel(level=850).values, u200=j.sel(level=200).values,
                        u850_12h=midi.sel(level=850).values, u200_12h=midi.sel(level=200).values)
    print(j.shape, j.time.values[-1], "NaN", int(np.isnan(j.values).sum()))


def vents_recents(debut, fin=None):
    """Un champ par jour, à 12 UTC : le fichier public est très volumineux."""
    import xarray as xr
    attributs = json.load(urllib.request.urlopen(f"https://storage.googleapis.com/{ERA5}/.zattrs", timeout=60))
    fin = fin or attributs["valid_time_stop_era5t"]
    d = xr.open_zarr(f"gs://{ERA5}", chunks=None, storage_options={"token": "anon"})
    dates = np.arange(np.datetime64(debut), np.datetime64(fin) + 1)

    def un_jour(jour):
        u = d["u_component_of_wind"].sel(time=jour + np.timedelta64(12, "h")).load()
        return bande(u.sel(level=[850, 200])).transpose("level", "longitude").values

    with ThreadPoolExecutor(8) as groupe:
        v = np.array(list(groupe.map(un_jour, dates)))
    np.savez_compressed(f"vents_{debut}.npz", dates=dates, u850_12h=v[:, 0], u200_12h=v[:, 1])
    print(v.shape, dates[-1], "NaN", int(np.isnan(v).sum()))


if __name__ == "__main__":
    globals()[sys.argv[1]](*sys.argv[2:])
