"""Calcul du RMM d'après Wheeler et Hendon (2004), calé sur l'indice du Bureau of Meteorology.

Entrées : OLR, U850 et U200 quotidiens moyennés entre 15°S et 15°N, tableaux (jours, longitudes).
1. Retrait du cycle saisonnier, puis de la moyenne des 120 jours précédents ; normalisation.
2. Projection sur les 20 premières EOF combinées.
3. Passage aux RMM1 et RMM2 par régression sur ces composantes et sur le cycle saisonnier.
   Ce dernier terme compense la différence entre notre climatologie et celle du BoM.
"""
import numpy as np

CHAMPS = ("olr", "u850", "u200")


def base_saisonniere(jours_annee, harmoniques=3):
    t = 2 * np.pi * np.asarray(jours_annee, float)[:, None] * np.arange(1, harmoniques + 1) / 365.25
    return np.hstack([np.ones((len(t), 1)), np.cos(t), np.sin(t)])


def retirer_lent(anomalies, fenetre=120):
    """Retire la moyenne des 120 jours précédents ; les 120 premiers jours deviennent NaN."""
    cumul = np.vstack([np.zeros((1, anomalies.shape[1])), np.cumsum(anomalies, axis=0)])
    sortie = np.full_like(anomalies, np.nan, dtype=float)
    sortie[fenetre:] = anomalies[fenetre:] - (cumul[fenetre:-1] - cumul[:-fenetre - 1]) / fenetre
    return sortie


def preparer(champs, jours_annee, modele):
    base = base_saisonniere(jours_annee)
    return np.hstack([retirer_lent(champs[c] - base @ modele[f"saison_{c}"]) / modele[f"echelle_{c}"]
                      for c in CHAMPS])


def predicteurs(champs, jours_annee, modele):
    z = preparer(champs, jours_annee, modele) @ modele["eof"] / modele["ecart_type"]
    return np.hstack([z, base_saisonniere(jours_annee)])


def calculer(champs, jours_annee, modele):
    return predicteurs(champs, jours_annee, modele) @ modele["coefficients"]


def apprendre_eof(champs, jours_annee, reference, nombre=20):
    """Saison, échelles et EOF combinées sur les jours où `reference` (booléens) est vrai."""
    base, modele = base_saisonniere(jours_annee), {}
    for c in CHAMPS:
        modele[f"saison_{c}"] = np.linalg.lstsq(base[reference], champs[c][reference], rcond=None)[0]
        anomalies = retirer_lent(champs[c] - base @ modele[f"saison_{c}"])[reference]
        modele[f"echelle_{c}"] = np.sqrt(np.nanmean(np.nanvar(anomalies, axis=0)))
    donnees = preparer(champs, jours_annee, modele)[reference]
    donnees = donnees[np.isfinite(donnees).all(axis=1)]
    _, vecteurs = np.linalg.eigh(np.cov(donnees, rowvar=False))
    modele["eof"] = vecteurs[:, ::-1][:, :nombre]
    modele["ecart_type"] = (donnees @ modele["eof"]).std(axis=0)
    return modele


def apprendre_coefficients(champs, jours_annee, rmm_reference, jours, modele, penalite=10):
    """Régression pénalisée vers le RMM de référence, sur les jours où `jours` est vrai."""
    a = predicteurs(champs, jours_annee, modele)
    ok = jours & np.isfinite(a).all(axis=1) & np.isfinite(rmm_reference).all(axis=1)
    p = np.r_[np.full(modele["eof"].shape[1], float(penalite)), np.zeros(7)]
    return np.linalg.solve(a[ok].T @ a[ok] + np.diag(p), a[ok].T @ rmm_reference[ok])


def phases(x):
    """Phases 1 à 8, convention de Wheeler et Hendon (2004)."""
    angle = np.degrees(np.arctan2(x[:, 1], x[:, 0]))
    return ((angle - 180) % 360 // 45).astype(int) % 8 + 1


def comparer(rmm, reference):
    valides = np.isfinite(rmm).all(axis=1) & np.isfinite(reference).all(axis=1)
    a, b = rmm[valides], reference[valides]
    angle = lambda x: np.degrees(np.arctan2(x[:, 1], x[:, 0]))
    ecart = np.abs((angle(a) - angle(b) + 180) % 360 - 180)
    amp_a, amp_b = np.hypot(*a.T), np.hypot(*b.T)
    active, meme = amp_b >= 1, phases(a) == phases(b)
    return {
        "jours": len(a),
        "correlation": (a * b).sum() / np.sqrt((a ** 2).sum() * (b ** 2).sum()),
        "ecart_angulaire": ecart.mean(),
        "phase_identique": meme.mean(),
        "ecart_angulaire_mjo_active": ecart[active].mean(),
        "phase_identique_mjo_active": meme[active].mean(),
        "statut_identique": ((amp_a >= 1) == active).mean(),
        "active_manquee": (amp_a[active] < 1).mean(),
        "fausse_active": (amp_a[~active] >= 1).mean(),
        "biais_amplitude": (amp_a - amp_b).mean(),
    }
