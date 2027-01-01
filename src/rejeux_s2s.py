"""Prévisions passées du CEPMMT et du Canada (base S2S), même format que rejeux.py : un fichier par date de départ, 20 ans chacun.

Usage : rejeux_s2s.py CENTRE PREMIER DERNIER [DOSSIER_DEJA_FAIT]   (rangs dans DATES ; clé dans CDSAPI_KEY)
"""
import sys
from pathlib import Path

import numpy as np

from calculer_rmm import charger_modele
from rejeux import ecarts_rmm
from s2s import telecharger

ANNEES = {"ecmwf": range(2006, 2026), "eccc": range(2001, 2021)}
# Un départ toutes les deux semaines environ : jours impairs (CEPMMT) qui tombent un lundi ou un jeudi en 2026 (Canada)
DATES = "01-01 02-23 04-23 06-15 08-13 10-05 12-03 01-29 03-23 05-21 07-13 09-07 11-05 01-15 03-09 05-07 06-29 08-27 10-19 12-17 02-09 04-09 06-01 07-27 09-21 11-19".split()


def main(centre, premier, dernier, faits=""):
    """Une demande à la fois, comme l'exige la base."""
    modele, manques = charger_modele(), 0
    for date in DATES[int(premier):int(dernier)]:
        fichier, (m, j) = Path(f"{centre}_{date}.npz"), date.split("-")
        if faits and (Path(faits) / fichier.name).exists():
            continue
        try:
            r = telecharger("s2s-reforecasts", {"origin": centre, "year": "2026", "month": m, "day": j, "hyear": [str(a) for a in ANNEES[centre]],
                                                "hmonth": [m], "hday": [j]}, essais=9)
            np.savez_compressed(fichier, runs=np.array(list(r), dtype="datetime64[D]"), moyenne=np.array([x.mean(axis=0) for x in r.values()], dtype="float16"),
                                ecarts=np.array([ecarts_rmm(x, d, modele) for d, x in r.items()], dtype="float16"))
            print(centre, date, len(r), "départs", flush=True)
        except Exception as e:
            manques += 1
            print(f"{centre} {date} : {type(e).__name__} {str(e)[:600]}", file=sys.stderr, flush=True)
            if "queued requests" in str(e):
                break
    return 1 if manques else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
