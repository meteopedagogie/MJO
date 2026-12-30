"""Séries longues utilisées pour l'apprentissage et l'évaluation (extraits et fichier du BoM, hors dépôt)."""
import numpy as np
import pandas as pd

import rmm
from calculer_rmm import LONGITUDES, moyenne_modeles

VENTS = ("u850", "u200")
DEBUT_CEP = "2025-02-15"  # archive continue à partir de cette date


def table(source, champ):
    return pd.DataFrame(source[champ], index=pd.DatetimeIndex(source["dates"], name="date"), columns=LONGITUDES)


def lire_bom(fichier):
    """RMM officiel, depuis le fichier téléchargé à la main."""
    b = pd.read_csv(fichier, skiprows=2, sep=r"\s+", header=None, usecols=range(5))
    b.index = pd.to_datetime(dict(year=b[0], month=b[1], day=b[2]))
    return b[[3, 4]].where(b[3].abs() < 100)


def charger(dossier):
    """({champ: série depuis 1991}, biais des modèles, champs corrigés, OLR observée)."""
    era5, gfs = np.load(dossier / "vents_historiques.npz"), np.load(dossier / "gfs.npz")
    cep = np.load(dossier / "cep.npz")
    olr_cbo = table(np.load(dossier / "olr.npz"), "olr").asfreq("D").interpolate(limit_direction="both")
    olr_gfs = table(gfs, "olr")
    fin_cbo, dates = olr_cbo.index[-1], pd.date_range("1991-01-01", olr_gfs.index[-1])

    # Vents : ERA5 jusqu'en 2022. Biais du GFS en 2023 par rapport à ERA5 (relevé de 12 UTC, ramené à
    # la moyenne quotidienne) ; pour l'OLR, par rapport au CBO.
    era5_12h = np.load(dossier / "vents_2022-12-01.npz")
    biais, corriges = {}, {}
    for c in rmm.CHAMPS:
        if c == "olr":
            reference = olr_cbo
        else:
            diurne = (table(era5, c) - table(era5, f"{c}_12h"))["2014":].mean()
            reference = table(era5_12h, f"{c}_12h") + diurne
        biais[f"gfs_{c}"] = (reference - table(gfs, c)).loc["2023"].mean()
        corriges[f"gfs_{c}"] = table(gfs, c) + biais[f"gfs_{c}"]
        reference = olr_cbo if c == "olr" else corriges[f"gfs_{c}"]
        biais[f"cep_{c}"] = (reference - table(cep, c)).loc[DEBUT_CEP:"2025"].mean()
        corriges[f"cep_{c}"] = (table(cep, c) + biais[f"cep_{c}"])[DEBUT_CEP:].dropna()

    series = {c: pd.concat([table(era5, c)[:"2022"], moyenne_modeles(corriges, c)["2023":]]) for c in VENTS}
    series["olr"] = pd.concat([olr_cbo, moyenne_modeles(corriges, "olr")[fin_cbo + pd.Timedelta(days=1):]])
    return {c: series[c].reindex(dates) for c in rmm.CHAMPS}, biais, corriges, olr_cbo
