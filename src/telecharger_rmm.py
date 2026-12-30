"""Télécharge le RMM officiel du BoM, le contrôle, puis met à jour data/rmm.csv.

En cas d'échec, l'archive existante n'est jamais modifiée et le code de sortie est 1.
"""
import csv
import math
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

URL = "https://www.bom.gov.au/clim_data/IDCKGEM000/rmm.74toRealtime.txt"
# L'ancienne adresse (/climate/mjo/graphics/) répond encore mais s'arrête en février 2024.
AGENT = "suivi-MJO/1.0 (+https://github.com/meteopedagogie/MJO)"
ARCHIVE = Path(__file__).resolve().parent.parent / "data" / "rmm.csv"
MINIMUM_JOURS = 15000  # le fichier commence en juin 1974


def telecharger(url=URL, essais=3, pause=20):
    for essai in range(1, essais + 1):
        try:
            requete = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(requete, timeout=60) as reponse:
                return reponse.read().decode("utf-8", errors="replace")
        except OSError as erreur:
            print(f"Essai {essai}/{essais} : {erreur}", file=sys.stderr)
            if essai == essais:
                raise
            time.sleep(pause)


def lire(texte):
    """Renvoie [(date, rmm1, rmm2, phase, amplitude)], sans les jours manquants (1.E36 ou 999)."""
    jours = []
    for ligne in texte.splitlines():
        champs = ligne.split()
        try:
            jour = date(int(champs[0]), int(champs[1]), int(champs[2]))
            rmm1, rmm2 = float(champs[3]), float(champs[4])
            phase, amplitude = int(float(champs[5])), float(champs[6])
        except (ValueError, IndexError, OverflowError):
            continue  # en-tête ou ligne illisible
        if abs(rmm1) > 100 or abs(rmm2) > 100 or not 1 <= phase <= 8:
            continue
        jours.append((jour, rmm1, rmm2, phase, amplitude))
    return jours


def controler(jours, derniere_connue=None, minimum=MINIMUM_JOURS):
    if len(jours) < minimum:
        raise ValueError(f"fichier incomplet : {len(jours)} jours lus")
    if any(b[0] <= a[0] for a, b in zip(jours, jours[1:])):
        raise ValueError("dates en désordre ou en double")
    if jours[-1][0] > date.today():
        raise ValueError(f"date dans le futur : {jours[-1][0]}")
    if derniere_connue and jours[-1][0] < derniere_connue:
        raise ValueError(f"le fichier recule : {jours[-1][0]} après {derniere_connue}")
    for jour, rmm1, rmm2, _, amplitude in jours[-365:]:
        if abs(math.hypot(rmm1, rmm2) - amplitude) > 0.02:
            raise ValueError(f"amplitude incohérente le {jour}")


def lire_archive(chemin=ARCHIVE):
    if not chemin.exists():
        return []
    with chemin.open(encoding="utf-8", newline="") as f:
        return [(date.fromisoformat(l["date"]), float(l["rmm1"]), float(l["rmm2"]),
                 int(l["phase"]), float(l["amplitude"])) for l in csv.DictReader(f)]


def ecrire_archive(jours, chemin=ARCHIVE):
    chemin.parent.mkdir(exist_ok=True)
    provisoire = chemin.with_suffix(".tmp")
    with provisoire.open("w", encoding="utf-8", newline="") as f:
        sortie = csv.writer(f, lineterminator="\n")
        sortie.writerow(["date", "rmm1", "rmm2", "phase", "amplitude"])
        for jour, rmm1, rmm2, phase, amplitude in jours:
            sortie.writerow([jour, f"{rmm1:.4f}", f"{rmm2:.4f}", phase, f"{amplitude:.4f}"])
    provisoire.replace(chemin)


def main():
    archive = lire_archive()
    try:
        jours = lire(telecharger())
        controler(jours, archive[-1][0] if archive else None)
    except (OSError, ValueError) as erreur:
        print(f"Échec, archive conservée : {erreur}", file=sys.stderr)
        return 1
    ecrire_archive(jours)
    print(f"{len(jours)} jours, dernière observation : {jours[-1][0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
