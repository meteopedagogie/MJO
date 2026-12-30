"""Moyennes quotidiennes 15°S-15°N du modèle IFS du CEPMMT (données ouvertes) : OLR, U850 et U200.

Vents : analyses de 00, 06, 12 et 18 UTC. OLR : rayonnement cumulé prévu sur 24 h depuis 00 UTC.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError

import numpy as np

from gfs import CYCLES, LONGITUDES, lire

BASE = "https://storage.googleapis.com/ecmwf-open-data/{j:%Y%m%d}/{h:02d}z/ifs/0p25/{f}/{j:%Y%m%d}{h:02d}0000-{e}h-{f}-fc"


def messages(jour, heure, echeance, voulus):
    """{(paramètre, niveau): message GRIB}. Le flux de 06 et 18 UTC s'est appelé « scda » puis « oper »."""
    for flux in ("oper", "scda"):
        base = BASE.format(j=jour, h=heure, e=echeance, f=flux)
        try:
            index = [json.loads(l) for l in lire(base + ".index").decode().splitlines()]
            break
        except HTTPError as e:
            if e.code not in (403, 404) or flux == "scda":
                raise
    trouves = {}
    for m in index:
        cle = (m["param"], m.get("levelist"))
        if cle in voulus:
            trouves[cle] = lire(base + ".grib2", f"{m['_offset']}-{m['_offset'] + m['_length'] - 1}")
    return trouves


def bande(grib):
    import eccodes
    g = eccodes.codes_new_from_message(grib)
    v = eccodes.codes_get_values(g).reshape(721, 1440)
    premiere = eccodes.codes_get(g, "longitudeOfFirstGridPointInDegrees")
    eccodes.codes_release(g)
    v = np.roll(v, int(round((premiere % 360) / 0.25)), axis=1)  # première colonne à 0°E
    lat = np.arange(721) * -0.25 + 90
    zone = np.abs(lat) <= 15
    x = np.average(v[zone], axis=0, weights=np.cos(np.radians(lat[zone])))
    return np.roll(x, 5).reshape(144, 10).mean(axis=1)  # moyenne de 10 points autour de chaque longitude


def un_jour(jour):
    """{champ: 144 longitudes}, ou None si les vents manquent ; l'OLR peut manquer seule (NaN)."""
    try:
        vents = [messages(jour, h, 0, {("u", "850"), ("u", "200")}) for h in CYCLES]
        r = {f"u{n}": np.mean([bande(v[("u", n)]) for v in vents], axis=0) for n in ("850", "200")}
    except (OSError, KeyError) as erreur:
        print(f"CEPMMT {jour:%Y-%m-%d} : {type(erreur).__name__} {erreur}", file=sys.stderr)
        return None
    try:
        r["olr"] = -bande(messages(jour, 0, 24, {("ttr", None)})[("ttr", None)]) / 86400
    except (OSError, KeyError):
        r["olr"] = np.full(144, np.nan)
    return r


def lire_jours(dates, taches=8):
    with ThreadPoolExecutor(taches) as groupe:
        return {j: v for j, v in zip(dates, groupe.map(un_jour, dates)) if v is not None}


if __name__ == "__main__":  # extraction d'une archive : cep.py DEBUT FIN
    import pandas as pd
    r = lire_jours(pd.date_range(*sys.argv[1:3]), 16)
    np.savez_compressed("cep.npz", dates=np.array(list(r), dtype="datetime64[D]"),
                        **{c: np.array([v[c] for v in r.values()], dtype="float32") for c in ("olr", "u850", "u200")})
    olr = [j for j, v in r.items() if np.isfinite(v["olr"]).all()]
    print("CEPMMT", len(r), "jours", min(r, default=None), max(r, default=None), "| OLR", len(olr), min(olr, default=None), max(olr, default=None))
