"""Prévision quotidienne du RMM : calcule et archive les scénarios du CEPMMT et du GEFS.

Chaque scénario est corrigé du biais moyen de son modèle, qui dépend de l'échéance et, pour le GEFS et le CEPMMT à
46 jours, de la saison (data/biais_previsions.npz), puis converti en RMM avec les 120 jours précédents.
Archive : data/previsions/AAAA/AAAA-MM-JJ_modele.csv (date du run).
"""
import json
import sys

import numpy as np
import pandas as pd

import previsions
import rmm
import s2s
from calculer_rmm import DECIMALES, DONNEES, charger_modele, lire_bande, series_observees

ARCHIVE = DONNEES / "previsions"
LONGUE = DONNEES / "calibration_longue.json"
FIABLE, FIABLE_LONGUE = 21, 28  # jours publiés sans et avec le CEPMMT à 46 jours
TIRAGES = 4000
# Le GEFS n'atteint 35 jours que dans la nuit suivante : on prend le run de la veille.
RUNS = {"cep": (0, 1), "gefs": (1, 2)}
RUNS_LONGS = (2, 3)  # CEPMMT à 46 jours : 48 heures de retard dans la base S2S
AGE_MAX_LONG = 4
RACCORD = (0.75, 0.5, 0.25)  # part de l'écart entre les deux prévisions conservée les jours 16 à 18 : évite un saut (choix de présentation)


def harmoniques(jour_annee):
    t = 2 * np.pi * np.asarray(jour_annee, float) / 365.25
    return np.stack([np.ones_like(t), np.cos(t), np.sin(t), np.cos(2 * t), np.sin(2 * t)], axis=-1)


def biais_du_jour(b, run):
    """Biais (jours, 3, 144) d'un run ; les coefficients saisonniers ont une dimension de plus."""
    return b if b.ndim == 3 else np.tensordot(harmoniques(run.dayofyear), b, 1)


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


def corriger(nom, v, p):
    """Scénarios d'un modèle recalés : moyenne et dispersion corrigées selon l'échéance."""
    n = min(v.shape[1], len(p[f"a_{nom}"]), sum(a is not None for a in p[f"a_{nom}"]))
    a, s = (np.array(p[f"{f}_{nom}"][:n], float)[None, :, None] for f in "as")
    m = v[:, :n].mean(axis=0, keepdims=True)
    return a * m + s * (v[:, :n] - m)


def combiner(cep, gefs, observe, p, cep46=None):
    """Prévision combinée des jours qui suivent la dernière observation : 21, ou 28 avec le CEPMMT à 46 jours.

    Renvoie un tableau : moyenne (rmm1, rmm2), probabilités « faible » (0) et phases 1 à 8.
    """
    import calibrer
    import statistique
    dernier, hasard = observe.index[-1], np.random.default_rng(0).normal(size=(TIRAGES, 2))
    stat = statistique.prevoir(observe, dernier, statistique.apprendre(observe))
    lignes, avant, ecart, longue = [], [], 0, json.loads(LONGUE.read_text(encoding="utf-8"))
    for i, d in enumerate(pd.date_range(dernier + pd.Timedelta(days=1), periods=FIABLE_LONGUE if cep46 else FIABLE)):
        k, valeurs = i, {"stat": stat[i]}
        for nom, (run, v) in (("cep", cep), ("gefs", gefs)):
            j = (d - run).days
            if j < min(v.shape[1], len(p[f"a_{nom}"])) and p[f"a_{nom}"][j] is not None:
                valeurs[nom] = v[:, j].mean(axis=0) * p[f"a_{nom}"][j]  # calé sur sa propre échéance
        if k < calibrer.LIMITE_CEP and "cep" not in valeurs:
            k = calibrer.LIMITE_CEP  # run européen de la veille : il manque la dernière échéance
        if k >= calibrer.LIMITE_CEP - 1 and cep46:
            modeles = {nom: v[:, (d - run).days].mean(axis=0) for nom, (run, v) in (("cep46", cep46), ("gefs", gefs))}
            longues = sum(c * modeles[nom] for nom, c in longue["poids"][k].items())
        if k >= calibrer.LIMITE_CEP and cep46:
            n = i - len(avant)
            m, sigma = longues + (RACCORD[n] if n < len(RACCORD) else 0) * ecart, longue["sigma"][k]
        else:
            m, sigma = sum(c * valeurs[nom] for c, nom in zip(p["poids"][k], calibrer.noms(k))), p["sigma"][k]
            avant.append(m)
            if k == calibrer.LIMITE_CEP - 1 and cep46:
                ecart = m - longues
        v = m + sigma * hasard
        etat = np.where(np.hypot(*v.T) >= 1, rmm.phases(v), 0)
        lignes.append(pd.Series(np.r_[m, np.bincount(etat, minlength=9) / TIRAGES], index=["rmm1", "rmm2", *range(9)], name=d))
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
                enregistrer(nom, run, convertir(previsions.lire_run(nom, run), run, series, modele, biais_du_jour(biais[nom], run)))
                print(f"{nom} {run:%Y-%m-%d} : prévision archivée")
                break
            except Exception as e:
                print(f"Échec, {nom} {run:%Y-%m-%d} : {type(e).__name__} {e}", file=sys.stderr)
        else:
            echecs += 1
    for run in (aujourdhui - pd.Timedelta(days=a) for a in RUNS_LONGS):
        try:
            if not chemin("cep46", run).exists():
                enregistrer("cep46", run, convertir(s2s.lire_run(run), run, series, modele, biais_du_jour(biais["cep46"], run)))
            print(f"cep46 {run:%Y-%m-%d} : archivé")
            break
        except Exception as e:  # sans lui, la prévision s'arrête à trois semaines : pas d'alerte
            print(f"CEPMMT à 46 jours absent, {run:%Y-%m-%d} : {type(e).__name__} {str(e)[:300]}", file=sys.stderr)
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
