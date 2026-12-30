"""Construit docs/index.html à partir de data/vpm.csv."""
import sys
from datetime import datetime, timezone
from pathlib import Path

from telecharger_vpm import lire_archive

PAGE = Path(__file__).resolve().parent.parent / "docs" / "index.html"
RETARD_MAX = 8  # jours avant d'afficher un avertissement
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
    jour, _, _, phase, amplitude = jours[-1]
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
        f"<tr><td>{date_fr(j)[:-5]}</td><td>{p}</td><td>{nombre(a)}</td>"
        f"<td>{'active' if a >= 1 else 'faible'}</td>"
        f"<td>{nombre(r1)}</td><td>{nombre(r2)}</td></tr>"
        for j, r1, r2, p, a in reversed(jours[-10:]))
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
<p class="alerte">Indice provisoire : son amplitude est souvent plus faible que celle du RMM officiel. Une MJO active peut donc apparaître « peu active ».</p>
<section>
<p class="titre">{titre}</p>
<p>{detail}</p>
<p class="discret">Amplitude {nombre(amplitude)} (MJO active à partir de 1), observation du {date_fr(jour)}.</p>
</section>
<section>
<h2>Les 10 derniers jours</h2>
<div class="tableau"><table>
<thead><tr><th>Date</th><th>Phase</th><th>Amplitude</th><th>Signal</th><th>Axe 1</th><th>Axe 2</th></tr></thead>
<tbody>
{lignes}
</tbody>
</table></div>
</section>
<footer>
<p>Source : indice VPM de la <a href="https://psl.noaa.gov/mjo/mjoindex/">NOAA PSL</a>, présenté dans le repère du RMM
(axes 1 et 2 équivalents à RMM1 et RMM2). Proche du RMM officiel australien, il peut en différer d’une phase.
Page générée le {date_fr(maintenant)} à {maintenant:%H:%M} UTC. Météo Pédagogie.</p>
</footer>
</main>
</body>
</html>
"""


def main():
    jours = lire_archive()
    if not jours:
        print("Aucune archive : page non générée.", file=sys.stderr)
        return 1
    PAGE.parent.mkdir(exist_ok=True)
    PAGE.write_text(construire(jours, datetime.now(timezone.utc)), encoding="utf-8")
    print(f"Page écrite : {PAGE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
