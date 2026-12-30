"""Calcul du RMM d'après Wheeler et Hendon (2004).

Entrées : OLR, U850 et U200 quotidiens moyennés entre 15°S et 15°N, tableaux (jours, longitudes).
Étapes : retrait du cycle saisonnier (moyenne et 3 harmoniques), retrait de la moyenne des
120 jours précédents, normalisation de chaque champ, EOF combinées, projection.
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
    return np.hstack([retirer_lent(champs[c] - base @ modele["saison"][c]) / modele["echelle"][c]
                      for c in CHAMPS])


def ajuster(champs, jours_annee, reference):
    """Apprend le modèle sur les jours où `reference` (booléens) est vrai."""
    base = base_saisonniere(jours_annee)
    modele = {"saison": {}, "echelle": {}, "rotation": np.eye(2)}
    for c in CHAMPS:
        modele["saison"][c] = np.linalg.lstsq(base[reference], champs[c][reference], rcond=None)[0]
        anomalies = retirer_lent(champs[c] - base @ modele["saison"][c])[reference]
        modele["echelle"][c] = float(np.sqrt(np.nanmean(np.nanvar(anomalies, axis=0))))
    donnees = preparer(champs, jours_annee, modele)[reference]
    donnees = donnees[np.isfinite(donnees).all(axis=1)]
    valeurs, vecteurs = np.linalg.eigh(np.cov(donnees, rowvar=False))
    modele["eof"] = vecteurs[:, ::-1][:, :2]
    modele["variance"] = valeurs[::-1][:2] / valeurs.sum()
    modele["ecart_type"] = (donnees @ modele["eof"]).std(axis=0)
    return modele


def projeter(champs, jours_annee, modele):
    pcs = preparer(champs, jours_annee, modele) @ modele["eof"] / modele["ecart_type"]
    return pcs @ modele["rotation"]


def aligner(pcs, rmm_reference):
    """Rotation (ou réflexion) qui rapproche au mieux nos deux composantes du RMM de référence.

    Nécessaire car les deux EOF expliquent presque la même variance : leur ordre, leur signe et
    leur orientation sont arbitraires. L'amplitude n'est pas modifiée.
    """
    valides = np.isfinite(pcs).all(axis=1) & np.isfinite(rmm_reference).all(axis=1)
    u, _, vt = np.linalg.svd(pcs[valides].T @ rmm_reference[valides])
    return u @ vt


def phases(x):
    """Phases 1 à 8, convention de Wheeler et Hendon (2004)."""
    angle = np.degrees(np.arctan2(x[:, 1], x[:, 0]))
    return ((angle - 180) % 360 // 45).astype(int) % 8 + 1


def comparer(rmm, reference):
    valides = np.isfinite(rmm).all(axis=1) & np.isfinite(reference).all(axis=1)
    a, b = rmm[valides], reference[valides]
    angle = lambda x: np.degrees(np.arctan2(x[:, 1], x[:, 0])) % 360
    ecart = (angle(a) - angle(b) + 180) % 360 - 180
    amp_a, amp_b = np.hypot(*a.T), np.hypot(*b.T)
    return {
        "jours": len(a),
        "correlation": float((a * b).sum() / np.sqrt((a ** 2).sum() * (b ** 2).sum())),
        "ecart_angulaire_moyen": float(np.abs(ecart).mean()),
        "phase_identique": float((phases(a) == phases(b)).mean()),
        "statut_actif_identique": float(((amp_a >= 1) == (amp_b >= 1)).mean()),
        "biais_amplitude": float((amp_a - amp_b).mean()),
    }
