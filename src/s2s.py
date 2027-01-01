"""Prévisions du CEPMMT à 46 jours, lues dans la base internationale S2S (https://ecds.ecmwf.int, licence CC BY 4.0).

100 scénarios, un calcul par jour, disponible avec 48 heures de retard. La base demande d'envoyer une seule requête à la
fois : ne jamais paralléliser. Clé dans CDSAPI_KEY.

Vents : moyenne de 00 UTC au début et à la fin de chaque jour (un seul relevé quotidien dans la base).
OLR : rayonnement cumulé, ramené à une moyenne quotidienne.
"""
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

JOURS = 35


def demander(base, demande, variable, fichier, essais, attente=600):
    """Une requête ; si la file de la base est pleine, attend avant de redemander, `essais` fois au plus."""
    import cdsapi
    demande = {**demande, "time": "00:00", "variable": [variable], "forecast_type": "perturbed_forecast",
               "leadtime_hour": [str(24 * k) for k in range(JOURS + 1)], "data_format": "grib", "area": [15, -180, -15, 180]}
    demande |= {"level_type": "pressure", "level_value": ["850_hpa", "200_hpa"]} if variable == "u_component_of_wind" else {"level_type": "single_level"}
    client = cdsapi.Client(url="https://ecds.ecmwf.int/api", key=os.environ["CDSAPI_KEY"].strip(), quiet=True, retry_max=3, sleep_max=30)
    for essai in range(essais):
        try:
            return client.retrieve(base, demande, str(fichier))
        except Exception as e:
            if "queued requests" not in str(e) or essai == essais - 1:
                raise
            print(f"File de la base pleine, nouvelle demande dans {attente // 60} minutes", flush=True)
            time.sleep(attente)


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


def telecharger(base, demande, essais):
    """{départ: (scénarios, jours, [OLR, U850, U200], 144 longitudes)}"""
    with tempfile.TemporaryDirectory() as dossier:
        fichiers = [Path(dossier) / f"{n}.grib" for n in ("vents", "olr")]
        for v, f in zip(("u_component_of_wind", "top_net_thermal_radiation"), fichiers):
            demander(base, demande, v, f, essais)
        return assembler(*map(lire, fichiers))


def lire_run(run):
    return telecharger("s2s-forecasts", {"origin": "ecmwf", "year": f"{run:%Y}", "month": f"{run:%m}", "day": f"{run:%d}"}, essais=2)[run]
