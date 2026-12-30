# Suivi de la MJO : état et suite

Mémoire du projet entre les sessions. Note de cadrage : https://claude.ai/artifact/KPzP7jtwEG6pJWLU9xoH3x

## Décisions
- Ce dépôt est réservé à la MJO. Un dépôt global pourra plus tard synthétiser les différents indices.
- Français seul.
- Indice : RMM recalculé (OLR CBO de la NOAA, vents ERA5 à 12 UTC sur la copie publique de Google, sans clé). Le BoM répond 403 aux téléchargements automatiques et interdit l'extraction : ne pas contourner.
- Modèle (`data/modele_rmm.npz`) : EOF, saison et orientation apprises sur 1991-2013, facteur d'amplitude 1,106 ajusté sur 2014-2019 par rapport au BoM.
- Test contre le BoM sur 2020-2026 (2 550 jours) : corrélation 0,985, écart angulaire moyen 9,5°, phase identique 81 %, statut actif identique 91 %. Le VPM de la NOAA, essayé puis écarté : 0,88, 26°, 51 %, 79 %.
- Limite : environ 6 jours de retard (ERA5), contre 2 pour le BoM.
- Le fichier du BoM ayant servi au test a été fourni à la main ; il ne doit pas être déposé ici (redistribution non autorisée).
- RMM officiel, consultable à la main : `https://www.bom.gov.au/clim_data/IDCKGEM000/rmm.74toRealtime.txt`. L'ancienne adresse (`/climate/mjo/graphics/`) s'arrête en février 2024.

## Paliers
- [ ] 0. Fondation : téléchargement quotidien en service ; reste à activer GitHub Pages
- [x] 0 bis. Recalcul du RMM
- [ ] 0 ter. Réduire le retard : analyses rapides pour les derniers jours (CEPMMT ou NOAA)
- [ ] 1. Observation : diagramme de phase des 40 derniers jours, amplitude, visuels pour X
- [ ] 2. Synthèse des modèles : prévisions RMM de deux ou trois modèles, moyenne et dispersion
- [ ] 3. Régimes de temps : climatologie après chaque phase, perspective à 2 à 3 semaines
- [ ] 4. Vérification : archivage des prévisions et scores
- [ ] 5. Compléments : OMI, VP200 (le recalcul du RMM est avancé en 0 bis)
- [ ] 6. Auto-amélioration : corrections et pondérations adaptatives
