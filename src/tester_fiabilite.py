"""Fiabilité des probabilités combinées sur les prévisions passées (validation croisée).

Usage : tester_fiabilite.py DOSSIER_EXTRAITS DOSSIER_REJEUX FICHIER_RMM_DU_BOM
Semaines 1 et 2 : 91 prévisions de 2025-2026, calibration apprise sur les autres blocs de 4 mois.
Semaines 3 et 4 : 257 départs de 2006 à 2025, biais et poids appris sur les autres années.
Écrit data/fiabilite_tests.csv et affiche les notes habituelles reprises dans publiees.py.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import nnls

import calibrer
import rmm
from apprendre_longue import JOURS, REELLES, apprendre_biais, lire
from calculer_rmm import DONNEES, charger_modele, lire_rmm
from historique import charger, lire_bom
from prevoir import biais_du_jour, convertir

TIRAGES = np.random.default_rng(0).normal(size=(4000, 2))
CENTRES = (10, 30, 50, 70, 90)


def categorie(o):
    return np.where(np.hypot(*o.T) >= 1, rmm.phases(o), 0)


def probabilites(moyenne, sigma):
    return np.bincount(categorie(moyenne + sigma * TIRAGES), minlength=9) / len(TIRAGES)


def semaines_1_2(bom):
    e, lignes = calibrer.exemples(lire_rmm()), []
    anciens, runs = e["poids"] == 1, e["runs"]
    blocs = np.array([(r.year * 12 + r.month) // 4 for r in runs])
    for b in set(blocs[anciens]):
        p = calibrer.ajuster(e, np.repeat((anciens & (blocs != b))[:, None], calibrer.HORIZON + 1, axis=1))
        for i in np.where(anciens & (blocs == b))[0]:
            for k in range(14):
                o = bom.reindex([runs[i] + pd.Timedelta(days=k)]).to_numpy()
                if np.isfinite(o).all():
                    m = calibrer.moyenne(p, k, {n: e[n][i, k] for n in calibrer.noms(k)})
                    lignes.append((1 + k // 7, runs[i], categorie(o)[0], *probabilites(m, p["sigma"][k])))
    return lignes


def semaines_3_4(extraits, rejeux, bom):
    series, modele, prevu, departs = charger(extraits)[0], charger_modele(), {}, {}
    for nom, motif in (("cep46", "ecmwf_*.npz"), ("gefs", "gefs_*.npz")):
        runs, m, _ = lire(rejeux, motif)
        x = np.array([np.stack([series[c].reindex(pd.date_range(r, periods=JOURS)).to_numpy() for c in rmm.CHAMPS], axis=1) for r in runs]) - m
        bon = np.isfinite(x).all(axis=(1, 2, 3))
        runs, m, x = runs[bon], m[bon], x[bon]
        reel, an = (runs >= REELLES) if nom == "gefs" else np.zeros(len(runs), bool), np.asarray(runs.year)
        b = {(a, q): apprendre_biais(x[(an != a) & (reel == q)], runs[(an != a) & (reel == q)]) for a, q in set(zip(an, reel))}
        prevu[nom] = np.array([convertir(m[i][None], r, series, modele, biais_du_jour(b[an[i], reel[i]], r))[0] for i, r in enumerate(runs)])
        departs[nom] = runs
    a, g, o, jours, k = [], [], [], [], np.arange(14, 28)
    for i, r in enumerate(departs["cep46"]):
        jour = r + pd.Timedelta(days=2)
        j = departs["gefs"].get_indexer([jour - pd.Timedelta(days=1)], method="nearest")[0]
        age = (jour - departs["gefs"][j]).days
        if abs(age - 1) <= 2:
            a.append(prevu["cep46"][i][k + 2]), g.append(prevu["gefs"][j][k + age]), jours.append(jour)
            o.append(bom.reindex(pd.date_range(jour, periods=28)).to_numpy()[14:])
    a, g, o, an, lignes = np.array(a), np.array(g), np.array(o), np.array([j.year for j in jours]), []
    for annee in set(an):
        t = an != annee
        for n in range(14):
            q = slice(max(0, n - 2), n + 3)
            x, y = np.stack([a[t][:, q].ravel(), g[t][:, q].ravel()], axis=1), o[t][:, q].ravel()
            w, _ = nnls(x, y)
            sigma = np.sqrt(((x @ w - y) ** 2).mean())
            for i in np.where(~t)[0]:
                lignes.append((3 + n // 7, jours[i], categorie(o[i, n][None])[0], *probabilites(w[0] * a[i, n] + w[1] * g[i, n], sigma)))
    return lignes


def main(extraits, rejeux, fichier_bom):
    bom = lire_bom(fichier_bom)
    t = pd.DataFrame(semaines_1_2(bom) + semaines_3_4(Path(extraits), rejeux, bom), columns=["semaine", "depart", "observe", *range(9)])
    t["note"] = ((t[list(range(9))].to_numpy() - np.eye(9)[t["observe"]]) ** 2).sum(axis=1)
    print(t.groupby("semaine")["note"].mean().round(3).to_dict())
    t["annonce"], t["arrive"] = 1 - t[0], (t["observe"] > 0).astype(int)
    t["classe"] = pd.cut(t["annonce"], [-0.01, 0.2, 0.4, 0.6, 0.8, 1.01], labels=CENTRES).astype(int)
    hasard, lignes = np.random.default_rng(0), []
    for semaines, z in t.groupby(np.where(t["semaine"] <= 2, "1-2", "3-4")):
        departs = sorted(z["depart"].unique())
        blocs = [np.concatenate([np.where(z["depart"] == d)[0] for d in departs[i:i + 4]]) for i in range(0, len(departs), 4)]
        arrive, classe, essais = z["arrive"].to_numpy(), z["classe"].to_numpy(), []
        for _ in range(1000):
            i = np.concatenate([blocs[b] for b in hasard.integers(0, len(blocs), len(blocs))])
            essais.append([arrive[i][classe[i] == c].mean() if (classe[i] == c).any() else np.nan for c in CENTRES])
        for n, c in enumerate(CENTRES):
            q = z[z["classe"] == c]
            if len(q) >= 30:
                lignes.append((semaines, len(q), q["depart"].nunique(), q["annonce"].mean(), q["arrive"].mean(), *np.nanquantile(np.array(essais)[:, n], [0.05, 0.95])))
    r = pd.DataFrame(lignes, columns="semaines jours departs annonce arrive bas haut".split()).round(3)
    r.to_csv(DONNEES / "fiabilite_tests.csv", index=False)
    print(r.to_string())


if __name__ == "__main__":
    main(*sys.argv[1:])
