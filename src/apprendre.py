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
from calculer_rmm import DECIMALES, DONNEES
from historique import charger, lire_bom

dossier, fichier_bom = Path(sys.argv[1]), sys.argv[2]
bom = lire_bom(fichier_bom)
series, biais, corriges, olr_cbo = charger(dossier)
fin_cbo, dates = olr_cbo.index[-1], series["olr"].index
champs = {c: series[c].to_numpy() for c in rmm.CHAMPS}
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
