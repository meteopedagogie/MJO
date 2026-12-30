# Suivi de la MJO : état et suite

Mémoire du projet entre les sessions. Note de cadrage : https://claude.ai/artifact/KPzP7jtwEG6pJWLU9xoH3x

## Décisions
- Ce dépôt est réservé à la MJO. Un dépôt global pourra plus tard synthétiser les différents indices.
- Français seul.
- Signature obligatoire sur tous les visuels et la page : « Réalisation : @MeteoPedagogie » et le logo à droite (`src/signature.py`), « Sources : » à gauche, police Inter. Citer toutes les sources réelles, pas seulement la NOAA.
- Dates du diagramme de phase : une tous les 3 jours.
- Indice : RMM recalculé jusqu'à la veille. OLR : CBO de la NOAA (4 jours de retard), puis moyenne des OLR du CEPMMT et du GFS pour les derniers jours (colonne `provisoire`). Vents : moyenne des analyses du CEPMMT et du GFS. Le BoM répond 403 aux téléchargements automatiques et interdit l'extraction : ne pas contourner.
- Modèle (`data/modele_rmm.npz`, reconstruit par `src/apprendre.py`) : EOF 1991-2013 (ERA5), coefficients calés sur le BoM en 2014-2019, biais du GFS mesuré en 2023, celui du CEPMMT en 2025. Nombre d'EOF choisi par validation croisée sur 2014-2019.
- Test contre le BoM, 2020-2022 puis 2024-2026 : corrélation 0,997 et 0,996 ; phase identique 92 % et 91 % (95 % si MJO active) ; statut identique 96 % et 95 %.
- Jours provisoires, simulés sur 2024-2026 : corrélation 0,995, phase identique 90 %, statut identique 95 %.
- Ce qui a le plus amélioré l'accord : corriger le cycle saisonnier (climatologie différente de celle du BoM) et utiliser des vents moyennés sur 4 heures synoptiques.
- Essayé puis écarté : VPM et ROMI de la NOAA ; vents ERA5 au quotidien (6 jours de retard).
- CEPMMT ajouté le 30 décembre 2026 : précision équivalente à celle du GFS seul (0,997 en 2026), mais deux sources indépendantes et un secours si l'une manque.
- Le diagramme de prévision du BoM trace en gris l'analyse du modèle ACCESS-S2, pas le RMM officiel. Sur 8 jours de décembre 2026, elle s'écarte du RMM officiel de 0,39 en moyenne, contre 0,19 pour notre indice.
- Prévisions (`src/prevoir.py`, `src/previsions.py`) : CEPMMT ENS (50 scénarios, 15 jours, run du jour) et NOAA GEFS (31 scénarios, 35 jours, run de la veille), convertis en RMM avec notre méthode. Biais par échéance mesuré sur 91 prévisions passées (`data/biais_previsions.npz`). Archive quotidienne de tous les scénarios dans `data/previsions/`.
- Qualité contre le RMM officiel (91 runs, mars 2025 à novembre 2026, validation croisée, corrélation bivariée) : jour 5 environ 0,95, jour 10 : 0,89 (CEPMMT) et 0,81 (GEFS), jour 14 : 0,80 et 0,72 ; GEFS jour 20 : 0,63, jour 28 : 0,55. Poids retenus : 75 % CEPMMT, 25 % GEFS.
- Probabilités de MJO active fiables jusqu'à 14 jours ; au-delà, le GEFS seul (trop dispersé) ne fait pas mieux que la climatologie, donc rien n'est publié.
- ACCESS-S2 (BoM) : prévisions non téléchargeables automatiquement. Les valeurs lues à la main sont suivies hors du dépôt.
- Vérification : `src/evaluer.py` (scores sur 91 prévisions passées, `data/scores_previsions.csv`) et `src/verifier.py` (suivi quotidien à partir de l'archive). L'archive du 24 novembre au 28 décembre 2026 a été reconstituée avec 10 scénarios par modèle, un run tous les deux jours.
- Constats : le CEPMMT sous-estime l'amplitude moyenne (0,84 à 10 jours, 0,81 à 14 jours) ; le GEFS disperse trop ses scénarios ; les prévisions partant d'une MJO faible sont moins sûres (corrélation à 14 jours : 0,78 contre 0,81 pour le CEPMMT, 0,64 contre 0,77 pour le GEFS).
- Le fichier du BoM ayant servi au test a été fourni à la main ; il ne doit pas être déposé ici (redistribution non autorisée).
- RMM officiel, consultable à la main : `https://www.bom.gov.au/clim_data/IDCKGEM000/rmm.74toRealtime.txt`. L'ancienne adresse (`/climate/mjo/graphics/`) s'arrête en février 2024.
- Cas limites (`src/etat.py`) : « limite » entre 0,9 et 1,1 d'amplitude ; deux phases affichées à moins de 3° d'une frontière. Marges tirées de la comparaison au BoM.
- Les PNG ne sont pas enregistrés dans le dépôt : ils sont recréés chaque jour et publiés à https://meteopedagogie.github.io/MJO/diagramme_phase.png et amplitude.png.

## Paliers (réorganisés le 30 décembre 2026)
- [x] 0. Fondation : calcul quotidien et page https://meteopedagogie.github.io/MJO/
- [x] 1. RMM maison : recalcul validé contre le BoM, disponible jusqu'à la veille
- [x] 2. Observation : diagramme de phase des 40 derniers jours, amplitude, cas limites (frontière de phase, seuil de 1), visuels pour X
- [x] 3. Prévisions des modèles : RMM prévu calculé avec `src/rmm.py` (GFS et GEFS, CEPMMT), moyenne et dispersion ; archiver les prévisions dès le premier jour
- [x] 4. Vérification : scores par modèle et par échéance, suivi quotidien « prévu / observé »
- [ ] 5. Auto-amélioration : amplitude, dispersion, modèle statistique indépendant, puis réajustement automatique des poids et des biais
- [ ] 6. Régimes de temps : fréquences après chaque phase depuis 1991, ENSO et vortex polaire, probabilités à 2 à 3 semaines pour l'Europe
- [ ] En option : OMI et VP200
