# MJO

Suivi quotidien de l'oscillation de Madden-Julian, par Météo Pédagogie.

Chaque jour, GitHub Actions télécharge l'OLR observée (NOAA) et les analyses de vent du CEPMMT (IFS) et de la NOAA (GFS), recalcule l'indice RMM selon Wheeler et Hendon (2004) jusqu'à la veille, met à jour `data/rmm.csv` (depuis 1991) et publie https://meteopedagogie.github.io/MJO/. Ce n'est pas l'indice officiel du Bureau of Meteorology.

- `src/calculer_rmm.py` : mise à jour quotidienne
- `src/rmm.py` : méthode de calcul
- `src/cep.py` et `src/gfs.py` : lecture des modèles
- `src/signature.py` : signature et logo communs à tous les visuels
- `src/extraire.py`, `src/historique.py` et `src/apprendre.py` : extraction de l'historique, apprentissage et test (occasionnels)
- `src/graphiques.py` et `src/etat.py` : visuels et description en mots
- `src/previsions.py` et `src/prevoir.py` : lecture des ensembles, prévision du RMM et archive (`data/previsions/`)
- `src/verifier.py` et `src/evaluer.py` : suivi quotidien et scores des prévisions passées
- `src/calibrer.py` et `src/statistique.py` : calibration quotidienne et modèle statistique
- `src/z500.py`, `src/regimes.py` et `src/apprendre_regimes.py` : régimes de temps en Europe et lien avec la MJO
- `src/generer_page.py` : page `docs/index.html` et synthèse `docs/synthese.json`
- `.github/workflows/quotidien.yml` : exécution quotidienne
- `TODO.md` : décisions et prochaines étapes

Si la source est indisponible, l'archive est conservée, la page signale le retard et l'exécution est marquée en échec.

Lancer à la main (Python 3) :

    pip install -r requirements.txt
    python src/calculer_rmm.py && python src/generer_page.py
    python -m unittest discover tests

Données : CEPMMT (données ouvertes, CC-BY-4.0) ; NOAA CPC Blended OLR (via PSL) et GFS ; ERA5, contient des informations modifiées du service Copernicus Climate Change. Police : Inter (licence OFL). Traits de côte : Natural Earth.
