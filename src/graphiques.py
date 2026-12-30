"""Diagramme de phase et amplitude des 40 derniers jours, en PNG pour la page et pour X."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager, patheffects
import numpy as np
import pandas as pd

import etat
from signature import signer

DOCS = Path(__file__).resolve().parent.parent / "docs"
JOURS = 40
ENCRE, DISCRET, TRAIT = "#14202b", "#5b6873", "#c9d2d9"
ACCENT, ZONE = "#0b6b8a", "#eef3f6"
SOURCES = "Sources : CEPMMT, NOAA\nCalage : ERA5 (Copernicus), BoM"
SIGNATURE = "Réalisation : @MeteoPedagogie"
for police in (DOCS.parent / "polices").glob("*.otf"):
    font_manager.fontManager.addfont(police)
STYLE = {"font.family": "Inter", "font.size": 12, "text.color": ENCRE, "axes.edgecolor": TRAIT,
         "axes.labelcolor": DISCRET, "xtick.color": DISCRET, "ytick.color": DISCRET, "savefig.dpi": 200}


def periode(r):
    return f"Du {etat.date_fr(r.index[0], r.index[0].year != r.index[-1].year)} au {etat.date_fr(r.index[-1])}"


def entete(fig, r, sous_titre):
    d, grand = r.iloc[-1], fig.get_figheight() > 5
    fig.text(0.04, 0.957, etat.titre(d.rmm1, d.rmm2, int(d.phase), d.amplitude), fontsize=20, weight="bold", va="center")
    fig.text(0.04, 0.912 if grand else 0.87, sous_titre, fontsize=12, color=DISCRET, va="center")
    y = 0.035 if grand else 0.055
    fig.text(0.04, y, SOURCES, fontsize=9, color=DISCRET, va="center", linespacing=1.35)
    signer(fig, 0.97, y, SIGNATURE, ha="right", va="center", fontsize=12, fontweight="bold", color=ENCRE, echelle=2.2)


def points(ax, x, y, provisoire, couleurs, taille=26):
    p = provisoire.astype(bool)
    taille = np.broadcast_to(taille, x.shape)
    ax.scatter(x[~p], y[~p], s=taille[~p], color=couleurs[~p], zorder=4)
    ax.scatter(x[p], y[p], s=taille[p], facecolor="white", edgecolor=couleurs[p], linewidth=1.6, zorder=4)


def diagramme(r):
    """Trajectoire dans le plan (RMM1, RMM2) : clair pour les jours anciens, foncé pour les récents."""
    fig = plt.figure(figsize=(6, 6.8))
    ax = fig.add_axes([0.1, 0.125, 0.8, 0.8 * 6 / 6.8])
    limite = max(3.0, np.ceil(r.amplitude.max() * 2 + 0.4) / 2)
    ax.set(xlim=(-limite, limite), ylim=(-limite, limite), xticks=[], yticks=[], aspect="equal")
    for a in np.radians([0, 45, 90, 135]):
        bout = limite / max(abs(np.cos(a)), abs(np.sin(a)))
        for s in (-1, 1):
            ax.plot([s * np.cos(a), s * bout * np.cos(a)], [s * np.sin(a), s * bout * np.sin(a)], color=TRAIT, lw=1, zorder=1)
    ax.add_patch(plt.Circle((0, 0), 1, facecolor=ZONE, edgecolor=DISCRET, lw=1.2, zorder=1))
    numeros = []
    for p in range(1, 9):
        a = np.radians(180 + 45 * (p - 0.5))
        k = 0.9 * limite / max(abs(np.cos(a)), abs(np.sin(a)))
        numeros.append((k * np.cos(a), k * np.sin(a)))
        ax.text(*numeros[-1], str(p), ha="center", va="center", fontsize=17, weight="bold", color="#8b98a3", zorder=2)
    for x, y, t, rot in ((0.5, -0.035, "Océan Indien", 0), (1.035, 0.5, "Continent maritime", 270),
                         (0.5, 1.035, "Pacifique ouest", 0), (-0.035, 0.5, "Hémisphère ouest et Afrique", 90)):
        ax.text(x, y, t, transform=ax.transAxes, ha="center", va="center", rotation=rot, fontsize=12)

    x, y, n = r.rmm1.to_numpy(), r.rmm2.to_numpy(), len(r)
    couleurs = matplotlib.colors.LinearSegmentedColormap.from_list("t", ["#a9cbd8", ACCENT, "#06374a"])(np.linspace(0, 1, n))
    for i in range(n - 1):
        ax.plot(x[i:i + 2], y[i:i + 2], color=couleurs[i + 1], lw=2.2, solid_capstyle="round", zorder=3)
    reperes = etat.reperes(r.index)
    tailles = np.where(np.isin(np.arange(n), list(reperes)), 34, 9)
    points(ax, x, y, r.provisoire.to_numpy(), couleurs, tailles)
    ax.scatter(x[-1], y[-1], s=130, facecolor="white", edgecolor=couleurs[-1], linewidth=3, zorder=5)

    # Une date tous les 3 jours, puis « faible », là où elles gênent le moins ; un trait relie les dates éloignées.
    courbe = np.column_stack([np.interp(np.linspace(0, n - 1, 12 * n), np.arange(n), v) for v in (x, y)])
    pouce = 2 * limite / 4.8  # unités du graphique par pouce
    prises = [(cx, cy, 0.13 * pouce, 0.15 * pouce) for cx, cy in numeros]

    def placer(texte, candidats, taille, **options):
        demi_l, demi_h = 0.0041 * taille * len(texte) * pouce, 0.0095 * taille * pouce
        def gene(c):
            hors = max(abs(c[0]) + demi_l, abs(c[1]) + demi_h) > limite * 0.99
            touche = ((np.abs(courbe[:, 0] - c[0]) < demi_l + 0.05 * pouce)
                      & (np.abs(courbe[:, 1] - c[1]) < demi_h + 0.05 * pouce)).sum()
            choc = sum(abs(px - c[0]) < demi_l + pl and abs(py - c[1]) < demi_h + ph for px, py, pl, ph in prises)
            return 1000 * hors + 200 * choc + 5 * touche + c[2]
        c = min(candidats, key=gene)
        prises.append((c[0], c[1], demi_l, demi_h))
        t = ax.text(c[0], c[1], texte, ha="center", va="center", fontsize=taille, zorder=6, **options)
        t.set_path_effects([patheffects.withStroke(linewidth=3, foreground="white")])
        return c[0], c[1]

    for i in sorted(reperes, reverse=True):
        texte, dernier = reperes[i], i == n - 1
        taille, candidats = (12, []) if dernier else (10, [])
        for marge in (0.08, 0.14, 0.22, 0.32, 0.45, 0.6, 0.8):
            for angle in np.radians(np.arange(0, 360, 15)):
                dx, dy = np.cos(angle), np.sin(angle)
                candidats.append((x[i] + dx * (marge + 0.0041 * taille * len(texte)) * pouce,
                                  y[i] + dy * (marge + 0.08) * pouce, 40 * marge))
        cx, cy = placer(texte, candidats, taille, weight="bold" if dernier else "normal")
        if np.hypot(cx - x[i], cy - y[i]) > (0.36 + 0.0041 * taille * len(texte)) * pouce:
            ax.plot([x[i], cx], [y[i], cy], color=DISCRET, lw=0.7, zorder=2.5)
    dedans = [(0.62 * k * np.cos(q), 0.8 * k * np.sin(q), 0) for k in (1, 0.8) for q in np.radians(np.arange(0, 360, 15))]
    placer("faible", dedans, 10, color=DISCRET)
    entete(fig, r, periode(r) + (" (cercles creux : provisoire)" if r.provisoire.any() else ""))
    return fig


def amplitude(r):
    """Amplitude quotidienne, zone limite autour du seuil et phase des jours actifs."""
    fig = plt.figure(figsize=(8, 4.5))
    ax = fig.add_axes([0.075, 0.27, 0.79, 0.54])
    haut = max(2.0, np.ceil(r.amplitude.max() * 2 + 0.3) / 2)
    t, a = np.arange(len(r)), r.amplitude.to_numpy()
    ax.axhspan(1 - etat.MARGE_SEUIL, 1 + etat.MARGE_SEUIL, color="#dbe6eb", lw=0, zorder=0)
    ax.axhline(1, color=DISCRET, lw=1, zorder=1)
    ax.fill_between(t, 1, np.maximum(a, 1), color=ACCENT, alpha=0.15, lw=0, interpolate=True, zorder=1)
    ax.plot(t, a, color=ACCENT, lw=2.4, zorder=3)
    points(ax, t, a, r.provisoire.to_numpy(), np.array([ACCENT] * len(r)), 22)
    ax.set(xlim=(-0.7, len(r) - 0.3), ylim=(0, haut), yticks=np.arange(0, haut + 0.1, 0.5), ylabel="Amplitude")
    ax.set_yticks(ax.get_yticks(), [etat.nombre(v, 1) for v in ax.get_yticks()])
    reperes = etat.reperes(r.index)
    ax.set_xticks(list(reperes), list(reperes.values()))
    ax.tick_params(length=0, pad=6, labelsize=11)
    ax.xaxis.set_tick_params(pad=30)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.text(1.01, 1.0, "seuil\nd’activité", transform=ax.get_yaxis_transform(), va="center", fontsize=11, color=DISCRET)

    # Bandeau des phases : une case par période continue, seulement quand la MJO n'est pas faible.
    actif = np.array([etat.signal(v) != "faible" for v in a])
    groupes = pd.Series(np.where(actif, r.phase, 0), index=t)
    for _, g in groupes.groupby((groupes != groupes.shift()).cumsum()):
        p, debut, fin = int(g.iloc[0]), g.index[0] - 0.5, g.index[-1] + 0.5
        ax.add_patch(plt.Rectangle((debut + 0.06, -0.105), fin - debut - 0.12, 0.08, transform=ax.get_xaxis_transform(),
                                   facecolor=ACCENT if p else ZONE, clip_on=False, lw=0))
        if p:
            ax.text((debut + fin) / 2, -0.067, str(p), transform=ax.get_xaxis_transform(), ha="center", va="center",
                    fontsize=11, weight="bold", color="white")
    ax.text(1.01, -0.067, "phase", transform=ax.transAxes, va="center", fontsize=11, color=DISCRET)
    entete(fig, r, periode(r) + (" (points creux : provisoire)" if r.provisoire.any() else ""))
    return fig


def creer(rmm, dossier=DOCS):
    r = rmm.tail(JOURS)
    with plt.rc_context(STYLE):
        for nom, f in (("diagramme_phase", diagramme), ("amplitude", amplitude)):
            fig = f(r)
            fig.savefig(dossier / f"{nom}.png", facecolor="white")
            plt.close(fig)


if __name__ == "__main__":
    from calculer_rmm import lire_rmm
    creer(lire_rmm())
