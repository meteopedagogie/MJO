# Suivi de la MJO : état et suite

Mémoire du projet entre les sessions. Note de cadrage : https://claude.ai/artifact/KPzP7jtwEG6pJWLU9xoH3x

## Décisions
- Ce dépôt est réservé à la MJO. Un dépôt global pourra plus tard synthétiser les différents indices.
- Français seul.
- Source : VPM de la NOAA (`https://psl.noaa.gov/mjo/mjoindex/vpm.1x.CORe.txt`), car le BoM répond 403 aux téléchargements automatiques. Ne pas contourner ce refus ; un accès peut être demandé au BoM.
- Repère : RMM1 ≈ -PC1, RMM2 ≈ PC2. Vérifié sur 30 jours (14 novembre au 13 décembre 2026) : corrélation bivariée 0,96, phase identique 70 % des jours, jamais plus d'une phase d'écart, amplitude plus faible de 0,2 en moyenne. Du 18 au 24 novembre, le VPM était sous 1 alors que le BoM donnait une MJO active : le VPM est provisoire et ne doit pas servir de référence.
- Le ROMI de la NOAA a été écarté : corrélation proche de 0 avec le RMM sur la même période.
- RMM officiel, consultable à la main : `https://www.bom.gov.au/clim_data/IDCKGEM000/rmm.74toRealtime.txt`. L'ancienne adresse (`/climate/mjo/graphics/`) s'arrête en février 2024.

## Paliers
- [ ] 0. Fondation : téléchargement quotidien en service ; reste à activer GitHub Pages
- [ ] 0 bis. PRIORITÉ : recalcul du RMM (OLR et vents à 850 et 200 hPa, méthode de Wheeler et Hendon 2004). À adopter seulement s'il est nettement plus proche du BoM que le VPM (phase, écart angulaire, statut actif)
- [ ] 1. Observation : diagramme de phase des 40 derniers jours, amplitude, visuels pour X
- [ ] 2. Synthèse des modèles : prévisions RMM de deux ou trois modèles, moyenne et dispersion
- [ ] 3. Régimes de temps : climatologie après chaque phase, perspective à 2 à 3 semaines
- [ ] 4. Vérification : archivage des prévisions et scores
- [ ] 5. Compléments : OMI, VP200 (le recalcul du RMM est avancé en 0 bis)
- [ ] 6. Auto-amélioration : corrections et pondérations adaptatives
