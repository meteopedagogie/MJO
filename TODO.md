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
- Le fichier du BoM ayant servi au test a été fourni à la main ; il ne doit pas être déposé ici (redistribution non autorisée).
- RMM officiel, consultable à la main : `https://www.bom.gov.au/clim_data/IDCKGEM000/rmm.74toRealtime.txt`. L'ancienne adresse (`/climate/mjo/graphics/`) s'arrête en février 2024.
- Cas limites (`src/etat.py`) : « limite » entre 0,9 et 1,1 d'amplitude ; deux phases affichées à moins de 3° d'une frontière. Marges tirées de la comparaison au BoM.
- Les PNG ne sont pas enregistrés dans le dépôt : ils sont recréés chaque jour et publiés à https://meteopedagogie.github.io/MJO/diagramme_phase.png et amplitude.png.

## Paliers (réorganisés le 30 décembre 2026)
- [x] 0. Fondation : calcul quotidien et page https://meteopedagogie.github.io/MJO/
- [x] 1. RMM maison : recalcul validé contre le BoM, disponible jusqu'à la veille
- [x] 2. Observation : diagramme de phase des 40 derniers jours, amplitude, cas limites (frontière de phase, seuil de 1), visuels pour X
- [ ] 3. Prévisions des modèles : RMM prévu calculé avec `src/rmm.py` (GFS et GEFS, CEPMMT), moyenne et dispersion ; archiver les prévisions dès le premier jour
- [ ] 4. Régimes de temps : fréquences après chaque phase depuis 1991, puis perspective à 2 à 3 semaines pour l'Europe
- [ ] 5. Vérification : scores par modèle et par échéance
- [ ] 6. Auto-amélioration : corrections et pondérations adaptatives, ENSO, vortex polaire, modèle statistique
- [ ] En option : OMI et VP200
