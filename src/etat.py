"""Description d'un jour en mots : signal, phase, cas limites.

Marges mesurées contre le BoM (2020-2022 et 2024-2026) : à moins de 0,1 du seuil, les deux indices
s'accordent sur le statut 67 % du temps, contre 98 % ou plus au-delà de 0,15 ; à moins de 3° d'une
frontière, ils s'accordent sur la phase 70 % du temps, contre 98 % ou plus au-delà de 5°.
"""
import math

SEUIL, MARGE_SEUIL, MARGE_FRONTIERE = 1.0, 0.1, 3.0
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
MOIS_COURTS = "janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.".split()
REGIONS = {
    1: "l’hémisphère ouest et l’Afrique", 2: "l’océan Indien", 3: "l’océan Indien",
    4: "le continent maritime", 5: "le continent maritime", 6: "le Pacifique ouest",
    7: "le Pacifique ouest", 8: "l’hémisphère ouest et l’Afrique",
}


def date_fr(jour, annee=True):
    texte = f"{'1er' if jour.day == 1 else jour.day} {MOIS[jour.month - 1]}"
    return f"{texte} {jour.year}" if annee else texte


def date_courte(jour):
    return f"{'1er' if jour.day == 1 else jour.day} {MOIS_COURTS[jour.month - 1]}"


def nombre(valeur, decimales=2):
    return f"{valeur:.{decimales}f}".replace(".", ",").replace("-", "−")


def signal(amplitude):
    if abs(amplitude - SEUIL) < MARGE_SEUIL:
        return "limite"
    return "active" if amplitude > SEUIL else "faible"


def phases_voisines(rmm1, rmm2, phase):
    """(p, q) dans l'ordre de propagation si le jour est près d'une frontière, sinon (phase,)."""
    angle = math.degrees(math.atan2(rmm2, rmm1)) % 45
    if angle < MARGE_FRONTIERE:
        return ((phase - 2) % 8 + 1, phase)
    if angle > 45 - MARGE_FRONTIERE:
        return (phase, phase % 8 + 1)
    return (phase,)


def titre(rmm1, rmm2, phase, amplitude):
    voisines, s = phases_voisines(rmm1, rmm2, phase), signal(amplitude)
    if s == "faible":
        return "MJO peu active"
    ou = f"en phase {phase}" if len(voisines) == 1 else f"entre les phases {voisines[0]} et {voisines[1]}"
    return f"MJO active {ou}" if s == "active" else f"MJO à la limite, {ou}"


def detail(rmm1, rmm2, phase, amplitude):
    s = signal(amplitude)
    if s == "faible":
        return (f"L’indice pointe vers la phase {phase}, sur {REGIONS[phase]}, "
                "mais le signal est trop faible pour être significatif.")
    if s == "limite":
        return f"L’amplitude est proche du seuil d’activité. L’indice pointe vers {REGIONS[phase]}."
    return f"Convection renforcée sur {REGIONS[phase]}."


def reperes(dates, pas=3):
    """{indice: étiquette} tous les `pas` jours en partant du dernier ; le mois n'est écrit que s'il change."""
    choisis, mois, sortie = list(range(len(dates) - 1, -1, -pas))[::-1], None, {}
    for i in choisis:
        j = dates[i]
        complet = j.month != mois or i == len(dates) - 1
        sortie[i] = date_courte(j) if complet else str(j.day)
        mois = j.month
    return sortie


def avis(probabilite):
    """Seuils sur la probabilité moyenne de MJO active d'une semaine."""
    return "active" if probabilite >= 0.6 else "faible" if probabilite <= 0.4 else "incertaine"


def titre_prevision(probabilites):
    """Titre à partir de la probabilité moyenne de MJO active de chaque semaine."""
    suite = []
    for p in probabilites:
        if not suite or suite[-1] != avis(p):
            suite.append(avis(p))
    suite = suite[:3]
    if suite == ["incertaine"]:
        return "Évolution incertaine de la MJO"
    return ("MJO prévue " if len(suite) < 3 else "MJO ") + ", puis ".join(suite)


ACCORD_MIN = 0.25  # en dessous (environ 15 % des jours d'hiver), la carte ne ressemble vraiment à aucun régime


def titre_regime(reg):
    """Régime du dernier jour, et sa durée s'il dure depuis plus d'un jour."""
    from regimes import NOMS
    marque = reg["accord"] >= ACCORD_MIN
    if not marque.iloc[-1]:
        return "Europe : régime peu marqué"
    n, duree = reg["regime"].iloc[-1], 0
    for q, m in zip(reg["regime"][::-1], marque[::-1]):
        if q != n or not m:
            break
        duree += 1
    return f"Régime : {NOMS[int(n)]}" + (f", depuis {duree} jours" if duree > 1 else "")
