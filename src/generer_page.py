"""Construit docs/index.html à partir de data/rmm.csv."""
import sys
from datetime import datetime, timezone
from pathlib import Path

from calculer_rmm import lire_rmm

PAGE = Path(__file__).resolve().parent.parent / "docs" / "index.html"
RETARD_MAX = 3  # jours avant d'afficher un avertissement
MOIS = ("janvier février mars avril mai juin juillet août "
        "septembre octobre novembre décembre").split()
REGIONS = {
    1: "hémisphère ouest et Afrique", 2: "océan Indien", 3: "océan Indien",
    4: "continent maritime", 5: "continent maritime", 6: "Pacifique ouest",
    7: "Pacifique ouest", 8: "hémisphère ouest et Afrique",
}


def date_fr(jour):
    return f"{'1er' if jour.day == 1 else jour.day} {MOIS[jour.month - 1]} {jour.year}"


def nombre(valeur, decimales=2):
    return f"{valeur:.{decimales}f}".replace(".", ",").replace("-", "−")


def construire(jours, maintenant):
    jour, _, _, phase, amplitude, provisoire = jours[-1]
    active = amplitude >= 1
    retard = (maintenant.date() - jour).days
    alerte = (f'<p class="alerte">⚠️ Dernière donnée disponible il y a {retard} jours : '
              "la source n’a pas été mise à jour.</p>") if retard > RETARD_MAX else ""
    if active:
        titre = f"MJO active en phase {phase}"
        detail = f"Convection renforcée : {REGIONS[phase]}."
    else:
        titre = "MJO peu active"
        detail = (f"L’indice pointe vers la phase {phase} ({REGIONS[phase]}), "
                  "mais le signal est trop faible pour être significatif.")
    lignes = "\n".join(
        f"<tr><td>{date_fr(j)[:-5]}{'*' if prov else ''}</td><td>{p}</td><td>{nombre(a)}</td>"
        f"<td>{'active' if a >= 1 else 'faible'}</td>"
        f"<td>{nombre(r1)}</td><td>{nombre(r2)}</td></tr>"
        for j, r1, r2, p, a, prov in reversed(jours[-10:]))
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Suivi de la MJO | Météo Pédagogie</title>
<style>
:root {{ color-scheme: light dark; --fond:#f6f8fa; --carte:#fff; --encre:#14202b; --discret:#556472; --trait:#d9e0e6; --accent:#0b6b8a; }}
@media (prefers-color-scheme: dark) {{ :root {{ --fond:#0f161c; --carte:#182129; --encre:#eef3f6; --discret:#a3b1bc; --trait:#2c3842; --accent:#6cc5e0; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--fond); color:var(--encre); font:16px/1.5 system-ui,sans-serif; }}
main {{ max-width:760px; margin:auto; padding:32px 16px; }}
h1 {{ font-size:1rem; color:var(--discret); margin:0 0 16px; }}
section {{ background:var(--carte); border:1px solid var(--trait); border-radius:12px; padding:24px; margin-bottom:16px; }}
h2 {{ font-size:1.1rem; margin:0 0 12px; }}
.titre {{ font-size:2rem; line-height:1.2; font-weight:700; margin:0 0 8px; color:var(--accent); }}
p {{ margin:0 0 8px; }}
.discret, footer {{ color:var(--discret); font-size:.9rem; }}
.alerte {{ border:1px solid currentColor; border-radius:8px; padding:12px; margin-bottom:16px; }}
.tableau {{ overflow-x:auto; }}
table {{ width:100%; border-collapse:collapse; font-variant-numeric:tabular-nums; white-space:nowrap; }}
th, td {{ text-align:right; padding:8px 0 8px 10px; border-bottom:1px solid var(--trait); }}
th {{ color:var(--discret); font-weight:600; font-size:.9rem; }}
th:first-child, td:first-child {{ text-align:left; padding-left:0; }}
tr:last-child td {{ border-bottom:0; }}
a {{ color:var(--accent); }}
@media (max-width:520px) {{ section {{ padding:20px 16px; }} td, th {{ font-size:.85rem; }} th:nth-child(4), td:nth-child(4) {{ display:none; }} }}
</style>
</head>
<body>
<main>
<h1>Suivi de la MJO (oscillation de Madden-Julian)</h1>
{alerte}
<section>
<p class="titre">{titre}</p>
<p>{detail}</p>
<p class="discret">Amplitude {nombre(amplitude)} (MJO active à partir de 1), {'valeur provisoire' if provisoire else 'observation'} du {date_fr(jour)}.</p>
</section>
<section>
<h2>Les 10 derniers jours</h2>
<div class="tableau"><table>
<thead><tr><th>Date</th><th>Phase</th><th>Amplitude</th><th>Signal</th><th>RMM1</th><th>RMM2</th></tr></thead>
<tbody>
{lignes}
</tbody>
</table></div>
<p class="discret">* Valeur provisoire, révisée quand l’OLR observée est disponible (environ 4 jours).</p>
</section>
<footer>
<p>Indice RMM recalculé par Météo Pédagogie selon la méthode de Wheeler et Hendon (2004). Ce n’est pas l’indice officiel
du Bureau of Meteorology, mais il en est très proche : corrélation de 0,99 et même phase environ 9 jours sur 10, sur les années de test 2020-2022 et 2024-2026.</p>
<p>Données : OLR et analyses du modèle GFS de la <a href="https://www.noaa.gov/">NOAA</a>. L’étalonnage utilise ERA5
(contient des informations modifiées du service Copernicus Climate Change).
Page générée le {date_fr(maintenant)} à {maintenant:%H:%M} UTC. Météo Pédagogie.</p>
</footer>
</main>
</body>
</html>
"""


def main():
    jours = [(l.Index.date(), l.rmm1, l.rmm2, l.phase, l.amplitude, l.provisoire) for l in lire_rmm().itertuples()]
    PAGE.parent.mkdir(exist_ok=True)
    PAGE.write_text(construire(jours, datetime.now(timezone.utc)), encoding="utf-8")
    print(f"Page écrite : {PAGE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
