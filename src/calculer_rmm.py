"""Mise à jour quotidienne : complète data/bandes/ puis recalcule data/rmm.csv.

Vents : moyenne des analyses du CEPMMT (IFS) et de la NOAA (GFS), disponibles jusqu'à la veille.
OLR : observations CBO de la NOAA, avec environ 4 jours de retard ; les derniers jours utilisent la
moyenne des deux modèles et sont marqués provisoires. Si un modèle manque, l'autre suffit.
Si une source est indisponible, les fichiers existants sont conservés et le code de sortie est 1.
"""
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

import cep
import gfs
import rmm

DONNEES = Path(__file__).resolve().parent.parent / "data"
OLR = "https://downloads.psl.noaa.gov/Datasets/cpc_blended_olr-2.5deg/olr.cbo-2.5deg.day.mean.nc"
LONGITUDES = np.arange(0, 360, 2.5)
MODELES = {"gfs": gfs, "cep": cep}
DECIMALES = {"olr": 1, **{f"{m}_{c}": d for m in MODELES for c, d in (("olr", 1), ("u850", 2), ("u200", 2))}}
RATTRAPAGE = 10  # jours récents où l'on cherche des analyses manquantes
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
        for attente in (60, 180, 300, None):  # le serveur répond parfois 504 le matin
            try:
                urllib.request.urlretrieve(OLR, fichier)
                break
            except OSError:
                if attente is None:
                    raise
                time.sleep(attente)
        with xr.open_dataset(fichier) as d:
            champ = d["olr"].rename(lat="latitude", lon="longitude").sel(time=slice(debut, None))
            b = bande(champ).transpose("time", "longitude").load()
    return completer(ancienne, tableau(b.time.values, b.values, "olr"))


def ajouter_modele(nom, bandes, modele, hier):
    """Ajoute les jours manquants d'un modèle, corrigés de son biais moyen."""
    voulus = pd.date_range(hier - pd.Timedelta(days=RATTRAPAGE - 1), hier)
    jours = MODELES[nom].lire_jours(voulus.difference(bandes[f"{nom}_u850"].index))
    for c in rmm.CHAMPS if jours else ():
        valeurs = np.array([v[c] for v in jours.values()]) + modele[f"biais_{nom}_{c}"]
        bandes[f"{nom}_{c}"] = completer(bandes[f"{nom}_{c}"], tableau(list(jours), valeurs, f"{nom}_{c}"))
    if bandes[f"{nom}_u850"].index[-1] < hier:
        raise ValueError(f"analyses incomplètes, dernier jour {bandes[f'{nom}_u850'].index[-1]:%Y-%m-%d}")


def moyenne_modeles(bandes, champ):
    """Moyenne des modèles disponibles chaque jour."""
    return pd.concat([bandes[f"{m}_{champ}"] for m in MODELES]).groupby(level=0).mean()


def charger_modele():
    with np.load(DONNEES / "modele_rmm.npz") as m:
        return dict(m)


def series_observees(bandes):
    """{champ: série quotidienne} : OLR observée puis moyenne des modèles, vents moyens des modèles."""
    prevue = moyenne_modeles(bandes, "olr")
    series = {"olr": pd.concat([bandes["olr"], prevue[prevue.index > bandes["olr"].index[-1]]]),
              "u850": moyenne_modeles(bandes, "u850"), "u200": moyenne_modeles(bandes, "u200")}
    dates = pd.date_range(max(b.index[0] for b in series.values()), min(b.index[-1] for b in series.values()))
    series = {c: b.reindex(dates).interpolate(limit=3) for c, b in series.items()}
    if any(b.isna().any(axis=None) for b in series.values()):
        raise ValueError("plus de 3 jours consécutifs manquants dans les données")
    return series


def calculer(bandes, modele):
    """RMM des jours où les vents et les 120 jours précédents sont disponibles."""
    fin_cbo, series = bandes["olr"].index[-1], series_observees(bandes)
    dates = series["olr"].index
    champs = {c: b.to_numpy() for c, b in series.items()}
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
    for nom in MODELES:
        try:
            ajouter_modele(nom, bandes, modele, hier)
        except Exception as e:
            erreurs.append(f"{nom.upper()} : {type(e).__name__} {e}")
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
    print("Dernier jour :", ", ".join(f"{c} {bandes[c].index[-1]:%Y-%m-%d}" for c in ("olr", "gfs_u850", "cep_u850")),
          f"| RMM {complet.index[-1]:%Y-%m-%d}")
    for e in erreurs:
        print("Échec,", e, file=sys.stderr)
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
