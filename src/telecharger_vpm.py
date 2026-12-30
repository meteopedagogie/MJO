"""Télécharge l'indice VPM de la NOAA, le contrôle, puis met à jour data/vpm.csv.

Le VPM (Velocity Potential MJO index) combine les vents à 850 et 200 hPa et le potentiel
de vitesse à 200 hPa. Il remplace ici le RMM du BoM, qui refuse les accès automatiques (403).
En cas d'échec, l'archive existante n'est jamais modifiée et le code de sortie est 1.
"""
import csv
import math
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

URL = "https://psl.noaa.gov/mjo/mjoindex/vpm.1x.CORe.txt"
AGENT = "suivi-MJO/1.0 (+https://github.com/meteopedagogie/MJO)"
ARCHIVE = Path(__file__).resolve().parent.parent / "data" / "vpm.csv"
MINIMUM_JOURS = 12000  # le fichier commence en mai 1990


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


def phase_mjo(x, y):
    """Phase 1 à 8 dans le plan (RMM1, RMM2), convention de Wheeler et Hendon (2004)."""
    angle = math.degrees(math.atan2(y, x)) % 360
    return int(((angle - 180) % 360) // 45) % 8 + 1


def lire(texte):
    """Renvoie [(date, x, y, phase, amplitude)] dans le repère du RMM, sans les jours manquants.

    Colonnes de la NOAA : année, mois, jour, heure, PC1, PC2, amplitude.
    Repère du RMM : RMM1 ≈ -PC1 et RMM2 ≈ PC2 (signe établi par comparaison avec le BoM).
    """
    jours = []
    for ligne in texte.splitlines():
        champs = ligne.split()
        try:
            jour = date(int(champs[0]), int(champs[1]), int(champs[2]))
            pc1, pc2, amplitude = (float(c) for c in champs[4:7])
        except (ValueError, IndexError):
            continue  # en-tête ou ligne illisible
        if not all(abs(v) < 10 for v in (pc1, pc2, amplitude)):
            continue  # valeur manquante
        jours.append((jour, -pc1, pc2, phase_mjo(-pc1, pc2), amplitude))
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
    for jour, x, y, _, amplitude in jours[-365:]:
        if abs(math.hypot(x, y) - amplitude) > 0.02:
            raise ValueError(f"amplitude incohérente le {jour}")


def lire_archive(chemin=ARCHIVE):
    if not chemin.exists():
        return []
    with chemin.open(encoding="utf-8", newline="") as f:
        return [(date.fromisoformat(l["date"]), float(l["rmm1_equiv"]), float(l["rmm2_equiv"]),
                 int(l["phase"]), float(l["amplitude"])) for l in csv.DictReader(f)]


def ecrire_archive(jours, chemin=ARCHIVE):
    chemin.parent.mkdir(exist_ok=True)
    provisoire = chemin.with_suffix(".tmp")
    with provisoire.open("w", encoding="utf-8", newline="") as f:
        sortie = csv.writer(f, lineterminator="\n")
        sortie.writerow(["date", "rmm1_equiv", "rmm2_equiv", "phase", "amplitude"])
        for jour, x, y, phase, amplitude in jours:
            sortie.writerow([jour, f"{x:.4f}", f"{y:.4f}", phase, f"{amplitude:.4f}"])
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
