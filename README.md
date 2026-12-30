# MJO

Suivi quotidien de l'oscillation de Madden-Julian, par Météo Pédagogie.

Chaque jour, GitHub Actions télécharge l'indice RMM du Bureau of Meteorology (Australie), le contrôle, met à jour `data/rmm.csv` (depuis 1974) et publie une page web.

- `src/telecharger_rmm.py` : téléchargement et contrôles
- `src/generer_page.py` : page `docs/index.html`
- `.github/workflows/quotidien.yml` : exécution quotidienne
- `TODO.md` : décisions et prochaines étapes

Si la source est indisponible, l'archive est conservée, la page signale le retard et l'exécution est marquée en échec.

Lancer à la main (Python 3, sans dépendance) :

    python src/telecharger_rmm.py && python src/generer_page.py
    python -m unittest discover tests

Source des données : Bureau of Meteorology, https://www.bom.gov.au/climate/mjo/
