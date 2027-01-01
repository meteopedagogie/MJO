"""Construit docs/index.html, docs/synthese.json, la situation du README et les graphiques à partir de data/rmm.csv."""
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import calibrer
import etat
import graphiques
import prevoir
import publiees
import regimes
import verifier
from calculer_rmm import DONNEES, lire_rmm
from etat import date_fr, nombre

PAGE = Path(__file__).resolve().parent.parent / "docs" / "index.html"
README = PAGE.parent.parent / "README.md"
RETARD_MAX = 3  # jours avant d'afficher un avertissement

def section_previsions(rmm, maintenant, dossier):
    """(section, données de synthèse) ; vides si un modèle manque depuis trop longtemps."""
    aujourdhui = pd.Timestamp(maintenant.date())
    cep, gefs = (prevoir.dernier(nom, aujourdhui) for nom in prevoir.RUNS)
    if not cep or not gefs:
        return "", None
    calibration = calibrer.charger()
    cep46 = prevoir.dernier("cep46", aujourdhui, prevoir.AGE_MAX_LONG)
    p = prevoir.combiner(cep, gefs, rmm, calibration, cep46)
    publiees.archiver(p, aujourdhui)
    debuts = range(0, len(p), 7)
    semaines = [(1 - p[0]).iloc[i:i + 7].mean() for i in debuts]
    exacte, voisine = ([0.84, 0.63, 0.43, 0.35], [1.0, 0.98, 0.88, 0.78]) if cep46 else ([0.84, 0.63, 0.42], [1.0, 0.98, 0.80])
    pourcents = lambda v: ", ".join(f"{100 * x:.0f} %" for x in v)
    titre = etat.titre_prevision(semaines)
    recales = [(run, prevoir.corriger(nom, v, calibration)) for nom, (run, v) in (("cep", cep), ("gefs", gefs))]
    graphiques.creer_previsions(rmm, *recales, p, titre, dossier, cep46)
    v = f"{cep[0]:%Y%m%d}"
    donnees = {
        "titre": titre, "runs": {"CEPMMT": f"{cep[0]:%Y-%m-%d}", "NOAA GEFS": f"{gefs[0]:%Y-%m-%d}",
                                  **({"CEPMMT 46 jours": f"{cep46[0]:%Y-%m-%d}"} if cep46 else {})},
        "semaines": [{"du": f"{p.index[i]:%Y-%m-%d}", "au": f"{p.index[i + 6]:%Y-%m-%d}", "probabilite_mjo_active": round(float((1 - p[0]).iloc[i:i + 7].mean()), 2),
                      "probabilites_phases": {str(q): round(float(p[q].iloc[i:i + 7].mean()), 2) for q in range(1, 9)}} for i in debuts],
        "jours": [{"date": f"{d:%Y-%m-%d}", "rmm1": round(float(l["rmm1"]), 2), "rmm2": round(float(l["rmm2"]), 2),
                   "mjo_faible": round(float(l[0]), 2), "phases": {str(q): round(float(l[q]), 2) for q in range(1, 9)}} for d, l in p.iterrows()],
        "fiabilite": {"phase_exacte_si_active": exacte, "phase_a_une_pres_si_active": voisine,
                      "remarque": "Par semaine, tests sur des prévisions passées : 91 pour les semaines 1 et 2, 257 au-delà. Semaines 3 et 4 : tendance seulement."},
    }
    return f"""<section>
<h2>Prévision à {'quatre' if cep46 else 'trois'} semaines</h2>
<p class="titre">{titre}</p>
<a href="semaines.png"><img src="semaines.png?{v}" width="1600" height="1120" alt="Chance que la MJO soit active, semaine par semaine : {pourcents(semaines)}, et région concernée."></a>
<p class="discret">À lire ainsi : pour la semaine du {date_fr(p.index[0], False)}, il y a {100 * semaines[0]:.0f} chances sur 100 que la MJO soit active. Les couleurs disent où elle se trouverait, le gris est la chance qu’elle reste faible.
En temps normal, la MJO est active environ 60 % du temps.</p>
<a href="prevision.png"><img src="prevision.png?{v}" width="1200" height="1420" alt="Trajectoires prévues de la MJO par les modèles européen et américain. {titre}."></a>
<details><summary>Détail par jour et par phase</summary>
<a href="probabilites.png"><img src="probabilites.png?{v}" width="1600" height="1120" alt="Probabilité quotidienne d’une MJO active, puis de chacune des huit phases."></a>
<p class="discret">La première ligne est la somme des huit phases. Les cases sous 5 % restent sans chiffre.</p></details>
<p class="discret">Prévisions initialisées le {date_fr(cep[0], False)} (CEPMMT, 50 scénarios) et le {date_fr(gefs[0], False)} (NOAA, 31 scénarios){f", puis le {date_fr(cep46[0], False)} (CEPMMT à 46 jours, 100 scénarios, en pointillés)" if cep46 else ""}.
Les modèles sont recalés et pondérés d’après {calibration["exemples"]} prévisions passées, et ce réglage est revu chaque jour.
Lors des tests, la phase d’une MJO active était exacte, semaine par semaine, {pourcents(exacte)} du temps ; à une phase près : {pourcents(voisine)}.
Les semaines 3 et 4 donnent une tendance, pas une date.
Autre avis à consulter : la <a href="https://www.bom.gov.au/climate/mjo/">prévision du Bureau of Meteorology</a>.</p>
</section>""", donnees


def section_regimes(rmm, maintenant, dossier):
    """(section, données de synthèse) : régime du jour en hiver, et lien avec la MJO."""
    lien, reg = pd.read_csv(DONNEES / "lien_mjo_regimes.csv"), regimes.lire_regimes()
    with np.load(regimes.CARTE) as f:
        anomalie = f["anomalie"]
    graphiques.creer_regimes(rmm, reg, anomalie, lien, dossier)
    dernier, v = reg.iloc[-1], f"{reg.index[-1]:%Y%m%d}"
    frais = (pd.Timestamp(maintenant.date()) - reg.index[-1]).days <= RETARD_MAX
    hiver = reg.index[-1].month in regimes.HIVER
    jour, donnees = "", None
    if hiver and frais:
        jour = f"""<p class="titre">{etat.titre_regime(reg)}</p>
<a href="regime.png"><img src="regime.png?{v}" width="1600" height="1320" alt="Carte des anomalies d’altitude à 500 hPa sur l’Atlantique et l’Europe, et régimes des 40 derniers jours."></a>
"""
        donnees = {"date": f"{reg.index[-1]:%Y-%m-%d}", "regime": regimes.NOMS[int(dernier.regime)], "accord": float(dernier.accord),
                   "marque": bool(dernier.accord >= etat.ACCORD_MIN),
                   "derniers_jours": [{"date": f"{d:%Y-%m-%d}", "regime": regimes.NOMS[int(l.regime)], "accord": float(l.accord)}
                                      for d, l in reg.tail(10).iterrows()]}
    solides = lien[(lien["p"] < 0.05)]
    effets = {"mesure": "écart de fréquence en points de %, par rapport à la normale d'hiver, après une phase active",
              "portee": "Effet réel mais modeste : il déplace les probabilités, il ne permet pas à lui seul de prévoir un régime.",
              "significatifs": [{"phase": int(l.phase), "jours_apres": l.jours_apres, "regime": l.regime, "normale": l.frequence_normale, "ecart": l.ecart}
                                for l in solides.itertuples()]}
    return f"""<section>
<h2>Régimes de temps en Europe (novembre à mars)</h2>
{jour}<a href="lien_mjo_regimes.png"><img src="lien_mjo_regimes.png?{v}" width="1600" height="980" alt="Écart de fréquence des quatre régimes de temps 10 à 14 jours après chaque phase de la MJO."></a>
<p class="discret">Exemple : la NAO− occupe normalement 19 % des jours d’hiver, et environ 28 % dix à quatorze jours après une MJO active en phase 6 ou 7.
Le lien est solide sur 47 hivers, mais modeste : il fait pencher la balance, sans annoncer à lui seul le temps en Europe. Il ne vaut que si la MJO est active.</p>
</section>""", donnees, effets


def section_verification(rmm, dossier):
    """Scores passés et suivi des prévisions archivées."""
    suivi = verifier.comparer_archive(rmm)
    if suivi.empty:
        return ""
    t = pd.read_csv(DONNEES / "scores_previsions.csv")
    graphiques.creer_verification(rmm, t, suivi, pd.read_csv(DONNEES / "fiabilite_tests.csv"), dossier)
    combinee = "\n".join(f"<tr><td>Semaine {l.semaine}</td><td>{nombre(l.note)}</td><td>{nombre(l.habituelle)}</td><td>{nombre(l.climatologie)}</td></tr>"
                         for l in publiees.bilan(publiees.noter(rmm)).itertuples())
    lignes = "\n".join(
        f"<tr><td>{l.echeance} jours</td><td>{verifier.NOMS[l.modele]}</td><td>{nombre(l.erreur)}</td><td>{nombre(l.habituelle)}</td></tr>"
        for l in verifier.bilan(suivi).itertuples())
    v = f"{rmm.index[-1]:%Y%m%d}"
    return f"""<section>
<h2>Notre prévision est-elle fiable ?</h2>
<a href="fiabilite.png"><img src="fiabilite.png?{v}" width="1200" height="1400" alt="Probabilité annoncée de MJO active comparée à la fréquence observée : les points suivent la diagonale."></a>
<p class="discret">Quand nous annonçons 50 %, la MJO doit être active environ une fois sur deux. C’est le cas dans les tests, à deux comme à quatre semaines.</p>
<div class="tableau"><table>
<thead><tr><th>Échéance</th><th>Note récente</th><th>Habituelle</th><th>Sans prévision</th></tr></thead>
<tbody>
{combinee}
</tbody>
</table></div>
<p class="discret">Note des probabilités publiées : 0 est parfait, plus elle est petite, mieux c’est. Note récente : jours vérifiés depuis 60 jours au plus. Les prévisions d’avant le 1er janvier 2027 sont reconstituées avec les données de l’époque.
« Sans prévision » : se fier à la seule fréquence habituelle de chaque phase.</p>
</section>
<section>
<h2>Vérification de chaque modèle</h2>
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


def construire(jours, maintenant, previsions="", verification="", europe=""):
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
summary {{ cursor:pointer; margin:0 0 12px; }}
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
{europe}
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


def situation(s):
    """Situation actuelle en Markdown, pour la page d'accueil du dépôt. Les images viennent du site ; le suffixe évite les copies périmées."""
    site, v, o = s["page"], s["genere_le"].replace("-", "").replace(":", ""), s["observation"]
    prevision, regime = s["prevision"], s["regime_europe"]

    def image(nom, texte, largeur):
        return f'<a href="{site}"><img src="{site}{nom}.png?{v}" width="{largeur}" alt="{texte}"></a>'

    points = [f"- **Le {date_fr(date.fromisoformat(o['date']))}** : {o['titre']}, amplitude {nombre(o['amplitude'])} (active à partir de 1)"]
    images = image("diagramme_phase", f"Diagramme de phase de la MJO : {o['titre']}", "49%")
    if prevision:
        semaines = ", ".join(f"{100 * w['probabilite_mjo_active']:.0f} %" for w in prevision["semaines"])
        points.append(f"- **{'Quatre' if len(prevision['semaines']) == 4 else 'Trois'} semaines à venir** : {prevision['titre']}. Probabilité d’une MJO active : {semaines}")
        images += "\n" + image("prevision", f"Trajectoires prévues : {prevision['titre']}", "49%")
    if regime:
        points.append(f"- **Régime de temps en Europe** : {regime['regime'] if regime['marque'] else 'peu marqué'}, le {date_fr(date.fromisoformat(regime['date']))}")
        images += "\n\n" + image("regime", "Régime de temps en Europe", "100%")
    return "\n".join(points) + f"\n\n**[Tous les graphiques et le détail]({site})**\n\n{images}"


def ecrire_readme(s, fichier=README):
    """Remplace le texte situé entre les deux repères du README."""
    debut, fin = "<!-- situation -->", "<!-- /situation -->"
    avant, reste = fichier.read_text(encoding="utf-8").split(debut)
    fichier.write_text(f"{avant}{debut}\n{situation(s)}\n{fin}{reste.split(fin)[1]}", encoding="utf-8")


def main():
    r, maintenant = lire_rmm(), datetime.now(timezone.utc)
    jours = [(l.Index.date(), l.rmm1, l.rmm2, l.phase, l.amplitude, l.provisoire) for l in r.itertuples()]
    PAGE.parent.mkdir(exist_ok=True)
    graphiques.creer(r)
    previsions, donnees_prevision = section_previsions(r, maintenant, PAGE.parent)
    europe, donnees_regime, effets = section_regimes(r, maintenant, PAGE.parent)
    verification = section_verification(r, PAGE.parent)
    PAGE.write_text(construire(jours, maintenant, previsions, verification, europe), encoding="utf-8")
    d = r.iloc[-1]
    synthese = {
        "indice": "MJO", "auteur": "Météo Pédagogie (@MeteoPedagogie)", "page": "https://meteopedagogie.github.io/MJO/",
        "genere_le": f"{maintenant:%Y-%m-%dT%H:%MZ}",
        "observation": {"date": f"{r.index[-1]:%Y-%m-%d}", "titre": etat.titre(d.rmm1, d.rmm2, int(d.phase), d.amplitude), "phase": int(d.phase),
                        "amplitude": round(float(d.amplitude), 2), "signal": etat.signal(d.amplitude), "provisoire": bool(d.provisoire)},
        "prevision": donnees_prevision,
        "notes_prevision": {"mesure": "score de Brier sur 9 catégories (MJO faible ou phase 1 à 8) ; 0 = parfait ; 60 derniers jours au plus",
                            "semaines": publiees.bilan(publiees.noter(r)).round(3).to_dict("records")}, "regime_europe": donnees_regime, "effet_mjo_sur_europe": effets,
        "sources": ["CEPMMT", "NOAA", "ERA5 (Copernicus)", "calage sur le RMM du Bureau of Meteorology"],
    }
    (PAGE.parent / "synthese.json").write_text(json.dumps(synthese, ensure_ascii=False, indent=1), encoding="utf-8")
    ecrire_readme(synthese)
    print(f"Page écrite : {PAGE}", "avec prévisions" if previsions else "sans prévisions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
