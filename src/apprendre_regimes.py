"""Construit les régimes de temps et mesure leur lien avec les phases de la MJO.

Usage : apprendre_regimes.py DOSSIER_EXTRAITS FICHIER_RMM_DU_BOM
DOSSIER_EXTRAITS contient z500_era5.npz, z500_gfs.npz et z500_cep.npz (branche donnees-z500, z500.py).
Écrit data/modele_regimes.npz, data/regimes.csv, data/z500_dernier.npz et data/lien_mjo_regimes.csv.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.ndimage import uniform_filter1d

import regimes as rg
import rmm
import z500
from calculer_rmm import DONNEES
from historique import lire_bom

FENETRES = {"0-4": (0, 5), "5-9": (5, 10), "10-14": (10, 15), "15-19": (15, 20), "20-25": (20, 26)}
JOURS, PERMUTATIONS = 151, 2000


def lire(dossier, nom):
    with np.load(Path(dossier) / f"z500_{nom}.npz") as f:
        return pd.DatetimeIndex(f["dates"]), f["z"].astype(float) / 10 + 5500


def assembler(dossier):
    """ERA5 jusqu'en 2022, puis moyenne du GFS et du CEPMMT ramenés au niveau d'ERA5."""
    (te, ze), (tg, zg), (tc, zc) = (lire(dossier, n) for n in ("era5", "gfs", "cep"))
    biais_gfs = ze[te.isin(tg)].mean(axis=0) - zg[tg.isin(te)].mean(axis=0)
    biais_cep = (zg[tg.isin(tc)] + biais_gfs).mean(axis=0) - zc[tc.isin(tg)].mean(axis=0)
    dates = pd.date_range(te[0], tg[-1])
    z = np.full((len(dates), *ze.shape[1:]), np.nan)
    z[dates.isin(te)] = ze
    cep = dict(zip(tc, zc + biais_cep))
    for j, v in zip(tg, zg + biais_gfs):
        if j > te[-1]:
            z[dates.get_loc(j)] = (v + cep[j]) / 2 if j in cep else v
    return dates, z, biais_gfs, biais_cep


def k_moyennes(x, k, graine):
    c = x[np.random.default_rng(graine).choice(len(x), k, False)]
    for _ in range(300):
        l = ((x[:, None] - c) ** 2).sum(axis=2).argmin(axis=1)
        nouveau = np.array([x[l == q].mean(axis=0) for q in range(k)])
        if np.allclose(c, nouveau):
            break
        c = nouveau
    return c, ((x - c[l]) ** 2).sum()


def construire(dates, z):
    base = (dates.year >= 1991) & (dates.year <= 2020)
    m = {"saison": np.linalg.lstsq(rg.saison(dates[base]), z[base].reshape(base.sum(), -1), rcond=None)[0], "tendance": np.zeros(2)}
    aire = np.cos(np.radians(z500.LATITUDES))[:, None] * np.ones(z.shape[2])
    moyenne_domaine = (rg.anomalies(z, dates, m) * aire).sum(axis=(1, 2)) / aire.sum()
    m["tendance"] = np.polyfit(np.asarray((dates - rg.ORIGINE).days) / 365.25, moyenne_domaine, 1)
    a = rg.anomalies(z, dates, m)
    hiver = dates.month.isin(rg.HIVER) & (dates < "2024-11-01")
    x = (a[hiver] * rg.poids()).reshape(hiver.sum(), -1)
    m["moyenne"] = x.mean(axis=0)
    m["eof"] = np.linalg.svd(x - m["moyenne"], full_matrices=False)[2][:14]
    centres, _ = min((k_moyennes((x - m["moyenne"]) @ m["eof"].T, 4, g) for g in range(20)), key=lambda r: r[1])
    # Nom de chaque groupe d'après sa carte.
    cartes = (centres @ m["eof"] + m["moyenne"]).reshape(4, *z.shape[1:]) / rg.poids()
    boite = lambda lat, lon: cartes[:, (z500.LATITUDES >= lat[0]) & (z500.LATITUDES <= lat[1])][
        :, :, (z500.LONGITUDES >= lon[0]) & (z500.LONGITUDES <= lon[1])].mean(axis=(1, 2))
    islande, scandinavie, atlantique = boite((60, 72), (-50, -15)), boite((57, 70), (10, 30)), boite((47, 60), (-40, -15))
    ordre = [islande.argmin(), islande.argmax(), scandinavie.argmax(), atlantique.argmax()]
    if len(set(ordre)) != 4:
        raise ValueError("régimes non reconnus")
    m["centres"] = centres[ordre]
    return m, a


def lien(dates, regime, mjo):
    """Écart de fréquence de chaque régime après chaque phase active, testé en permutant les hivers."""
    r = mjo.reindex(dates).to_numpy()
    amplitude = np.hypot(*r.T)
    phase = np.where(amplitude >= 1, rmm.phases(np.nan_to_num(r)), 0)
    debuts = [dates.get_loc(pd.Timestamp(y, 11, 1)) for y in range(1979, dates[-1].year)]
    decouper = lambda v: np.array([v[i:i + JOURS] for i in debuts])
    phases, present = decouper(phase), np.stack([decouper(regime) == q for q in range(4)], axis=-1).astype(float)
    ecart = present - uniform_filter1d(present.mean(axis=0), 31, axis=0, mode="nearest")

    def frequences(p, e):
        sortie = np.zeros((8, 26, 4))
        for d in range(26):
            masque = np.stack([p[:, :JOURS - d] == q for q in range(1, 9)], axis=-1).reshape(-1, 8).astype(float)
            sortie[:, d] = masque.T @ e[:, d:].reshape(-1, 4) / masque.sum(axis=0)[:, None]
        return np.stack([sortie[:, a:b].mean(axis=1) for a, b in FENETRES.values()], axis=1)

    vrai, hasard = frequences(phases, ecart), np.random.default_rng(0)
    tirages = np.array([frequences(phases[hasard.permutation(len(phases))], ecart) for _ in range(PERMUTATIONS)])
    p = ((np.abs(tirages) >= np.abs(vrai)).sum(axis=0) + 1) / (PERMUTATIONS + 1)
    moitie = len(phases) // 2
    anciens, recents = frequences(phases[:moitie], ecart[:moitie]), frequences(phases[moitie:], ecart[moitie:])
    normale = present.mean(axis=(0, 1))
    return pd.DataFrame([(q + 1, f, rg.NOMS[g], *np.round([100 * normale[g], *(100 * v[q, i, g] for v in (vrai, anciens, recents))], 1), round(p[q, i, g], 4))
                         for q in range(8) for i, f in enumerate(FENETRES) for g in range(4)],
                        columns="phase jours_apres regime frequence_normale ecart ecart_1979_2001 ecart_2002_2025 p".split())


def main():
    dates, z, biais_gfs, biais_cep = assembler(sys.argv[1])
    m, a = construire(dates, z)
    np.savez_compressed(DONNEES / "modele_regimes.npz", **{c: v.astype("float32") for c, v in m.items() if c != "tendance"},
                        tendance=m["tendance"], biais_gfs=biais_gfs.astype("float32"), biais_cep=biais_cep.astype("float32"))
    m = rg.charger_modele()
    regime, accord = rg.classer(rg.anomalies(z, dates, m), m)
    pd.DataFrame({"regime": regime, "accord": accord.round(3)}, index=dates.rename("date")).to_csv(rg.FICHIER, date_format="%Y-%m-%d")
    np.savez_compressed(rg.CARTE, date=np.datetime64(dates[-1], "D"), anomalie=a[-1].astype("float32"))
    hiver = dates.month.isin(rg.HIVER)
    print("Fréquences d'hiver :", {n: round(float((regime[hiver] == q).mean()), 2) for q, n in enumerate(rg.NOMS)},
          "| accord médian", round(float(np.median(accord[hiver])), 2), "| quantile 15 %", round(float(np.quantile(accord[hiver], 0.15)), 2))
    t = lien(dates, regime, lire_bom(sys.argv[2]))
    t.to_csv(DONNEES / "lien_mjo_regimes.csv", index=False)
    print(t[t["jours_apres"] == "10-14"].pivot(index="regime", columns="phase", values="ecart").to_string())
    print("Significatifs à 5 % :", int((t["p"] < 0.05).sum()), "sur", len(t))


if __name__ == "__main__":
    main()
