"""Prévisions d'ensemble du CEPMMT (50 scénarios, 15 jours) et de la NOAA (GEFS, 31 scénarios, 35 jours).

Pour chaque scénario et chaque jour : moyennes 15°S-15°N de l'OLR, U850 et U200.
Vents : moyenne des échéances de 00 et 12 UTC. OLR : moyenne sur la journée.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import cep
from gfs import lire

JOURS = {"cep": 15, "gefs": 35}
MEMBRES = {"cep": list(range(1, 51)), "gefs": list(range(31))}  # 0 : scénario de contrôle du GEFS
CEP = "https://storage.googleapis.com/ecmwf-open-data/{j:%Y%m%d}/00z/ifs/0p25/enfo/{j:%Y%m%d}000000-{h}h-enfo-ef"
GEFS = "https://noaa-gefs-pds.s3.amazonaws.com/gefs.{j:%Y%m%d}/00/atmos/pgrb2ap5/{m}.t00z.pgrb2a.0p50.f{h:03d}"


def bande_gefs(grib):
    import eccodes
    g = eccodes.codes_new_from_message(grib)
    v = eccodes.codes_get_values(g).reshape(361, 720)
    eccodes.codes_release(g)
    lat = 90 - np.arange(361) * 0.5
    zone = np.abs(lat) <= 15
    x = np.average(v[zone], axis=0, weights=np.cos(np.radians(lat[zone])))
    return np.roll(x, 2).reshape(144, 5).mean(axis=1)


def cep_echeance(run, h, membres, groupe):
    """{(membre, champ): bande} à l'échéance h (heures)."""
    base = CEP.format(j=run, h=h)
    voulus = {}
    for ligne in lire(base + ".index").decode().splitlines():
        m = json.loads(ligne)
        champ = {("u", "850"): "u850", ("u", "200"): "u200", ("ttr", None): "olr"}.get((m["param"], m.get("levelist")))
        if m["type"] != "pf" or int(m["number"]) not in membres or not champ:
            continue
        if (champ == "olr" and h % 24 == 0 and h > 0) or (champ != "olr" and h < 24 * JOURS["cep"]):
            voulus[int(m["number"]), champ] = f"{m['_offset']}-{m['_offset'] + m['_length'] - 1}"
    bandes = groupe.map(lambda o: cep.bande(lire(base + ".grib2", o)), voulus.values())
    return dict(zip(voulus, bandes))


def lire_cep(run, membres, taches):
    n, rang = JOURS["cep"], {m: i for i, m in enumerate(membres)}
    r = np.zeros((len(membres), n, 3, 144))
    cumul = np.zeros((len(membres), n + 1, 144))
    with ThreadPoolExecutor(taches) as groupe:
        for h in range(0, 24 * n + 1, 12):
            champs = cep_echeance(run, h, rang, groupe)
            attendu = len(membres) * ((2 if h < 24 * n else 0) + (h % 24 == 0 and h > 0))
            if len(champs) != attendu:
                raise ValueError(f"CEPMMT {run:%Y-%m-%d} +{h} h : {len(champs)} champs sur {attendu}")
            for (m, c), b in champs.items():
                if c == "olr":
                    cumul[rang[m], h // 24] = -b
                else:
                    r[rang[m], h // 24, 1 if c == "u850" else 2] += b / 2
    r[:, :, 0] = np.diff(cumul, axis=1) / 86400
    return r


def lire_gefs(run, membres, taches):
    n = JOURS["gefs"]
    r = np.zeros((len(membres), n, 3, 144))

    def fichier(tache):
        i, jour, h = tache
        nom = "gec00" if membres[i] == 0 else f"gep{membres[i]:02d}"
        url = GEFS.format(j=run, m=nom, h=24 * jour + h)
        lignes = lire(url + ".idx").decode().splitlines()
        sortie = []
        for k, ligne in enumerate(lignes):
            c = (0 if "ULWRF:top of atmosphere" in ligne and h > 0 else
                 1 if ":UGRD:850 mb:" in ligne and h in (0, 12) else
                 2 if ":UGRD:200 mb:" in ligne and h in (0, 12) else None)
            if c is not None:
                fin = int(lignes[k + 1].split(":")[1]) - 1 if k + 1 < len(lignes) else ""
                sortie.append((c, bande_gefs(lire(url, f"{ligne.split(':')[1]}-{fin}"))))
        return i, jour, sortie

    taches_ = [(i, j, h) for i in range(len(membres)) for j in range(n) for h in (0, 6, 12, 18, 24)]
    compte = np.zeros((len(membres), n, 3), int)
    with ThreadPoolExecutor(taches) as groupe:
        for i, j, sortie in groupe.map(fichier, taches_):
            for c, b in sortie:
                r[i, j, c] += b
                compte[i, j, c] += 1
    if (compte != [4, 2, 2]).any():
        raise ValueError(f"GEFS {run:%Y-%m-%d} : champs manquants")
    return r / compte[..., None]


def lire_run(modele, run, membres=None, taches=32):
    """Tableau (scénarios, jours, [OLR, U850, U200], 144 longitudes) ; le jour 0 est celui du run."""
    return {"cep": lire_cep, "gefs": lire_gefs}[modele](run, membres or MEMBRES[modele], taches)


if __name__ == "__main__":  # extraction : previsions.py MODELE NB_SCENARIOS DATE [DATE...]
    import pandas as pd
    modele, nombre = sys.argv[1], int(sys.argv[2])
    for d in sys.argv[3:]:
        run = pd.Timestamp(d)
        try:
            r = lire_run(modele, run, MEMBRES[modele][:nombre], 48)
        except Exception as e:
            print(f"{modele} {d} : {type(e).__name__} {e}", file=sys.stderr)
            continue
        np.savez_compressed(f"{modele}_{run:%Y%m%d}.npz", x=r.astype("float16"))
        print(modele, d, r.shape, r.mean(axis=(0, 1, 3)).round(1), flush=True)
