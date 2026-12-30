"""Construit data/modele_rmm.npz et data/rmm.csv, et teste le calcul contre le RMM du BoM.

Usage : apprendre.py DOSSIER_EXTRAITS FICHIER_RMM_DU_BOM
DOSSIER_EXTRAITS contient olr.npz et vents_historiques.npz (branche donnees-recalcul, produits par
extraire.py), gfs.npz (branche donnees-gfs, gfs.py) et cep.npz (branche donnees-cep, cep.py). Le fichier du BoM se télécharge
à la main et ne doit pas être déposé dans ce dépôt.

Périodes : EOF 1991-2013, coefficients 2014-2019, biais du GFS 2023,
biais du CEPMMT 2025 par rapport au GFS corrigé (OLR : par rapport au CBO), tests 2020-2022 et 2024-2026.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import rmm
from calculer_rmm import DECIMALES, DONNEES, LONGITUDES, moyenne_modeles

VENTS = ("u850", "u200")
DEBUT_CEP = "2025-02-15"  # archive continue à partir de cette date
dossier, fichier_bom = Path(sys.argv[1]), sys.argv[2]


def table(source, champ):
    return pd.DataFrame(source[champ], index=pd.DatetimeIndex(source["dates"], name="date"), columns=LONGITUDES)


b = pd.read_csv(fichier_bom, skiprows=2, sep=r"\s+", header=None, usecols=range(5))
b.index = pd.to_datetime(dict(year=b[0], month=b[1], day=b[2]))
bom = b[[3, 4]].where(b[3].abs() < 100)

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

champs = {c: series[c].reindex(dates).to_numpy() for c in rmm.CHAMPS}
jour, annee, cible = dates.dayofyear, np.asarray(dates.year), bom.reindex(dates).to_numpy()
modele = rmm.apprendre_eof(champs, jour, annee < 2014)
modele["coefficients"] = rmm.apprendre_coefficients(champs, jour, cible, (annee >= 2014) & (annee < 2020), modele)
r = rmm.calculer(champs, jour, modele)

print(pd.DataFrame({nom: rmm.comparer(r[m], cible[m]) for nom, m in {
    "test 2020-2022": (annee >= 2020) & (annee < 2023),
    "test 2024-2026": (annee >= 2024) & np.asarray(dates <= fin_cbo),
    "dont 2026": (annee == 2026) & np.asarray(dates <= fin_cbo)}.items()}).round(3).to_string())

np.savez_compressed(DONNEES / "modele_rmm.npz", **modele, **{f"biais_{c}": v.to_numpy() for c, v in biais.items()})
sortie = pd.DataFrame(r, index=dates, columns=["rmm1", "rmm2"]).dropna()
sortie["phase"], sortie["amplitude"] = rmm.phases(sortie.to_numpy()), np.hypot(sortie["rmm1"], sortie["rmm2"])
sortie["provisoire"] = (sortie.index > fin_cbo).astype(int)
sortie.index.name = "date"
sortie.round(4).to_csv(DONNEES / "rmm.csv", date_format="%Y-%m-%d")
debut = "2026-07-01"
for nom, t in {"olr": olr_cbo, **corriges}.items():
    t[debut:].round(DECIMALES[nom]).to_csv(DONNEES / "bandes" / f"{nom}.csv", date_format="%Y-%m-%d")
