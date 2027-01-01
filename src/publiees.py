"""Archive et note la prévision combinée que publie la page (probabilités de MJO faible et de chaque phase).

data/previsions_publiees.csv : une ligne par jour d'émission et par jour prévu. Une nouvelle exécution le même jour remplace
la prévision du jour, jamais celles des jours passés. Les émissions du 24 novembre au 31 décembre 2026 sont reconstituées
(`reconstituee` = 1) à partir des scénarios archivés, avec la calibration de référence, qui n'a pas vu cette période.
Note : score de Brier sur 9 catégories (0 = parfait ; environ 0,8 = aussi bien que la fréquence habituelle).
"""
import numpy as np
import pandas as pd

import rmm
from calculer_rmm import DONNEES

FICHIER = DONNEES / "previsions_publiees.csv"
CATEGORIES = [str(q) for q in range(9)]  # 0 : MJO faible
CLIMATOLOGIE = np.array([0.376, 0.085, 0.085, 0.075, 0.076, 0.083, 0.076, 0.074, 0.069])  # RMM officiel, 1991-2024
HABITUELLES = {1: 0.232, 2: 0.478, 3: 0.689, 4: 0.763}  # src/tester_fiabilite.py


def lire():
    return pd.read_csv(FICHIER, parse_dates=["emise", "date"]) if FICHIER.exists() else pd.DataFrame()


def archiver(p, emise, reconstituee=0):
    """p : tableau de prevoir.combiner ; emise : jour de publication."""
    t = p.rename(columns=str).rename_axis("date").reset_index()
    t.insert(0, "emise", pd.Timestamp(emise))
    t[["rmm1", "rmm2"]] = t[["rmm1", "rmm2"]].round(2)
    t[CATEGORIES] = t[CATEGORIES].round(3)
    t["reconstituee"] = reconstituee
    ancien = lire()
    if len(ancien):
        t = pd.concat([ancien[ancien["emise"] != pd.Timestamp(emise)], t])
    t.sort_values(["emise", "date"]).to_csv(FICHIER, index=False, date_format="%Y-%m-%d")


def noter(observe, t=None):
    """Une ligne par prévision vérifiée : semaine, note, note de la climatologie, probabilité de MJO active et activité observée."""
    t = lire() if t is None else t
    if t.empty:
        return t
    t = t[t["date"].isin(observe.index)].copy()
    o = observe.loc[t["date"], ["rmm1", "rmm2"]].to_numpy(float)
    categorie = np.where(np.hypot(*o.T) >= 1, rmm.phases(o), 0)
    vrai = np.eye(9)[categorie]
    t["semaine"] = t.groupby("emise").cumcount() // 7 + 1
    t["note"] = ((t[CATEGORIES].to_numpy() - vrai) ** 2).sum(axis=1)
    t["note_climatologie"] = ((CLIMATOLOGIE - vrai) ** 2).sum(axis=1)
    t["active_prevue"], t["active"] = 1 - t["0"], (categorie > 0).astype(int)
    return t


def bilan(notes, jours=60):
    """Par semaine d'échéance, sur les `jours` derniers jours vérifiés."""
    if notes.empty:
        return notes
    recent = notes[notes["date"] > notes["date"].max() - pd.Timedelta(days=jours)]
    b = recent.groupby("semaine").agg(cas=("note", "size"), note=("note", "mean"), climatologie=("note_climatologie", "mean"))
    return b.assign(habituelle=[HABITUELLES[s] for s in b.index]).reset_index()


def reconstituer(debut="2026-11-24", fin="2026-12-31"):
    """Une seule fois : prévisions qui auraient été publiées avant le début de l'archivage."""
    import json
    import calibrer
    import prevoir
    from calculer_rmm import lire_rmm
    observe, reference = lire_rmm(), json.loads(calibrer.REFERENCE.read_text(encoding="utf-8"))
    for jour in pd.date_range(debut, fin):
        cep, gefs = (prevoir.dernier(nom, jour) for nom in prevoir.RUNS)
        if cep and gefs:
            archiver(prevoir.combiner(cep, gefs, observe[:jour - pd.Timedelta(days=1)], reference), jour, 1)


if __name__ == "__main__":
    reconstituer()
