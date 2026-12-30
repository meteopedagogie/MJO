"""Prévision quotidienne du RMM : calcule et archive les scénarios du CEPMMT et du GEFS.

Chaque scénario est corrigé du biais moyen de son modèle, qui dépend de l'échéance
(data/biais_previsions.npz), puis converti en RMM avec les 120 jours précédents.
Archive : data/previsions/AAAA/AAAA-MM-JJ_modele.csv (date du run).
"""
import sys

import numpy as np
import pandas as pd

import previsions
import rmm
from calculer_rmm import DECIMALES, DONNEES, charger_modele, lire_bande, series_observees

ARCHIVE = DONNEES / "previsions"
POIDS_CEP = 0.75  # meilleur compromis sur 91 prévisions passées (mars 2025 à novembre 2026)
FIABLE = 14       # au-delà, la probabilité de MJO active ne vaut pas mieux que la climatologie
# Le GEFS n'atteint 35 jours que dans la nuit suivante : on prend le run de la veille.
RUNS = {"cep": (0, 1), "gefs": (1, 2)}


def convertir(x, run, series, modele, biais):
    """(scénarios, jours, 3 champs, 144) -> RMM (scénarios, jours, 2)."""
    m, n = x.shape[:2]
    jours, avant = pd.date_range(run, periods=n), pd.date_range(end=run - pd.Timedelta(days=1), periods=120)
    base, morceaux = rmm.base_saisonniere(jours.dayofyear), []
    for i, c in enumerate(rmm.CHAMPS):
        passe = series[c].loc[avant].to_numpy() - rmm.base_saisonniere(avant.dayofyear) @ modele[f"saison_{c}"]
        futur = x[:, :, i] + biais[:n, i] - base @ modele[f"saison_{c}"]
        tout = np.concatenate([np.broadcast_to(passe, (m, 120, 144)), futur], axis=1)
        cumul = np.concatenate([np.zeros((m, 1, 144)), np.cumsum(tout, axis=1)], axis=1)
        lent = (cumul[:, 120:120 + n] - cumul[:, :n]) / 120
        morceaux.append((futur - lent) / modele[f"echelle_{c}"])
    z = np.concatenate(morceaux, axis=-1) @ modele["eof"] / modele["ecart_type"]
    return np.concatenate([z, np.broadcast_to(base, (m, n, 7))], axis=-1) @ modele["coefficients"]


def chemin(nom, run):
    return ARCHIVE / f"{run:%Y}" / f"{run:%Y-%m-%d}_{nom}.csv"


def enregistrer(nom, run, r):
    m, n = r.shape[:2]
    t = pd.DataFrame({"scenario": np.repeat(np.arange(m), n), "jour": np.tile(np.arange(n), m),
                      "rmm1": r[..., 0].ravel().round(2), "rmm2": r[..., 1].ravel().round(2)})
    chemin(nom, run).parent.mkdir(parents=True, exist_ok=True)
    t.to_csv(chemin(nom, run), index=False)


def lire(nom, run):
    t = pd.read_csv(chemin(nom, run))
    return t[["rmm1", "rmm2"]].to_numpy().reshape(t["scenario"].nunique(), -1, 2)


def dernier(nom, aujourdhui, age_max=3):
    """(run, RMM) de la prévision archivée la plus récente, ou None si elle est trop vieille."""
    for age in range(age_max + 1):
        run = aujourdhui - pd.Timedelta(days=age)
        if chemin(nom, run).exists():
            return run, lire(nom, run)
    return None


def combiner(cep, gefs, observe):
    """Prévision jour par jour après la dernière observation, sur FIABLE jours.

    Renvoie un tableau : moyenne pondérée (rmm1, rmm2), probabilités « faible » et phases 1 à 8.
    """
    lignes = []
    for d in pd.date_range(observe + pd.Timedelta(days=1), periods=FIABLE):
        ligne, total = np.zeros(11), 0
        for (run, r), poids in ((cep, POIDS_CEP), (gefs, 1 - POIDS_CEP)):
            k = (d - run).days
            if 0 <= k < r.shape[1]:
                v = r[:, k]
                etat = np.where(np.hypot(*v.T) >= 1, rmm.phases(v), 0)
                ligne += poids * np.r_[v.mean(axis=0), np.bincount(etat, minlength=9) / len(v)]
                total += poids
        if total:
            lignes.append(pd.Series(ligne / total, index=["rmm1", "rmm2", *range(9)], name=d))
    return pd.DataFrame(lignes)


def main():
    aujourdhui = pd.Timestamp.now("UTC").tz_localize(None).normalize()
    series = series_observees({c: lire_bande(c) for c in DECIMALES})
    modele, echecs = charger_modele(), 0
    with np.load(DONNEES / "biais_previsions.npz") as f:
        biais = dict(f)
    for nom, ages in RUNS.items():
        for age in ages:
            run = aujourdhui - pd.Timedelta(days=age)
            if chemin(nom, run).exists():
                print(f"{nom} {run:%Y-%m-%d} : déjà archivé")
                break
            try:
                enregistrer(nom, run, convertir(previsions.lire_run(nom, run), run, series, modele, biais[nom]))
                print(f"{nom} {run:%Y-%m-%d} : prévision archivée")
                break
            except Exception as e:
                print(f"Échec, {nom} {run:%Y-%m-%d} : {type(e).__name__} {e}", file=sys.stderr)
        else:
            echecs += 1
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
