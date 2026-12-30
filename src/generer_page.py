"""Construit docs/index.html et les graphiques à partir de data/rmm.csv."""
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import calibrer
import etat
import graphiques
import prevoir
import verifier
from calculer_rmm import DONNEES, lire_rmm
from etat import date_fr, nombre

PAGE = Path(__file__).resolve().parent.parent / "docs" / "index.html"
RETARD_MAX = 3  # jours avant d'afficher un avertissement

def section_previsions(rmm, maintenant, dossier):
    """Crée les visuels de prévision et renvoie leur section, vide si un modèle manque depuis trop longtemps."""
    aujourdhui = pd.Timestamp(maintenant.date())
    cep, gefs = (prevoir.dernier(nom, aujourdhui) for nom in prevoir.RUNS)
    if not cep or not gefs:
        return ""
    calibration = calibrer.charger()
    p = prevoir.combiner(cep, gefs, rmm, calibration)
    semaines = [(1 - p[0]).iloc[i:i + 7].mean() for i in (0, 7, 14)]
    titre = etat.titre_prevision(semaines)
    recales = [(run, prevoir.corriger(nom, v, calibration)) for nom, (run, v) in (("cep", cep), ("gefs", gefs))]
    graphiques.creer_previsions(rmm, *recales, p, titre, dossier)
    lignes = "\n".join(f"<tr><td>{date_fr(p.index[7 * i], False)} au {date_fr(p.index[7 * i + 6], False)}</td><td>{100 * s:.0f} %</td></tr>"
                       for i, s in enumerate(semaines))
    v = f"{cep[0]:%Y%m%d}"
    return f"""<section>
<h2>Prévision à trois semaines</h2>
<p class="titre">{titre}</p>
<table>
<thead><tr><th>Semaine du</th><th>MJO active</th></tr></thead>
<tbody>
{lignes}
</tbody>
</table>
<a href="prevision.png"><img src="prevision.png?{v}" width="1200" height="1420" alt="Trajectoires prévues de la MJO par les modèles européen et américain. {titre}."></a>
<a href="probabilites.png"><img src="probabilites.png?{v}" width="1600" height="1120" alt="Probabilité quotidienne de chaque phase de la MJO et d’une MJO faible."></a>
<p class="discret">Prévisions initialisées le {date_fr(cep[0], False)} (CEPMMT, 50 scénarios) et le {date_fr(gefs[0], False)} (NOAA, 31 scénarios).
Les modèles sont recalés et pondérés d’après {calibration["exemples"]} prévisions passées, et ce réglage est revu chaque jour.
Lors des tests, la phase d’une MJO active était exacte 84 % du temps la première semaine, 63 % la deuxième et 42 % la troisième ; à une phase près : 100 %, 98 % et 80 %.
Autre avis à consulter : la <a href="https://www.bom.gov.au/climate/mjo/">prévision du Bureau of Meteorology</a>.</p>
</section>"""


def section_verification(rmm, dossier):
    """Scores passés et suivi des prévisions archivées."""
    suivi = verifier.comparer_archive(rmm)
    if suivi.empty:
        return ""
    t = pd.read_csv(DONNEES / "scores_previsions.csv")
    graphiques.creer_verification(rmm, t, suivi, dossier)
    lignes = "\n".join(
        f"<tr><td>{l.echeance} jours</td><td>{verifier.NOMS[l.modele]}</td><td>{nombre(l.erreur)}</td><td>{nombre(l.habituelle)}</td></tr>"
        for l in verifier.bilan(suivi).itertuples())
    v = f"{rmm.index[-1]:%Y%m%d}"
    return f"""<section>
<h2>Vérification des prévisions</h2>
<a href="prevu_observe.png"><img src="prevu_observe.png?{v}" width="1600" height="960" alt="Amplitude de la MJO observée, et amplitude annoncée 7 jours plus tôt par les modèles européen et américain."></a>
<div class="tableau"><table>
<thead><tr><th>Échéance</th><th>Modèle</th><th>Erreur récente</th><th>Habituelle</th></tr></thead>
<tbody>
{lignes}
</tbody>
</table></div>
<p class="discret">Erreur sur RMM1 et RMM2 réunis : plus elle est petite, mieux c’est. Erreur récente : prévisions vérifiées sur les 60 derniers jours, archivées depuis le 24 novembre 2026.</p>
<a href="scores.png"><img src="scores.png?{v}" width="1600" height="960" alt="Corrélation entre prévisions et observations selon l’échéance, pour les modèles européen et américain."></a>
<p class="discret">Bandes : intervalle à 90 %. « MJO figée » suppose que rien ne change après le jour du départ.</p>
</section>"""


def construire(jours, maintenant, previsions="", verification=""):
    jour, rmm1, rmm2, phase, amplitude, provisoire = jours[-1]
    retard = (maintenant.date() - jour).days
    alerte = (f'<p class="alerte">⚠️ Dernière donnée disponible il y a {retard} jours : '
              "la source n’a pas été mise à jour.</p>") if retard > RETARD_MAX else ""
    titre, detail = etat.titre(rmm1, rmm2, phase, amplitude), etat.detail(rmm1, rmm2, phase, amplitude)

    def phase_fr(r1, r2, p, a):
        """Phase, ou « 2-3 » près d'une frontière quand la MJO n'est pas faible."""
        return p if etat.signal(a) == "faible" else "-".join(map(str, etat.phases_voisines(r1, r2, p)))

    lignes = "\n".join(
        f"<tr><td>{date_fr(j, annee=False)}{'*' if prov else ''}</td><td>{phase_fr(r1, r2, p, a)}</td><td>{nombre(a)}</td>"
        f"<td>{etat.signal(a)}</td>"
        f"<td>{nombre(r1)}</td><td>{nombre(r2)}</td></tr>"
        for j, r1, r2, p, a, prov in reversed(jours[-10:]))
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Suivi de la MJO | Météo Pédagogie</title>
<style>
:root {{ color-scheme: light dark; --fond:#f6f8fa; --carte:#fff; --encre:#14202b; --discret:#556472; --trait:#d9e0e6; --accent:#0b6b8a; }}
@media (prefers-color-scheme: dark) {{ :root {{ --fond:#0f161c; --carte:#182129; --encre:#eef3f6; --discret:#a3b1bc; --trait:#2c3842; --accent:#6cc5e0; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--fond); color:var(--encre); font:16px/1.5 system-ui,sans-serif; }}
main {{ max-width:760px; margin:auto; padding:32px 16px; }}
header {{ display:flex; align-items:center; gap:12px; margin-bottom:16px; }}
header p {{ margin:0; font-weight:700; }}
h1 {{ font-size:1rem; color:var(--discret); margin:0; }}
section {{ background:var(--carte); border:1px solid var(--trait); border-radius:12px; padding:24px; margin-bottom:16px; }}
h2 {{ font-size:1.1rem; margin:0 0 12px; }}
.titre {{ font-size:2rem; line-height:1.2; font-weight:700; margin:0 0 8px; color:var(--accent); }}
p {{ margin:0 0 8px; }}
.discret, footer {{ color:var(--discret); font-size:.9rem; }}
.alerte {{ border:1px solid currentColor; border-radius:8px; padding:12px; margin-bottom:16px; }}
.tableau {{ overflow-x:auto; }}
table {{ width:100%; border-collapse:collapse; font-variant-numeric:tabular-nums; white-space:nowrap; }}
th, td {{ text-align:right; padding:8px 0 8px 10px; border-bottom:1px solid var(--trait); }}
th {{ color:var(--discret); font-weight:600; font-size:.9rem; }}
th:first-child, td:first-child {{ text-align:left; padding-left:0; }}
tr:last-child td {{ border-bottom:0; }}
a {{ color:var(--accent); }}
img {{ display:block; width:100%; height:auto; border-radius:8px; margin-bottom:12px; }}
header img {{ width:48px; margin:0; border-radius:50%; }}
@media (max-width:520px) {{ section {{ padding:20px 16px; }} td, th {{ font-size:.85rem; }} th:nth-child(n+5), td:nth-child(n+5) {{ display:none; }} }}
</style>
</head>
<body>
<main>
<header><img src="logo.png" width="48" height="48" alt="Logo Météo Pédagogie"><div><h1>Suivi de la MJO (oscillation de Madden-Julian)</h1><p>Réalisation : <a href="https://x.com/MeteoPedagogie">@MeteoPedagogie</a></p></div></header>
{alerte}
<section>
<p class="titre">{titre}</p>
<p>{detail}</p>
<p class="discret">Amplitude {nombre(amplitude)} (MJO active à partir de 1), {'valeur provisoire' if provisoire else 'observation'} du {date_fr(jour)}.</p>
</section>
{previsions}
<section>
<h2>Diagramme de phase, 40 derniers jours</h2>
<a href="diagramme_phase.png"><img src="diagramme_phase.png?{jour:%Y%m%d}" width="1200" height="1360" alt="Trajectoire de la MJO dans le diagramme de phase du RMM. {titre} le {date_fr(jour)}, amplitude {nombre(amplitude)}."></a>
<p class="discret">Plus la courbe est loin du centre, plus la MJO est forte. Elle tourne en général dans le sens inverse des aiguilles d’une montre, de l’océan Indien vers le Pacifique.</p>
</section>
<section>
<h2>Amplitude et phase</h2>
<a href="amplitude.png"><img src="amplitude.png?{jour:%Y%m%d}" width="1600" height="900" alt="Amplitude quotidienne de la MJO sur 40 jours, avec le seuil d’activité de 1 et la phase des jours actifs."></a>
</section>
<section>
<h2>Les 10 derniers jours</h2>
<div class="tableau"><table>
<thead><tr><th>Date</th><th>Phase</th><th>Amplitude</th><th>Signal</th><th>RMM1</th><th>RMM2</th></tr></thead>
<tbody>
{lignes}
</tbody>
</table></div>
<p class="discret">* Valeur provisoire, révisée quand l’OLR observée est disponible (environ 4 jours).<br>« Limite » : amplitude entre 0,9 et 1,1. « 2-3 » : à moins de 3° de la frontière entre deux phases.</p>
</section>
{verification}
<footer>
<p>Indice RMM recalculé par Météo Pédagogie selon la méthode de Wheeler et Hendon (2004). Ce n’est pas l’indice officiel
du Bureau of Meteorology, mais il en est très proche : corrélation de 0,99 et même phase environ 9 jours sur 10, sur les années de test 2020-2022 et 2024-2026.</p>
<p>Sources du calcul quotidien : analyses des modèles du <a href="https://www.ecmwf.int/">CEPMMT</a> (Europe, IFS, licence CC-BY-4.0)
et de la <a href="https://www.noaa.gov/">NOAA</a> (États-Unis, GFS), à parts égales pour les vents ; OLR observée par satellite (NOAA CPC).
Calage : réanalyse ERA5 (contient des informations modifiées du service Copernicus Climate Change) et indice RMM du
<a href="https://www.bom.gov.au/climate/mjo/">Bureau of Meteorology</a> (Australie).</p>
<p>Page générée le {date_fr(maintenant)} à {maintenant:%H:%M} UTC. Réalisation : @MeteoPedagogie.</p>
</footer>
</main>
</body>
</html>
"""


def main():
    r, maintenant = lire_rmm(), datetime.now(timezone.utc)
    jours = [(l.Index.date(), l.rmm1, l.rmm2, l.phase, l.amplitude, l.provisoire) for l in r.itertuples()]
    PAGE.parent.mkdir(exist_ok=True)
    graphiques.creer(r)
    previsions = section_previsions(r, maintenant, PAGE.parent)
    PAGE.write_text(construire(jours, maintenant, previsions, section_verification(r, PAGE.parent)), encoding="utf-8")
    print(f"Page écrite : {PAGE}", "avec prévisions" if previsions else "sans prévisions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
