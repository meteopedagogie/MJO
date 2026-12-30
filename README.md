# MJO

Suivi quotidien de l'oscillation de Madden-Julian, par Météo Pédagogie.

Chaque jour, GitHub Actions télécharge l'indice VPM de la NOAA, le contrôle, met à jour `data/vpm.csv` (depuis 1990) et publie une page web. Le VPM est présenté dans le repère du RMM.

- `src/telecharger_vpm.py` : téléchargement et contrôles
- `src/generer_page.py` : page `docs/index.html`
- `.github/workflows/quotidien.yml` : exécution quotidienne
- `TODO.md` : décisions et prochaines étapes

Si la source est indisponible, l'archive est conservée, la page signale le retard et l'exécution est marquée en échec.

Lancer à la main (Python 3, sans dépendance) :

    python src/telecharger_vpm.py && python src/generer_page.py
    python -m unittest discover tests

Source des données : NOAA Physical Sciences Laboratory, https://psl.noaa.gov/mjo/mjoindex/
