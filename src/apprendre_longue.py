"""Corrections saisonnières et calibration des semaines 3 et 4, apprises sur les prévisions passées.

Usage : apprendre_longue.py DOSSIER_EXTRAITS DOSSIER_REJEUX DOSSIER_PREVISIONS FICHIER_RMM_DU_BOM
DOSSIER_REJEUX : branche donnees-rejeux ; DOSSIER_PREVISIONS : branche donnees-previsions.
- Biais du GEFS : prévisions réelles d'octobre 2020 à février 2025. Biais du CEPMMT à 46 jours : 20 ans de rejeux.
- Semaines 3 et 4 : départs du CEPMMT vieux de 2 jours et GEFS le plus proche de la veille, comme au quotidien.
Ajoute les biais à data/biais_previsions.npz, refait la part GEFS de data/reprevisions.npz et écrit data/calibration_longue.json.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import nnls

import rmm
from calculer_rmm import DONNEES, charger_modele
from historique import charger, lire_bom
from prevoir import LONGUE, biais_du_jour, convertir, harmoniques

JOURS, PREMIER, DERNIER, FENETRE, RETARD = 35, 14, 27, 2, 2
REELLES = pd.Timestamp("2020-09-01")
SCENARIOS = {"cep46": (10, 100), "gefs": (11, 31)}  # dans les rejeux, puis au quotidien


def lire(dossier, motif):
    z = [np.load(f) for f in sorted(Path(dossier).glob(motif))]
    runs, moyenne, ecarts = (np.concatenate([x[c] for x in z]) for c in ("runs", "moyenne", "ecarts"))
    o = np.argsort(runs)
    return pd.DatetimeIndex(runs[o]), moyenne[o].astype(float), ecarts[o].astype(float)


def apprendre_biais(x, runs):
    """Coefficients (5, jours, 3, 144) de l'écart observé - prévu : moyenne et deux harmoniques annuelles, lissés sur 5 échéances."""
    h = harmoniques(runs.dayofyear)
    c = np.linalg.solve(h.T @ h + np.diag([0, 30, 30, 30, 30]), h.T @ x.reshape(len(runs), -1)).reshape(5, JOURS, -1)
    return np.array([pd.DataFrame(v).rolling(5, center=True, min_periods=1).mean().to_numpy() for v in c]).reshape(5, JOURS, 3, 144)


def main(extraits, rejeux, previsions, fichier_bom):
    series, modele, bom = charger(Path(extraits))[0], charger_modele(), lire_bom(fichier_bom)
    jours = lambda r: pd.date_range(r, periods=JOURS)
    convertir_moyennes = lambda m, runs, biais: np.array([convertir(m[i][None], r, series, modele, biais(i, r))[0] for i, r in enumerate(runs)])
    biais, rmm_prevu, variance, departs = {}, {}, {}, {}
    for nom, motif in (("cep46", "ecmwf_*.npz"), ("gefs", "gefs_*.npz")):
        runs, m, e = lire(rejeux, motif)
        x = np.array([np.stack([series[c].reindex(jours(r)).to_numpy() for c in rmm.CHAMPS], axis=1) for r in runs]) - m
        bon = np.isfinite(x).all(axis=(1, 2, 3))
        runs, m, e, x = runs[bon], m[bon], e[bon], x[bon]
        reel = (runs >= REELLES) if nom == "gefs" else np.zeros(len(runs), bool)
        biais[nom] = apprendre_biais(x[reel] if nom == "gefs" else x, runs[reel] if nom == "gefs" else runs)
        # Pour la calibration, chaque année est corrigée avec les autres
        croise = {(y, g): apprendre_biais(x[(runs.year != y) & (reel == g)], runs[(runs.year != y) & (reel == g)]) for y, g in set(zip(runs.year, reel))}
        rmm_prevu[nom] = convertir_moyennes(m, runs, lambda i, r: biais_du_jour(croise[r.year, reel[i]], r))
        variance[nom], departs[nom] = e.var(axis=1, ddof=1).mean(axis=-1), runs  # par composante

    cas = []
    for i, r in enumerate(departs["cep46"]):
        jour = r + pd.Timedelta(days=RETARD)
        j = departs["gefs"].get_indexer([jour - pd.Timedelta(days=1)], method="nearest")[0]
        if abs((departs["gefs"][j] - jour).days + 1) <= 2:
            cas.append((i, j, (jour - departs["gefs"][j]).days))
    i, j, age = np.array(cas).T
    observe = np.array([bom.reindex(jours(departs["cep46"][n])).to_numpy() for n in i])
    p = {c: [None] * (DERNIER + 1) for c in ("poids", "sigma")} | {"cas": len(cas)}
    for k in range(PREMIER, DERNIER + 1):
        total, croise_obs, carre = np.zeros((2, 2)), np.zeros(2), 0
        for q in range(max(PREMIER, k - FENETRE), k + FENETRE + 1):
            a = np.stack([rmm_prevu["cep46"][i, q + RETARD], rmm_prevu["gefs"][j, q + age]], axis=-1)
            o = observe[:, q + RETARD]
            total += np.einsum("nci,ncj->ij", a, a) / o.size
            croise_obs += np.einsum("nci,nc->i", a, o) / o.size
            carre += (o ** 2).mean()
            # Plus de scénarios au quotidien que dans les rejeux : leur moyenne est moins bruitée
            for n, (nom, v) in enumerate((("cep46", variance["cep46"][i, q + RETARD]), ("gefs", variance["gefs"][j, q + age]))):
                avant, apres = SCENARIOS[nom]
                total[n, n] -= v.mean() * (1 / avant - 1 / apres)
        n = len(range(max(PREMIER, k - FENETRE), k + FENETRE + 1))
        total, croise_obs, carre = total / n, croise_obs / n, carre / n
        racine = np.linalg.cholesky(total)
        w, _ = nnls(racine.T, np.linalg.solve(racine, croise_obs))
        p["poids"][k] = dict(zip(SCENARIOS, map(float, w)))
        p["sigma"][k] = float(np.sqrt(carre - 2 * w @ croise_obs + w @ total @ w))
    LONGUE.write_text(json.dumps(p, indent=1), encoding="utf-8")

    with np.load(DONNEES / "biais_previsions.npz") as f:
        anciens = {"cep": f["cep"]}
    np.savez_compressed(DONNEES / "biais_previsions.npz", **anciens, **{n: b.astype("float32") for n, b in biais.items()})
    with np.load(DONNEES / "reprevisions.npz") as f:
        r = dict(f)
    for n, run in enumerate(pd.DatetimeIndex(r["runs"])):
        x = np.load(Path(previsions) / f"gefs_{run:%Y%m%d}.npz")["x"].astype(float)
        r["gefs"][n] = convertir(x, run, series, modele, biais_du_jour(biais["gefs"], run))
    np.savez_compressed(DONNEES / "reprevisions.npz", **r)
    print(len(cas), "cas ; poids", [(k, {n: round(v, 2) for n, v in p["poids"][k].items()}, round(p["sigma"][k], 2)) for k in (15, 20, 27)])


if __name__ == "__main__":
    main(*sys.argv[1:])
