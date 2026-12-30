"""Mise à jour quotidienne : complète data/bandes/ puis recalcule data/rmm.csv.

Vents : analyses du GFS, disponibles jusqu'à la veille. OLR : produit CBO de la NOAA, qui a environ
4 jours de retard ; les derniers jours utilisent l'OLR du GFS et sont marqués provisoires.

Si une source est indisponible, les fichiers existants sont conservés et le code de sortie est 1.
"""
import sys
import tempfile
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

import gfs
import rmm

DONNEES = Path(__file__).resolve().parent.parent / "data"
OLR = "https://downloads.psl.noaa.gov/Datasets/cpc_blended_olr-2.5deg/olr.cbo-2.5deg.day.mean.nc"
LONGITUDES = np.arange(0, 360, 2.5)
DECIMALES = {"olr": 1, "olr_gfs": 1, "u850": 2, "u200": 2}
RATTRAPAGE = 10  # jours récents où l'on cherche des analyses du GFS manquantes
JOURS_REVISES = 30  # l'OLR récente est provisoire : on la relit chaque jour


def bande(champ):
    """Moyenne 15°S-15°N pondérée par la surface."""
    c = champ.sel(latitude=np.abs(champ.latitude) <= 15.01)
    return c.weighted(np.cos(np.radians(c.latitude))).mean("latitude")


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


def ajouter_gfs(bandes, modele, hier):
    """Ajoute les jours manquants du GFS, corrigés de son biais moyen."""
    voulus = pd.date_range(hier - pd.Timedelta(days=RATTRAPAGE - 1), hier)
    jours = gfs.lire_jours(voulus.difference(bandes["u850"].index))
    if jours:
        for nom, champ in (("u850", "u850"), ("u200", "u200"), ("olr_gfs", "olr")):
            valeurs = np.array([v[champ] for v in jours.values()]) + modele[f"biais_{champ}"]
            bandes[nom] = completer(bandes[nom], tableau(list(jours), valeurs, nom))
    if bandes["u850"].index[-1] < hier:
        raise ValueError(f"analyses incomplètes, dernier jour {bandes['u850'].index[-1]:%Y-%m-%d}")


def charger_modele():
    with np.load(DONNEES / "modele_rmm.npz") as m:
        return dict(m)


def calculer(bandes, modele):
    """RMM des jours où les vents et les 120 jours précédents sont disponibles."""
    fin_cbo = bandes["olr"].index[-1]
    olr = pd.concat([bandes["olr"], bandes["olr_gfs"][bandes["olr_gfs"].index > fin_cbo]])
    series = {"olr": olr, "u850": bandes["u850"], "u200": bandes["u200"]}
    dates = pd.date_range(max(b.index[0] for b in series.values()), min(b.index[-1] for b in series.values()))
    champs = {c: b.reindex(dates).interpolate(limit=3).to_numpy() for c, b in series.items()}
    if any(np.isnan(x).any() for x in champs.values()):
        raise ValueError("plus de 3 jours consécutifs manquants dans les données")
    r = pd.DataFrame(rmm.calculer(champs, dates.dayofyear, modele), index=dates, columns=["rmm1", "rmm2"]).dropna()
    r["phase"], r["amplitude"] = rmm.phases(r.to_numpy()), np.hypot(r["rmm1"], r["rmm2"])
    r["provisoire"] = (r.index > fin_cbo).astype(int)
    if r.empty or r["amplitude"].max() > 6:
        raise ValueError("résultat absent ou amplitude invraisemblable")
    r.index.name = "date"
    return r.round(4)


def lire_rmm():
    return pd.read_csv(DONNEES / "rmm.csv", index_col=0, parse_dates=True)


def main():
    bandes, modele, erreurs = {c: lire_bande(c) for c in DECIMALES}, charger_modele(), []
    hier = pd.Timestamp.now("UTC").tz_localize(None).normalize() - pd.Timedelta(days=1)
    try:
        bandes["olr"] = nouvelle_olr(bandes["olr"])
    except Exception as e:  # réseau, format : on garde les données de la veille
        erreurs.append(f"OLR : {type(e).__name__} {e}")
    try:
        ajouter_gfs(bandes, modele, hier)
    except Exception as e:
        erreurs.append(f"GFS : {type(e).__name__} {e}")
    try:
        r = calculer(bandes, modele)
    except ValueError as e:
        print(f"Échec, fichiers conservés : {e}", file=sys.stderr)
        return 1
    for c, b in bandes.items():
        b.to_csv(DONNEES / "bandes" / f"{c}.csv", date_format="%Y-%m-%d")
    complet = completer(lire_rmm(), r)
    complet = complet.astype({"phase": int, "provisoire": int})
    complet.to_csv(DONNEES / "rmm.csv", date_format="%Y-%m-%d")
    print("Dernier jour :", ", ".join(f"{c} {b.index[-1]:%Y-%m-%d}" for c, b in bandes.items()),
          f"| RMM {complet.index[-1]:%Y-%m-%d}")
    for e in erreurs:
        print("Échec,", e, file=sys.stderr)
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
