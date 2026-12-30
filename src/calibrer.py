"""Calibration des prévisions, réajustée chaque jour sur les prévisions passées vérifiées.

Pour chaque échéance :
- facteur a appliqué à la moyenne de chaque modèle et facteur s à l'écart de ses scénarios ;
- poids du CEPMMT, du GEFS et du modèle statistique (ce dernier jusqu'à 14 jours) ;
- incertitude restante (sigma) de la moyenne combinée.
Exemples : 91 prévisions de 2025-2026 (data/reprevisions.npz) et l'archive quotidienne.

Garde-fou : la nouvelle calibration n'est adoptée que si, apprise sans les 45 derniers jours, elle
fait au moins aussi bien sur ces 45 jours que la calibration de référence, figée sur les 91 prévisions de 2025-2026.
"""
import json

import numpy as np
import pandas as pd

import statistique
from calculer_rmm import DONNEES, lire_rmm
from prevoir import chemin, lire

HORIZON, LIMITE_CEP, FENETRE, ESSAI = 28, 15, 2, 45
ACTUELLE, REFERENCE = DONNEES / "calibration.json", DONNEES / "calibration_reference.json"


def exemples(observe):
    """Moyennes, variances, modèle statistique, observations et poids de chaque prévision passée."""
    with np.load(DONNEES / "reprevisions.npz") as f:
        runs = list(pd.DatetimeIndex(f["runs"]))
        membres = {r: (f["cep"][i].astype(float), f["gefs"][i].astype(float)) for i, r in enumerate(runs)}
    poids = {r: 1.0 for r in runs}
    for fichier in sorted((DONNEES / "previsions").glob("*/*_cep.csv")):
        r = pd.Timestamp(fichier.stem[:10])
        if r not in membres and chemin("gefs", r).exists():
            membres[r] = lire("cep", r), lire("gefs", r)
            poids[r] = 1 / 7  # runs quotidiens, très proches entre eux ; les anciens sont hebdomadaires
    runs, complet = sorted(membres), pd.date_range(observe.index[0], observe.index[-1] + pd.Timedelta(days=HORIZON + 1))
    valeurs = observe[["rmm1", "rmm2"]].reindex(complet)
    e = {c: np.full((len(runs), HORIZON + 1, 2), np.nan) for c in ("cep", "gefs", "stat", "obs")}
    e.update({v: np.full((len(runs), HORIZON + 1), np.nan) for v in ("var_cep", "var_gefs")})
    coefficients = statistique.apprendre(observe)
    for i, r in enumerate(runs):
        for nom, x in zip(("cep", "gefs"), membres[r]):
            n = min(x.shape[1], HORIZON + 1)
            e[nom][i, :n] = x[:, :n].mean(axis=0)
            e[f"var_{nom}"][i, :n] = x[:, :n].var(axis=0, ddof=1).sum(axis=1) * (1 + 1 / len(x))
        e["stat"][i] = statistique.prevoir(observe, r - pd.Timedelta(days=1), coefficients)[:HORIZON + 1]
        e["obs"][i] = valeurs.reindex(pd.date_range(r, periods=HORIZON + 1)).to_numpy()
    return {**e, "poids": np.array([poids[r] for r in runs]), "runs": pd.DatetimeIndex(runs)}


def noms(k):
    return ("cep", "gefs", "stat") if k < LIMITE_CEP else ("gefs",)


def ajuster(e, garder):
    """Paramètres par échéance ; `garder` : booléens (runs, échéances) des cas utilisables."""
    from scipy.optimize import nnls
    p = {c: [None] * (HORIZON + 1) for c in ("a_cep", "a_gefs", "s_cep", "s_gefs", "poids", "sigma")}
    for k in range(HORIZON + 1):
        ks = [j for j in range(max(0, k - FENETRE), min(HORIZON, k + FENETRE) + 1) if (j < LIMITE_CEP) or k >= LIMITE_CEP]
        w = np.concatenate([np.where(garder[:, j] & np.isfinite(e["obs"][:, j]).all(axis=1), e["poids"], 0) for j in ks])
        prendre = lambda c: np.concatenate([e[c][:, j] for j in ks])
        obs, colonnes = np.nan_to_num(prendre("obs")), []
        for nom in noms(k):
            m = np.nan_to_num(prendre(nom))
            if nom != "stat":
                a = min((w[:, None] * m * obs).sum() / (w[:, None] * m ** 2).sum(), 1.05)
                s = np.sqrt((w[:, None] * (a * m - obs) ** 2).sum() / (w * np.nan_to_num(prendre(f"var_{nom}"))).sum())
                p[f"a_{nom}"][k], p[f"s_{nom}"][k] = float(a), float(s)
                m = a * m
            colonnes.append(m.ravel())
        x, racine = np.stack(colonnes, axis=1), np.sqrt(np.repeat(w, 2))
        c, _ = nnls(x * racine[:, None], obs.ravel() * racine)
        p["poids"][k] = [float(v) for v in c]
        p["sigma"][k] = float(np.sqrt((racine ** 2 * (x @ c - obs.ravel()) ** 2).sum() / (racine ** 2).sum()))
    return p


def moyenne(p, k, valeurs):
    """Moyenne combinée à l'échéance k ; valeurs : {modèle: tableau (..., 2)} non calibré."""
    return sum(c * (p[f"a_{nom}"][k] if nom != "stat" else 1) * valeurs[nom] for c, nom in zip(p["poids"][k], noms(k)))


def score(p, e, cas):
    """Score logarithmique gaussien moyen (plus petit = meilleur) sur les cas demandés."""
    total = compte = 0
    for k in range(1, HORIZON + 1):
        ok = cas[:, k] & np.isfinite(e["obs"][:, k]).all(axis=1)
        if ok.any():
            ecart = ((moyenne(p, k, {n: e[n][ok, k] for n in noms(k)}) - e["obs"][ok, k]) ** 2).sum(axis=1)
            total += (ecart / (2 * p["sigma"][k] ** 2) + 2 * np.log(p["sigma"][k])).sum()
            compte += ok.sum()
    return total / compte if compte else None


def main():
    observe = lire_rmm()
    e = exemples(observe)
    jours = e["runs"].to_numpy()[:, None] + np.arange(HORIZON + 1) * np.timedelta64(1, "D")
    connu = jours <= observe.index[-1].to_datetime64()
    recent = connu & (jours > (observe.index[-1] - pd.Timedelta(days=ESSAI)).to_datetime64())
    nouvelle = ajuster(e, connu)
    if not REFERENCE.exists():
        anciens = (e["poids"] == 1)[:, None]  # seulement les prévisions de 2025-2026, sans l'archive
        REFERENCE.write_text(json.dumps(ajuster(e, connu & anciens)), encoding="utf-8")
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    essai, base = score(ajuster(e, connu & ~recent), e, recent), score(reference, e, recent)
    adoptee = base is None or essai <= base + 0.02
    choisie = nouvelle if adoptee else reference
    choisie = {**choisie, "adoptee": bool(adoptee), "score_essai": essai, "score_reference": base,
               "exemples": int(len(e["runs"])), "date": f"{observe.index[-1]:%Y-%m-%d}"}
    ACTUELLE.write_text(json.dumps(choisie, indent=1), encoding="utf-8")
    print(f"Calibration {'mise à jour' if adoptee else 'de référence conservée'} : {len(e['runs'])} prévisions, "
          f"score récent {essai:.3f} contre {base:.3f} pour la référence")


def charger():
    return json.loads(ACTUELLE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
