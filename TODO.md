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
- Qualité contre le RMM officiel (91 runs, mars 2025 à novembre 2026, validation croisée, corrélation bivariée) : jour 5 environ 0,95, jour 10 : 0,89 (CEPMMT) et 0,81 (GEFS), jour 14 : 0,80 et 0,72 ; GEFS jour 20 : 0,63, jour 28 : 0,55. Poids : voir la calibration.
- Calibration (`src/calibrer.py`) : facteurs de moyenne et de dispersion, poids et incertitude par échéance, réajustés chaque jour sur les prévisions vérifiées, avec garde-fou sur les 45 derniers jours. Modèle statistique (`src/statistique.py`) utile jusqu'à 14 jours seulement.
- Gain en validation croisée (score de Brier sur 9 catégories, plus petit = meilleur) : semaine 1 : 0,301 à 0,269 ; semaine 2 : 0,557 à 0,517 ; semaine 3 : 0,812 à 0,703 (climatologie : 0,807). La corrélation de la moyenne ne change pas. Avec le GEFS seul, le gain était trop faible en semaine 4.
- Les biais par échéance (`data/biais_previsions.npz`) ne se réajustent pas seuls : relancer l'extraction et `src/evaluer.py` une à deux fois par an, ou si un modèle change de version.
- ACCESS-S2 (BoM) : prévisions non téléchargeables automatiquement. Les valeurs lues à la main sont suivies hors du dépôt.
- Vérification : `src/evaluer.py` (scores sur 91 prévisions passées, `data/scores_previsions.csv`) et `src/verifier.py` (suivi quotidien à partir de l'archive). L'archive du 24 novembre au 28 décembre 2026 a été reconstituée avec 10 scénarios par modèle, un run tous les deux jours.
- Constats : les scénarios du CEPMMT ont une amplitude juste (0,95 à 1,04 fois l'observée) ; seule leur moyenne s'aplatit, ce qui est normal. Ceux du GEFS sont trop forts (1,3 fois à 10 jours, 1,6 fois à 28 jours) ; les prévisions partant d'une MJO faible sont moins sûres (corrélation à 14 jours : 0,78 contre 0,81 pour le CEPMMT, 0,64 contre 0,77 pour le GEFS).
- Le fichier du BoM ayant servi au test a été fourni à la main ; il ne doit pas être déposé ici (redistribution non autorisée).
- RMM officiel, consultable à la main : `https://www.bom.gov.au/clim_data/IDCKGEM000/rmm.74toRealtime.txt`. L'ancienne adresse (`/climate/mjo/graphics/`) s'arrête en février 2024.
- Cas limites (`src/etat.py`) : « limite » entre 0,9 et 1,1 d'amplitude ; deux phases affichées à moins de 3° d'une frontière. Marges tirées de la comparaison au BoM.
- Tous les graphiques sont visibles sur la page d'accueil du dépôt (`src/galerie.py`, d'après la page web). Les fichiers sont sur la branche `graphiques`, remplacée chaque jour par un seul enregistrement : sur `main`, leur historique alourdirait le dépôt. Aussi publiés à https://meteopedagogie.github.io/MJO/.
- Régimes (`src/regimes.py`, `src/apprendre_regimes.py`) : Z500 à 12 UTC, 20-80°N et 90°O-40°E, hivers (novembre à mars) 1979-2024, 14 EOF puis k-moyennes à 4 groupes. Fréquences : NAO+ 32 %, blocage scandinave 27 %, dorsale atlantique 22 %, NAO− 19 %. Régime dit « peu marqué » sous 0,25 de corrélation avec sa carte type.
- Lien avec la MJO (47 hivers, RMM officiel, test par permutation des hivers) : 43 écarts significatifs à 5 % sur 160, contre 8 attendus par hasard. 10 à 14 jours après : NAO+ +10 points après la phase 3 ; NAO− +9 points après les phases 6 et 7, −8 après la phase 4. Signes stables entre 1979-2001 et 2002-2025. Confirme Cassou (2008).
- Valeur prédictive du lien seul : moins de 1 % de gain sur la climatologie à l'échelle du jour. À combiner avec d'autres indices, jamais seul.
- `synthese.json` (https://meteopedagogie.github.io/MJO/synthese.json) : état, prévision, fiabilité, régime et effets sur l'Europe, à lire par la synthèse globale. Modèle à reprendre dans les autres dépôts.
- Rejeux (1er janvier 2027, `src/rejeux.py`, `src/rejeux_s2s.py`, branche `donnees-rejeux`) : GEFS hebdomadaire 2000-2025 (1267 cas), CEPMMT 400 cas sur 2006-2025 (20 dates sur 26). Corrélation au moins 0,5 jusqu'à 33 jours (CEPMMT) et 25 jours (GEFS).
- Corrections saisonnières (moyenne et deux harmoniques, `src/apprendre_longue.py`) : GEFS appris sur les prévisions réelles 2020-2025. Sur les 91 cas récents, semaine 2 : 0,805 à 0,822 (gain sûr) ; semaines 3 et 4 : gain probable.
- Semaines 3 et 4 : CEPMMT à 46 jours (`src/s2s.py`, base S2S, 2 jours de retard, clé `CDSAPI_KEY`) combiné au GEFS. Simulation des conditions réelles sur 257 cas, validation croisée par année : corrélation 0,634 à 0,725 (semaine 3) et 0,508 à 0,607 (semaine 4) ; Brier sur 9 catégories 0,723 à 0,689 et 0,792 à 0,764 (climatologie 0,819 et 0,842). D'où quatre semaines publiées ; sans ce calcul, retour à trois. Raccord adouci sur les jours 16 à 18 : choix de présentation, non testé.
- Prévision publiée (`src/publiees.py`) : archivée et notée chaque jour (Brier sur 9 catégories) depuis le 1er janvier 2027 ; du 24 novembre au 31 décembre 2026, reconstituée avec la calibration de référence. Probabilités fiables dans les tests (`data/fiabilite_tests.csv`) : annoncé 49 %, arrivé 51 % (semaines 1-2) ; annoncé 53 %, arrivé 52 % (semaines 3-4).
- À faire quand assez de semaines 3 et 4 auront été vérifiées (quelques mois) : réajuster leur calibration chaque jour, comme celle des semaines 1 et 2.
- La base S2S exige une requête à la fois ; la clé est partagée avec le dépôt Stratosphere. Le Canada (ECCC) reste à tester : file pleine le 1er janvier 2027.

## Paliers (réorganisés le 30 décembre 2026)
- [x] 0. Fondation : calcul quotidien et page https://meteopedagogie.github.io/MJO/
- [x] 1. RMM maison : recalcul validé contre le BoM, disponible jusqu'à la veille
- [x] 2. Observation : diagramme de phase des 40 derniers jours, amplitude, cas limites (frontière de phase, seuil de 1), visuels pour X
- [x] 3. Prévisions des modèles : RMM prévu calculé avec `src/rmm.py` (GFS et GEFS, CEPMMT), moyenne et dispersion ; archiver les prévisions dès le premier jour
- [x] 4. Vérification : scores par modèle et par échéance, suivi quotidien « prévu / observé »
- [x] 5. Auto-amélioration : dispersion, modèle statistique, réajustement quotidien des poids et des facteurs
- [x] 6. Régimes de temps : classement quotidien depuis 1979 et lien avec la MJO. La prévision des régimes à partir de tous les indices (ENSO, vortex polaire...) se fera dans le futur dépôt global.
- [ ] En option : OMI et VP200
