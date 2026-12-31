"""Prévisions passées de la base internationale S2S (https://ecds.ecmwf.int), même format que rejeux.py.

Vents : moyenne de 00 UTC au début et à la fin de chaque jour (un seul relevé quotidien dans la base).
OLR : rayonnement cumulé, ramené à une moyenne quotidienne.

Usage : rejeux_s2s.py CENTRE PART NOMBRE [NOMBRE_DE_DATES]   (clé dans CDSAPI_KEY)
"""
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from calculer_rmm import charger_modele
from rejeux import ecarts_rmm

JOURS = 35
ANNEES = {"ecmwf": range(2006, 2026)}
# Un départ toutes les deux semaines, jours impairs, dans l'ordre d'un balayage de l'année de plus en plus fin
DATES = {"ecmwf": [f"{m:02d}-{j:02d}" for j in (1, 15) for m in (1, 7, 4, 10, 2, 8, 5, 11, 3, 9, 6, 12)]}


def demander(centre, date, annees, variable, fichier):
    import cdsapi
    m, j = date.split("-")
    demande = {"origin": centre, "year": "2026", "month": m, "day": j, "time": "00:00", "hyear": [str(a) for a in annees], "hmonth": [m], "hday": [j],
               "variable": [variable], "forecast_type": "perturbed_forecast", "leadtime_hour": [str(24 * k) for k in range(JOURS + 1)],
               "data_format": "grib", "area": [15, -180, -15, 180]}
    demande |= {"level_type": "pressure", "level_value": ["850_hpa", "200_hpa"]} if variable == "u_component_of_wind" else {"level_type": "single_level"}
    cdsapi.Client(url="https://ecds.ecmwf.int/api", key=os.environ["CDSAPI_KEY"].strip(), quiet=False, retry_max=5, sleep_max=30).retrieve("s2s-reforecasts", demande, fichier)


def lire(fichier):
    """{(départ, scénario, champ, échéance en jours): 144 longitudes}"""
    import eccodes
    r, lon = {}, np.arange(0, 360, 2.5)
    with open(fichier, "rb") as f:
        while (g := eccodes.codes_grib_new_from_file(f)) is not None:
            cle = lambda c: eccodes.codes_get(g, c)
            ni, nj = cle("Ni"), cle("Nj")
            lat = np.linspace(cle("latitudeOfFirstGridPointInDegrees"), cle("latitudeOfLastGridPointInDegrees"), nj)
            assert nj == 21 and abs(lat).max() < 15.01, lat
            x = np.average(eccodes.codes_get_values(g).reshape(nj, ni), axis=0, weights=np.cos(np.radians(lat)))
            debut, pas = cle("longitudeOfFirstGridPointInDegrees"), cle("iDirectionIncrementInDegrees")
            valeurs = np.interp(lon, (debut + pas * np.arange(ni)) % 360, x, period=360)
            depart = str(cle("hdate")) if eccodes.codes_is_defined(g, "hdate") else str(cle("dataDate"))
            niveau = {"850": 1, "200": 2}.get(str(cle("level")), 0) if cle("typeOfLevel") == "isobaricInhPa" else 0
            r[depart, cle("number"), niveau, int(cle("endStep")) // 24] = valeurs
            eccodes.codes_release(g)
    return r


def assembler(vents, olr):
    """{départ: (scénarios, jours, 3 champs, 144)}"""
    sortie, tout = {}, {**vents, **olr}
    for d in sorted({c[0] for c in vents}):
        scenarios = sorted({c[1] for c in vents if c[0] == d})
        x = np.zeros((len(scenarios), JOURS, 3, 144))
        try:
            for i, s in enumerate(scenarios):
                for champ in (1, 2):
                    u = np.array([tout[d, s, champ, k] for k in range(JOURS + 1)])
                    x[i, :, champ] = (u[:-1] + u[1:]) / 2
                cumul = np.array([tout.get((d, s, 0, k), np.zeros(144) if k == 0 else None) for k in range(JOURS + 1)])
                x[i, :, 0] = -np.diff(cumul, axis=0) / 86400
        except (KeyError, TypeError) as e:
            print(f"{d} : incomplet, {type(e).__name__} {e}", file=sys.stderr, flush=True)
            continue
        sortie[pd.Timestamp(d)] = x
    return sortie


def main(centre, part=0, nombre=1, limite=None):
    modele, manques = charger_modele(), 0
    for date in DATES[centre][:int(limite) if limite else None][int(part)::int(nombre)]:
        fichier, debut = Path(f"{centre}_{date}.npz"), time.time()
        try:
            demander(centre, date, ANNEES[centre], "u_component_of_wind", "u.grib")
            print(date, "vents", round(time.time() - debut), "s", flush=True)
            demander(centre, date, ANNEES[centre], "top_net_thermal_radiation", "olr.grib")
            r = assembler(lire("u.grib"), lire("olr.grib"))
            np.savez_compressed(fichier, runs=np.array(list(r), dtype="datetime64[D]"), moyenne=np.array([x.mean(axis=0) for x in r.values()], dtype="float16"),
                                ecarts=np.array([ecarts_rmm(x, d, modele) for d, x in r.items()], dtype="float16"))
            x = np.array([x.mean(axis=(0, 1, 3)) for x in r.values()]).mean(axis=0)
            print(centre, date, len(r), "départs", next(iter(r.values())).shape, x.round(1), round(time.time() - debut), "s", flush=True)
        except Exception as e:
            manques += 1
            print(f"{centre} {date} : {type(e).__name__} {str(e)[:600]} {getattr(getattr(e, 'response', None), 'text', '')[:3000]}", file=sys.stderr, flush=True)
    return 1 if manques else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
