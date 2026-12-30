"""Modèle statistique indépendant : régression sur le RMM observé des jours 0, -1, -2, -5 et -10."""
import numpy as np
import pandas as pd

DECALAGES, ECHEANCES, FIN_APPRENTISSAGE = (0, 1, 2, 5, 10), 35, "2024-12-31"


def predicteurs(observe, dates):
    t = 2 * np.pi * dates.dayofyear.to_numpy() / 365.25
    r = observe[["rmm1", "rmm2"]]
    passe = [r.reindex(dates - pd.Timedelta(days=d)).to_numpy() for d in DECALAGES]
    return np.hstack([np.ones((len(dates), 1)), np.cos(t)[:, None], np.sin(t)[:, None], *passe])


def apprendre(observe, penalite=20.0):
    dates = pd.date_range(observe.index[0], FIN_APPRENTISSAGE)
    x, coefficients = predicteurs(observe, dates), []
    for k in range(1, ECHEANCES + 1):
        y = observe[["rmm1", "rmm2"]].reindex(dates + pd.Timedelta(days=k)).to_numpy()
        ok = np.isfinite(x).all(axis=1) & np.isfinite(y).all(axis=1) & (dates + pd.Timedelta(days=k) <= FIN_APPRENTISSAGE)
        coefficients.append(np.linalg.solve(x[ok].T @ x[ok] + penalite * np.eye(x.shape[1]), x[ok].T @ y[ok]))
    return np.array(coefficients)


def prevoir(observe, dernier, coefficients):
    """RMM prévu pour les 35 jours qui suivent `dernier`, dernier jour observé."""
    x = predicteurs(observe, pd.DatetimeIndex([dernier]))[0]
    return np.einsum("j,kji->ki", x, coefficients)
