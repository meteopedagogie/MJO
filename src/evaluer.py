"""Évalue les prévisions passées contre le RMM officiel du BoM et mesure leurs biais par échéance.

Usage : evaluer.py DOSSIER_EXTRAITS DOSSIER_PREVISIONS FICHIER_RMM_DU_BOM
DOSSIER_PREVISIONS contient les fichiers modele_AAAAMMJJ.npz (branche donnees-previsions).
Écrit data/biais_previsions.npz, data/scores_previsions.csv et data/reprevisions.npz (exemples de calibrer.py). Les biais utilisés pour les scores
sont toujours appris sur d'autres périodes (blocs de 4 mois).
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import rmm
from calculer_rmm import DONNEES, charger_modele
from historique import charger, lire_bom
from prevoir import convertir

FIN = pd.Timestamp("2026-11-22")  # dernière prévision hebdomadaire ; les suivantes servent au suivi
JOUR = pd.Timedelta(days=1)
CHAMPS = list(rmm.CHAMPS)


def lire_previsions(dossier):
    sortie = {}
    for f in sorted(Path(dossier).glob("*.npz")):
        nom, date = re.fullmatch(r"(\w+)_(\d+)", f.stem).groups()
        sortie[nom, pd.Timestamp(date)] = np.load(f)["x"].astype("float32")
    return sortie


def bloc(run):
    return (run.year * 12 + run.month) // 4


def biais_moyen(ecarts):
    e = np.mean(ecarts, axis=0)
    return pd.DataFrame(e.reshape(len(e), -1)).rolling(5, center=True, min_periods=1).mean().to_numpy().reshape(e.shape)


def scores(prevu, observe):
    """Corrélation bivariée et erreur quadratique par échéance ; tableaux (runs, jours, 2)."""
    ok = np.isfinite(prevu).all(-1, keepdims=True) & np.isfinite(observe).all(-1, keepdims=True)
    a, b = np.where(ok, prevu, 0), np.where(ok, observe, 0)
    correlation = (a * b).sum((0, 2)) / np.sqrt((a ** 2).sum((0, 2)) * (b ** 2).sum((0, 2)))
    return correlation, np.sqrt(((a - b) ** 2).sum((0, 2)) / ok[..., 0].sum(0))


def intervalle(prevu, observe, tirages=1000):
    """Intervalle à 90 % de la corrélation, par rééchantillonnage de blocs de 4 runs consécutifs."""
    hasard, n = np.random.default_rng(0), len(prevu)
    blocs = [np.arange(i, min(i + 4, n)) for i in range(0, n, 4)]
    r = [scores(prevu[i], observe[i])[0] for i in
         (np.concatenate([blocs[j] for j in hasard.integers(0, len(blocs), len(blocs))]) for _ in range(tirages))]
    return np.quantile(r, [0.05, 0.95], axis=0)


def preparer(extraits, dossier, fichier_bom):
    """({modèle: (runs, scénarios, jours, 2)}, runs, observations officielles sur 35 jours, biais complets)."""
    series, modele, bom = charger(Path(extraits))[0], charger_modele(), lire_bom(fichier_bom)
    p = lire_previsions(dossier)
    runs = sorted(r for m, r in p if m == "cep" and ("gefs", r) in p and r <= FIN)
    rmm_prevu, biais = {}, {}
    for m in ("cep", "gefs"):
        ecarts = {}
        for r in runs:
            jours = pd.date_range(r, periods=p[m, r].shape[1])
            ecarts[r] = np.stack([series[c].loc[jours].to_numpy() for c in CHAMPS], 1) - p[m, r].mean(axis=0)
        biais[m] = biais_moyen(list(ecarts.values()))
        rmm_prevu[m] = np.array([convertir(p[m, r], r, series, modele, biais_moyen([e for q, e in ecarts.items() if bloc(q) != bloc(r)]))
                                 for r in runs])
    observe = np.array([bom.reindex(pd.date_range(r, periods=35)).to_numpy() for r in runs])
    veille = np.array([bom.loc[r - JOUR].to_numpy() for r in runs])
    return rmm_prevu, runs, observe, veille, biais


def main():
    rmm_prevu, runs, observe, veille, biais = preparer(*sys.argv[1:4])
    np.savez_compressed(DONNEES / "biais_previsions.npz", **{m: np.round(b, 3).astype("float32") for m, b in biais.items()})
    np.savez_compressed(DONNEES / "reprevisions.npz", runs=np.array(runs, dtype="datetime64[D]"),
                        **{m: v.astype("float16") for m, v in rmm_prevu.items()})
    moyennes = {**{m: v.mean(axis=1) for m, v in rmm_prevu.items()}, "persistance": np.repeat(veille[:, None], 35, axis=1)}
    lignes = []
    for m, v in moyennes.items():
        o = observe[:, :v.shape[1]]
        c, e = scores(v, o)
        bas, haut = intervalle(v, o)
        for k in range(v.shape[1]):
            active = np.hypot(*o[:, k].T) >= 1
            exacte = (rmm.phases(v[active, k]) == rmm.phases(o[active, k])).mean()
            lignes.append((m, k, len(runs), c[k], bas[k], haut[k], e[k], exacte))
    t = pd.DataFrame(lignes, columns="modele jour previsions correlation bas haut erreur phase_exacte".split()).round(3)
    t.to_csv(DONNEES / "scores_previsions.csv", index=False)
    print(t[t["jour"].isin([1, 5, 7, 10, 14, 21, 28])].to_string(index=False))


if __name__ == "__main__":
    main()
