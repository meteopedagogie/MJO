"""Compare les prévisions archivées aux observations, jour après jour."""
import re

import numpy as np
import pandas as pd

import rmm
from calculer_rmm import DONNEES
from prevoir import ARCHIVE, lire

ECHEANCES = (5, 10, 14)
NOMS = {"cep": "CEPMMT", "gefs": "NOAA"}


def comparer_archive(observe):
    """Une ligne par modèle, run et échéance dont le jour est observé."""
    lignes = []
    for f in sorted(ARCHIVE.glob("*/*.csv")):
        date, nom = re.fullmatch(r"(\d{4}-\d\d-\d\d)_(\w+)", f.stem).groups()
        if nom not in NOMS:
            continue
        run = pd.Timestamp(date)
        v = lire(nom, run)
        for k, jour in enumerate(pd.date_range(run, periods=v.shape[1])):
            if jour not in observe.index:
                continue
            o, m = observe.loc[jour, ["rmm1", "rmm2"]].to_numpy(float), v[:, k].mean(axis=0)
            amplitudes = np.hypot(*v[:, k].T)
            lignes.append((nom, run, k, jour, *m, np.hypot(*(m - o)), np.median(amplitudes), np.hypot(*o),
                           (amplitudes >= 1).mean(), int(rmm.phases(m[None])[0]), int(rmm.phases(o[None])[0])))
    return pd.DataFrame(lignes, columns=("modele run echeance jour rmm1 rmm2 erreur amplitude amplitude_observee "
                                         "probabilite_active phase phase_observee").split())


def bilan(suivi, jours=60):
    """Erreur quadratique des `jours` derniers jours, à côté de l'erreur habituelle du modèle."""
    habituelle = pd.read_csv(DONNEES / "scores_previsions.csv").set_index(["modele", "jour"])["erreur"]
    if suivi.empty:
        return pd.DataFrame()
    recent, lignes = suivi[suivi["jour"] > suivi["jour"].max() - pd.Timedelta(days=jours)], []
    for k in ECHEANCES:
        for nom in NOMS:
            s = recent[(recent["modele"] == nom) & (recent["echeance"] == k)]
            if len(s):
                lignes.append((k, nom, len(s), np.sqrt((s["erreur"] ** 2).mean()), habituelle[nom, k]))
    return pd.DataFrame(lignes, columns="echeance modele cas erreur habituelle".split())
