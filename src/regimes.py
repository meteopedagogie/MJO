"""Régime de temps euro-atlantique du jour (hiver : novembre à mars) à partir du géopotentiel à 500 hPa.

Quatre régimes : NAO+, NAO−, blocage scandinave, dorsale atlantique. Modèle construit par
apprendre_regimes.py (EOF et k-moyennes sur les hivers 1979-2024).
"""
import sys

import numpy as np
import pandas as pd

import z500
from calculer_rmm import DONNEES

NOMS = ("NAO+", "NAO−", "Blocage scandinave", "Dorsale atlantique")
HIVER, RATTRAPAGE = (11, 12, 1, 2, 3), 10
ORIGINE = pd.Timestamp("1979-01-01")
FICHIER, CARTE = DONNEES / "regimes.csv", DONNEES / "z500_dernier.npz"


def saison(dates):
    t = 2 * np.pi * np.outer(dates.dayofyear, (1, 2, 3)) / 365.25
    return np.hstack([np.ones((len(dates), 1)), np.stack([np.cos(t), np.sin(t)], axis=2).reshape(len(dates), 6)])


def poids():
    return np.sqrt(np.cos(np.radians(z500.LATITUDES)))[:, None] * np.ones(len(z500.LONGITUDES))


def anomalies(z, dates, m):
    """Écart au cycle saisonnier 1991-2020, sans la hausse moyenne liée au réchauffement."""
    normale = (saison(dates) @ m["saison"]).reshape(z.shape)
    annees = np.asarray((dates - ORIGINE).days) / 365.25
    return z - normale - np.polyval(m["tendance"], annees)[:, None, None]


def classer(a, m):
    """(numéro du régime, corrélation avec sa carte type) pour chaque jour."""
    x = (a * poids()).reshape(len(a), -1)
    pc = (x - m["moyenne"]) @ m["eof"].T
    regime = ((pc[:, None] - m["centres"]) ** 2).sum(axis=2).argmin(axis=1)
    types = (m["centres"] @ m["eof"] + m["moyenne"])[regime]
    centre = lambda v: v - v.mean(axis=1, keepdims=True)
    x, types = centre(x), centre(types)
    return regime, (x * types).sum(axis=1) / np.sqrt((x ** 2).sum(axis=1) * (types ** 2).sum(axis=1))


def charger_modele():
    with np.load(DONNEES / "modele_regimes.npz") as f:
        return dict(f)


def lire_regimes():
    return pd.read_csv(FICHIER, index_col=0, parse_dates=True)


def main():
    m, ancien = charger_modele(), lire_regimes()
    hier = pd.Timestamp.now("UTC").tz_localize(None).normalize() - pd.Timedelta(days=1)
    voulus = pd.date_range(hier - pd.Timedelta(days=RATTRAPAGE - 1), hier).difference(ancien.index)
    if len(voulus):
        sources = [(z500.lire_jours(z500.jour_gfs, voulus), m["biais_gfs"]), (z500.lire_jours(z500.jour_cep, voulus), m["biais_cep"])]
        cartes = {j: np.mean([r[j] + b for r, b in sources if j in r], axis=0) for j in voulus if any(j in r for r, _ in sources)}
        if cartes:
            dates = pd.DatetimeIndex(cartes)
            a = anomalies(np.array(list(cartes.values())), dates, m)
            regime, accord = classer(a, m)
            nouveau = pd.DataFrame({"regime": regime, "accord": accord.round(3)}, index=dates)
            complet = pd.concat([ancien, nouveau]).sort_index()
            complet.index.name = "date"
            complet.to_csv(FICHIER, date_format="%Y-%m-%d")
            np.savez_compressed(CARTE, date=np.datetime64(dates[-1], "D"), anomalie=a[-1].astype("float32"))
            ancien = complet
    d = ancien.iloc[-1]
    print(f"Régime du {ancien.index[-1]:%Y-%m-%d} : {NOMS[int(d.regime)]} (accord {d.accord:.2f})")
    return 0 if ancien.index[-1] >= hier else 1


if __name__ == "__main__":
    sys.exit(main())
