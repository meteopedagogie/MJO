# MJO

Suivi quotidien de l'oscillation de Madden-Julian, par Météo Pédagogie ([@MeteoPedagogie](https://x.com/MeteoPedagogie)).

## Situation actuelle

<!-- situation -->
- **Le 31 décembre 2026** : MJO peu active, amplitude 0,73 (active à partir de 1)
- **Quatre semaines à venir** : MJO prévue faible, puis incertaine. Probabilité d’une MJO active : 17 %, 19 %, 47 %, 57 %
- **Régime de temps en Europe** : NAO−, le 31 décembre 2026

**[La page complète, avec les explications](https://meteopedagogie.github.io/MJO/)**

**[Les fichiers des graphiques](https://github.com/meteopedagogie/MJO/tree/graphiques)**

### Prévision à quatre semaines

<a href="https://github.com/meteopedagogie/MJO/blob/graphiques/semaines.png"><img src="https://raw.githubusercontent.com/meteopedagogie/MJO/graphiques/semaines.png?20270101T1839Z" width="700" alt="Chance que la MJO soit active, semaine par semaine : 17 %, 19 %, 47 %, 57 %, et région concernée."></a>

<a href="https://github.com/meteopedagogie/MJO/blob/graphiques/prevision.png"><img src="https://raw.githubusercontent.com/meteopedagogie/MJO/graphiques/prevision.png?20270101T1839Z" width="700" alt="Trajectoires prévues de la MJO par les modèles européen et américain. MJO prévue faible, puis incertaine."></a>

<a href="https://github.com/meteopedagogie/MJO/blob/graphiques/probabilites.png"><img src="https://raw.githubusercontent.com/meteopedagogie/MJO/graphiques/probabilites.png?20270101T1839Z" width="700" alt="Probabilité quotidienne d’une MJO active, puis de chacune des huit phases."></a>

### Régimes de temps en Europe (novembre à mars)

<a href="https://github.com/meteopedagogie/MJO/blob/graphiques/regime.png"><img src="https://raw.githubusercontent.com/meteopedagogie/MJO/graphiques/regime.png?20270101T1839Z" width="700" alt="Carte des anomalies d’altitude à 500 hPa sur l’Atlantique et l’Europe, et régimes des 40 derniers jours."></a>

<a href="https://github.com/meteopedagogie/MJO/blob/graphiques/lien_mjo_regimes.png"><img src="https://raw.githubusercontent.com/meteopedagogie/MJO/graphiques/lien_mjo_regimes.png?20270101T1839Z" width="700" alt="Écart de fréquence des quatre régimes de temps 10 à 14 jours après chaque phase de la MJO."></a>

### Diagramme de phase, 40 derniers jours

<a href="https://github.com/meteopedagogie/MJO/blob/graphiques/diagramme_phase.png"><img src="https://raw.githubusercontent.com/meteopedagogie/MJO/graphiques/diagramme_phase.png?20270101T1839Z" width="700" alt="Trajectoire de la MJO dans le diagramme de phase du RMM. MJO peu active le 31 décembre 2026, amplitude 0,73."></a>

### Amplitude et phase

<a href="https://github.com/meteopedagogie/MJO/blob/graphiques/amplitude.png"><img src="https://raw.githubusercontent.com/meteopedagogie/MJO/graphiques/amplitude.png?20270101T1839Z" width="700" alt="Amplitude quotidienne de la MJO sur 40 jours, avec le seuil d’activité de 1 et la phase des jours actifs."></a>

### Notre prévision est-elle fiable ?

<a href="https://github.com/meteopedagogie/MJO/blob/graphiques/fiabilite.png"><img src="https://raw.githubusercontent.com/meteopedagogie/MJO/graphiques/fiabilite.png?20270101T1839Z" width="700" alt="Probabilité annoncée de MJO active comparée à la fréquence observée : les points suivent la diagonale."></a>

### Vérification de chaque modèle

<a href="https://github.com/meteopedagogie/MJO/blob/graphiques/prevu_observe.png"><img src="https://raw.githubusercontent.com/meteopedagogie/MJO/graphiques/prevu_observe.png?20270101T1839Z" width="700" alt="Amplitude de la MJO observée, et amplitude annoncée 7 jours plus tôt par les modèles européen et américain."></a>

<a href="https://github.com/meteopedagogie/MJO/blob/graphiques/scores.png"><img src="https://raw.githubusercontent.com/meteopedagogie/MJO/graphiques/scores.png?20270101T1839Z" width="700" alt="Corrélation entre prévisions et observations selon l’échéance, pour les modèles européen et américain."></a>
<!-- /situation -->

## Fonctionnement

Chaque jour, GitHub Actions télécharge l'OLR observée (NOAA) et les analyses de vent du CEPMMT (IFS) et de la NOAA (GFS), recalcule l'indice RMM selon Wheeler et Hendon (2004) jusqu'à la veille, met à jour `data/rmm.csv` (depuis 1991) et publie https://meteopedagogie.github.io/MJO/. Ce n'est pas l'indice officiel du Bureau of Meteorology.

- `src/calculer_rmm.py` : mise à jour quotidienne
- `src/rmm.py` : méthode de calcul
- `src/cep.py` et `src/gfs.py` : lecture des modèles
- `src/signature.py` : signature et logo communs à tous les visuels
- `src/extraire.py`, `src/historique.py` et `src/apprendre.py` : extraction de l'historique, apprentissage et test (occasionnels)
- `src/graphiques.py` et `src/etat.py` : visuels et description en mots
- `src/previsions.py` et `src/prevoir.py` : lecture des ensembles, prévision du RMM et archive (`data/previsions/`)
- `src/s2s.py` : CEPMMT à 46 jours (base S2S) ; `src/rejeux.py`, `src/rejeux_s2s.py` et `src/apprendre_longue.py` : 20 ans de prévisions passées et calibration des semaines 3 et 4 (occasionnels)
- `src/publiees.py` : archive et notation de la prévision combinée publiée (`data/previsions_publiees.csv`) ; `src/tester_fiabilite.py` : tests sur les prévisions passées (occasionnel)
- `src/verifier.py` et `src/evaluer.py` : suivi quotidien et scores des prévisions passées
- `src/calibrer.py` et `src/statistique.py` : calibration quotidienne et modèle statistique
- `src/z500.py`, `src/regimes.py` et `src/apprendre_regimes.py` : régimes de temps en Europe et lien avec la MJO
- `src/galerie.py` : tous les graphiques sur cette page ; fichiers sur la branche `graphiques`, remplacée chaque jour
- `src/generer_page.py` : page `docs/index.html`, synthèse `docs/synthese.json` et situation actuelle ci-dessus
- `.github/workflows/quotidien.yml` : exécution quotidienne
- `TODO.md` : décisions et prochaines étapes

Si la source est indisponible, l'archive est conservée, la page signale le retard et l'exécution est marquée en échec.

Lancer à la main (Python 3) :

    pip install -r requirements.txt
    python src/calculer_rmm.py && python src/generer_page.py
    python -m unittest discover tests

Données : CEPMMT (données ouvertes, CC-BY-4.0) ; NOAA CPC Blended OLR (via PSL) et GFS ; ERA5, contient des informations modifiées du service Copernicus Climate Change. Police : Inter (licence OFL). Traits de côte : Natural Earth.
