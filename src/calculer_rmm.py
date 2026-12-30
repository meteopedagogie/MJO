"""Mise à jour quotidienne : complète data/bandes/ puis recalcule data/rmm.csv.

Si une source est indisponible, les fichiers existants sont conservés et le code de sortie est 1.
"""
import json
import sys
import tempfile
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

import rmm

DONNEES = Path(__file__).resolve().parent.parent / "data"
OLR = "https://downloads.psl.noaa.gov/Datasets/cpc_blended_olr-2.5deg/olr.cbo-2.5deg.day.mean.nc"
ERA5 = "gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"
LONGITUDES = np.arange(0, 360, 2.5)
DECIMALES = {"olr": 1, "u850": 2, "u200": 2}
JOURS_REVISES = 30  # l'OLR récente est provisoire : on la relit chaque jour


def bande(champ):
    """Moyenne 15°S-15°N pondérée par la surface, longitudes tous les 2,5°."""
    c = champ.sel(latitude=np.abs(champ.latitude) <= 15.01)
    c = c.weighted(np.cos(np.radians(c.latitude))).mean("latitude")
    if c.sizes["longitude"] == 1440:
        c = c.roll(longitude=5, roll_coords=False).coarsen(longitude=10).mean()
    return c


def lire_bande(nom):
    return pd.read_csv(DONNEES / "bandes" / f"{nom}.csv", index_col=0, parse_dates=True)


def tableau(dates, valeurs, nom):
    return pd.DataFrame(np.asarray(valeurs), index=pd.DatetimeIndex(dates, name="date"),
                        columns=[str(x) for x in LONGITUDES]).round(DECIMALES[nom])


def completer(ancien, nouveau):
    """Ajoute les nouveaux jours et remplace ceux qui ont été révisés."""
    nouveau = nouveau.dropna()
    return pd.concat([ancien[~ancien.index.isin(nouveau.index)], nouveau]).sort_index()


def nouvelle_olr(ancienne):
    import xarray as xr
    debut = ancienne.index[-1] - pd.Timedelta(days=JOURS_REVISES)
    with tempfile.TemporaryDirectory() as dossier:  # fichier d'environ 450 Mo
        fichier = Path(dossier) / "olr.nc"
        urllib.request.urlretrieve(OLR, fichier)
        with xr.open_dataset(fichier) as d:
            champ = d["olr"].rename(lat="latitude", lon="longitude").sel(time=slice(debut, None))
            b = bande(champ).transpose("time", "longitude").load()
    return completer(ancienne, tableau(b.time.values, b.values, "olr"))


def nouveaux_vents(u850, u200):
    """Un champ par jour, à 12 UTC. Seuls les jours manquants sont téléchargés."""
    import xarray as xr
    adresse = f"https://storage.googleapis.com/{ERA5}/.zattrs"
    fin = json.load(urllib.request.urlopen(adresse, timeout=60))["valid_time_stop_era5t"]
    dates = pd.date_range(u850.index[-1] + pd.Timedelta(days=1), fin)
    if dates.empty:
        return u850, u200
    d = xr.open_zarr(f"gs://{ERA5}", chunks=None, storage_options={"token": "anon"})
    v = np.array([bande(d["u_component_of_wind"].sel(time=j + pd.Timedelta(hours=12)).load()
                        .sel(level=[850, 200])).transpose("level", "longitude").values for j in dates])
    return completer(u850, tableau(dates, v[:, 0], "u850")), completer(u200, tableau(dates, v[:, 1], "u200"))


def charger_modele():
    m = np.load(DONNEES / "modele_rmm.npz")
    return {"eof": m["eof"], "ecart_type": m["ecart_type"], "rotation": m["rotation"],
            "saison": {c: m[f"saison_{c}"] for c in rmm.CHAMPS},
            "echelle": {c: float(m[f"echelle_{c}"]) for c in rmm.CHAMPS}}


def calculer(bandes, modele):
    """RMM des jours où les trois champs et les 120 jours précédents sont disponibles."""
    debut = max(b.index[0] for b in bandes.values())
    fin = min(b.index[-1] for b in bandes.values())
    dates = pd.date_range(debut, fin)
    champs = {c: b.reindex(dates).interpolate(limit=3).to_numpy() for c, b in bandes.items()}
    if any(np.isnan(x).any() for x in champs.values()):
        raise ValueError("plus de 3 jours consécutifs manquants dans les données")
    valeurs = rmm.projeter(champs, dates.dayofyear, modele)
    r = pd.DataFrame(valeurs, index=dates, columns=["rmm1", "rmm2"]).dropna()
    r["phase"] = rmm.phases(r.to_numpy())
    r["amplitude"] = np.hypot(r["rmm1"], r["rmm2"])
    if r.empty or r["amplitude"].max() > 6:
        raise ValueError("résultat absent ou amplitude invraisemblable")
    r.index.name = "date"
    return r.round(4)


def lire_rmm():
    return pd.read_csv(DONNEES / "rmm.csv", index_col=0, parse_dates=True)


def main():
    bandes, erreurs = {c: lire_bande(c) for c in rmm.CHAMPS}, []
    try:
        bandes["olr"] = nouvelle_olr(bandes["olr"])
    except Exception as e:  # réseau, format : on garde les données de la veille
        erreurs.append(f"OLR : {type(e).__name__} {e}")
    try:
        bandes["u850"], bandes["u200"] = nouveaux_vents(bandes["u850"], bandes["u200"])
    except Exception as e:
        erreurs.append(f"vents : {type(e).__name__} {e}")
    try:
        r = calculer(bandes, charger_modele())
    except ValueError as e:
        print(f"Échec, fichiers conservés : {e}", file=sys.stderr)
        return 1
    for c, b in bandes.items():
        b.to_csv(DONNEES / "bandes" / f"{c}.csv", date_format="%Y-%m-%d")
    complet = completer(lire_rmm(), r)
    complet["phase"] = complet["phase"].astype(int)
    complet.to_csv(DONNEES / "rmm.csv", date_format="%Y-%m-%d")
    print("Dernier jour :", ", ".join(f"{c} {b.index[-1]:%Y-%m-%d}" for c, b in bandes.items()),
          f"| RMM {complet.index[-1]:%Y-%m-%d}")
    for e in erreurs:
        print("Échec,", e, file=sys.stderr)
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
