"""Diagramme de phase et amplitude des 40 derniers jours, en PNG pour la page et pour X."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager, patheffects
import numpy as np
import pandas as pd

import etat
import regimes
import z500
from prevoir import RACCORD
from signature import signer

DOCS = Path(__file__).resolve().parent.parent / "docs"
JOURS = 40
ENCRE, DISCRET, TRAIT = "#14202b", "#5b6873", "#c9d2d9"
ACCENT, ZONE = "#0b6b8a", "#eef3f6"
EUROPE, AMERIQUE = "#c2410c", "#6d4bb3"
SOURCES = "Sources : CEPMMT, NOAA\nCalage : ERA5 (Copernicus), BoM"
SOURCES_PREVISION = "Sources : CEPMMT (ENS), NOAA (GEFS)\nCalage : ERA5 (Copernicus), BoM"
SOURCES_REGIMES = "Sources : ERA5 (Copernicus), CEPMMT, NOAA\nRMM officiel : BoM"
COULEURS_REGIMES = ("#c2410c", "#2b6cb0", "#6d8f2f", "#b7791f")
SIGNATURE = "Réalisation : @MeteoPedagogie"
for police in (DOCS.parent / "polices").glob("*.otf"):
    font_manager.fontManager.addfont(police)
STYLE = {"font.family": "Inter", "font.size": 12, "text.color": ENCRE, "axes.edgecolor": TRAIT,
         "axes.labelcolor": DISCRET, "xtick.color": DISCRET, "ytick.color": DISCRET, "savefig.dpi": 200}


def periode(r):
    return f"Du {etat.date_fr(r.index[0], r.index[0].year != r.index[-1].year)} au {etat.date_fr(r.index[-1])}"


def entete(fig, r, sous_titre, titre=None, sources=SOURCES):
    d = r.iloc[-1]
    fig.text(0.04, 0.957, titre or etat.titre(d.rmm1, d.rmm2, int(d.phase), d.amplitude), fontsize=20, weight="bold", va="center")
    fig.text(0.04, 0.957 - 0.34 / fig.get_figheight(), sous_titre, fontsize=12, color=DISCRET, va="center")
    y = 0.27 / fig.get_figheight()
    fig.text(0.04, y, sources, fontsize=9, color=DISCRET, va="center", linespacing=1.35)
    signer(fig, 0.97, y, SIGNATURE, ha="right", va="center", fontsize=12, fontweight="bold", color=ENCRE, echelle=2.2)


def points(ax, x, y, provisoire, couleurs, taille=26):
    p = provisoire.astype(bool)
    taille = np.broadcast_to(taille, x.shape)
    ax.scatter(x[~p], y[~p], s=taille[~p], color=couleurs[~p], zorder=4)
    ax.scatter(x[p], y[p], s=taille[p], facecolor="white", edgecolor=couleurs[p], linewidth=1.6, zorder=4)


def cadre(ax, limite):
    """Fond du diagramme de phase ; renvoie la position des numéros de phase."""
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
    return numeros


class Etiquettes:
    """Place chaque texte là où il gêne le moins les courbes, les numéros de phase et les autres textes."""

    def __init__(self, ax, limite, numeros, courbes):
        self.ax, self.limite, self.pouce = ax, limite, 2 * limite / 4.8  # unités du graphique par pouce
        self.prises = [(x, y, 0.13 * self.pouce, 0.15 * self.pouce) for x, y in numeros]
        self.points = np.vstack([np.column_stack([np.interp(np.linspace(0, len(x) - 1, 12 * len(x)), np.arange(len(x)), v)
                                                  for v in (x, y)]) for x, y in courbes])

    def placer(self, texte, candidats, taille, **options):
        demi_l, demi_h, marge = 0.0041 * taille * len(texte) * self.pouce, 0.0095 * taille * self.pouce, 0.05 * self.pouce

        def gene(c):
            hors = max(abs(c[0]) + demi_l, abs(c[1]) + demi_h) > self.limite * 0.99
            touche = ((np.abs(self.points[:, 0] - c[0]) < demi_l + marge)
                      & (np.abs(self.points[:, 1] - c[1]) < demi_h + marge)).sum()
            choc = sum(abs(x - c[0]) < demi_l + dl and abs(y - c[1]) < demi_h + dh for x, y, dl, dh in self.prises)
            return 1000 * hors + 200 * choc + 5 * touche + c[2]

        c = min(candidats, key=gene)
        self.prises.append((c[0], c[1], demi_l, demi_h))
        t = self.ax.text(c[0], c[1], texte, ha="center", va="center", fontsize=taille, zorder=6, **options)
        t.set_path_effects([patheffects.withStroke(linewidth=3, foreground="white")])
        return c[0], c[1]

    def dater(self, x, y, texte, dernier=False, **options):
        """Écrit une date près du point ; un trait fin la relie si elle est éloignée."""
        taille = 12 if dernier else 10
        demi, candidats = 0.0041 * taille * len(texte), []
        for marge in (0.08, 0.14, 0.22, 0.32, 0.45, 0.6, 0.8):
            for angle in np.radians(np.arange(0, 360, 15)):
                candidats.append((x + np.cos(angle) * (marge + demi) * self.pouce,
                                  y + np.sin(angle) * (marge + 0.08) * self.pouce, 40 * marge))
        cx, cy = self.placer(texte, candidats, taille, weight="bold" if dernier else "normal", **options)
        if np.hypot(cx - x, cy - y) > (0.36 + demi) * self.pouce:
            self.ax.plot([x, cx], [y, cy], color=DISCRET, lw=0.7, zorder=2.5)

    def faible(self):
        angles = np.radians(np.arange(0, 360, 15))
        self.placer("faible", [(0.62 * k * np.cos(q), 0.8 * k * np.sin(q), 0) for k in (1, 0.8) for q in angles],
                    10, color=DISCRET)


def diagramme(r):
    """Trajectoire dans le plan (RMM1, RMM2) : clair pour les jours anciens, foncé pour les récents."""
    fig = plt.figure(figsize=(6, 6.8))
    ax = fig.add_axes([0.1, 0.125, 0.8, 0.8 * 6 / 6.8])
    limite = max(3.0, np.ceil(r.amplitude.max() * 2 + 0.4) / 2)
    numeros = cadre(ax, limite)
    x, y, n = r.rmm1.to_numpy(), r.rmm2.to_numpy(), len(r)
    couleurs = matplotlib.colors.LinearSegmentedColormap.from_list("t", ["#a9cbd8", ACCENT, "#06374a"])(np.linspace(0, 1, n))
    for i in range(n - 1):
        ax.plot(x[i:i + 2], y[i:i + 2], color=couleurs[i + 1], lw=2.2, solid_capstyle="round", zorder=3)
    reperes = etat.reperes(r.index)
    tailles = np.where(np.isin(np.arange(n), list(reperes)), 34, 9)
    points(ax, x, y, r.provisoire.to_numpy(), couleurs, tailles)
    ax.scatter(x[-1], y[-1], s=130, facecolor="white", edgecolor=couleurs[-1], linewidth=3, zorder=5)

    # Une date tous les 3 jours, puis « faible », là où elles gênent le moins.
    e = Etiquettes(ax, limite, numeros, [(x, y)])
    for i in sorted(reperes, reverse=True):
        e.dater(x[i], y[i], reperes[i], dernier=i == n - 1)
    e.faible()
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


def diagramme_prevision(r, cep, gefs, titre, cep46=None, horizon_gefs=21):
    """Observations récentes, puis moyenne et scénarios de chaque modèle ; pointillés : CEPMMT à 46 jours."""
    fig = plt.figure(figsize=(6, 7.1))
    ax = fig.add_axes([0.1, 0.12, 0.8, 0.8 * 6 / 7.1])
    passe, dernier = r.tail(15), r.index[-1]
    suites = []
    for (run, v), couleur, nom, fin in ((cep, EUROPE, "CEPMMT (européen)", 99), (gefs, AMERIQUE, "NOAA (américain)", horizon_gefs)):
        debut = (dernier - run).days + 1
        v = v[:, debut:debut + fin]
        suites.append((v, pd.date_range(dernier + pd.Timedelta(days=1), periods=v.shape[1]), couleur, nom))
    extremes = [np.quantile(np.hypot(v[..., 0], v[..., 1]), 0.9) for v, *_ in suites]
    limite = max(2.5, np.ceil(max(passe.amplitude.max() + 0.2, *extremes) * 2) / 2)
    numeros = cadre(ax, limite)
    x0, y0 = passe.rmm1.iloc[-1], passe.rmm2.iloc[-1]
    ax.plot(passe.rmm1, passe.rmm2, color=ACCENT, lw=2.6, zorder=4, label="Observé")
    courbes = [(passe.rmm1.to_numpy(), passe.rmm2.to_numpy())]
    for v, jours, couleur, nom in suites:
        for s in v:
            ax.plot(np.r_[x0, s[:, 0]], np.r_[y0, s[:, 1]], color=couleur, lw=0.6, alpha=0.13, zorder=2)
        m = np.vstack([[x0, y0], v.mean(axis=0)])
        ax.plot(m[:, 0], m[:, 1], color="white", lw=4.6, zorder=4)
        ax.plot(m[:, 0], m[:, 1], color=couleur, lw=2.6, zorder=4.1, label=nom)
        ax.scatter(m[3::3, 0], m[3::3, 1], s=24, color=couleur, zorder=5)
        courbes.append((m[:, 0], m[:, 1]))
    if cep46:
        v, jours = suites[0][0], suites[0][1]
        debut = (jours[-1] - cep46[0]).days + 1
        suite = cep46[1][:, debut - 1:debut + horizon_gefs - len(jours)].mean(axis=0)
        fondu = np.r_[1, RACCORD, np.zeros(len(suite))][:len(suite), None]
        suite = suite + fondu * (v[:, -1].mean(axis=0) - suite[0])
        ax.plot(suite[:, 0], suite[:, 1], color="white", lw=4.6, zorder=4)
        ax.plot(suite[:, 0], suite[:, 1], color=EUROPE, lw=2.2, ls=(0, (1.5, 1.2)), zorder=4.1)
        courbes.append((suite[:, 0], suite[:, 1]))
    ax.scatter(x0, y0, s=110, facecolor="white", edgecolor=ACCENT, linewidth=3, zorder=6)
    e = Etiquettes(ax, limite, numeros, courbes)
    e.dater(x0, y0, etat.date_courte(dernier), dernier=True, color=ACCENT)
    for v, jours, couleur, _ in suites:
        fin, jour = v[:, -1].mean(axis=0), jours[-1]
        if cep46 and couleur == EUROPE:
            fin, jour = suite[-1], suites[1][1][-1]
        e.dater(*fin, etat.date_courte(jour), dernier=True, color=couleur)
    m, jours = suites[0][0].mean(axis=0), suites[0][1]
    for i in range(2, len(m) - 2, 3):
        e.dater(*m[i], etat.date_courte(jours[i]) if i == 2 else str(jours[i].day), color=EUROPE)
    fig.legend(*ax.get_legend_handles_labels(), loc="center left", bbox_to_anchor=(0.025, 0.874), ncols=3, frameon=False,
               fontsize=11, handlelength=1.4, columnspacing=1.5, handletextpad=0.5)
    entete(fig, r, f"Du {etat.date_fr(suites[0][1][0], False)} au {etat.date_fr(suites[1][1][-1])}" + (" ; pointillés : après 15 jours" if cep46 else " : moyennes et scénarios"), titre, SOURCES_PREVISION)
    return fig


ZONES = (("Océan Indien", (2, 3), "#0b7a9c"), ("Indonésie", (4, 5), "#d98a10"), ("Pacifique ouest", (6, 7), "#8257c2"),
         ("Amérique et Afrique", (8, 1), "#b8402a"))


def arrondir(valeurs):
    """Entiers dont la somme est celle des valeurs, arrondie : ce qui est écrit s'additionne exactement."""
    bas = np.floor(valeurs).astype(int)
    reste = int(round(float(np.sum(valeurs)))) - bas.sum()
    bas[np.argsort(bas - valeurs)[:reste]] += 1
    return bas


def semaines(r, p, titre):
    """Pour chaque semaine : chance que la MJO soit active et, en couleur, la région où elle le serait."""
    fig = plt.figure(figsize=(8, 5.6))
    ax = fig.add_axes([0.345, 0.16, 0.615, 0.53])
    debuts = list(range(0, len(p), 7))
    for n, i in enumerate(debuts):
        q = p.iloc[i:i + 7].mean() * 100
        parts, gauche = arrondir(np.array([q[a] + q[b] for _, (a, b), _ in ZONES])), 0
        if (parts == 1).any():  # trop étroit pour porter son chiffre : réuni au plus grand, pour que le compte tombe juste
            parts[parts.argmax()] += (parts == 1).sum() if parts.max() > 1 else 0
            parts[parts == 1] = 0 if parts.max() > 1 else 1
        ax.barh(n, 100, height=0.62, color="#e6ebef", zorder=1)
        for v, (_, _, couleur) in zip(parts, ZONES):
            ax.barh(n, v, left=gauche, height=0.62, color=couleur, edgecolor="white", linewidth=1.5, zorder=2)
            if v >= 2:
                ax.text(gauche + v / 2, n, str(v), ha="center", va="center", color=ENCRE if couleur == "#d98a10" else "white",
                        fontsize=12 if v >= 4 else 9.5, weight="bold", zorder=3)
            gauche += v
        ax.text((gauche + 100) / 2, n, f"MJO faible : {100 - gauche}", ha="center", va="center", color=DISCRET, fontsize=12)
        a, b = p.index[i], p.index[min(i + 6, len(p) - 1)]
        dates = f"{'1er' if a.day == 1 else a.day} au {etat.date_courte(b)}" if a.month == b.month else f"{etat.date_courte(a)} au {etat.date_courte(b)}"
        ax.text(-49.6, n, dates, va="center", fontsize=12)
        ax.text(-4, n, f"{gauche} %", va="center", ha="right", fontsize=19, weight="bold")
    ax.set(xlim=(0, 100), ylim=(len(debuts) - 0.5, -0.5))
    ax.axis("off")
    fig.text(0.315, 0.735, "MJO active", ha="right", va="center", fontsize=12, color=DISCRET)
    fig.text(0.345, 0.735, "Où serait-elle ? (en %)", va="center", fontsize=12, color=DISCRET)
    poignees = [plt.Rectangle((0, 0), 1, 1, color=c) for *_, c in ZONES]
    fig.legend(poignees, [nom for nom, *_ in ZONES], loc="center left", bbox_to_anchor=(0.025, 0.81), ncols=4, frameon=False, fontsize=11.5,
               handlelength=1, handleheight=1, columnspacing=1.6, handletextpad=0.5)
    entete(fig, r, "Chance que la MJO soit active chaque semaine, et région concernée", titre, SOURCES_PREVISION)
    return fig


def probabilites(r, p, titre):
    """Probabilité de MJO active, jour par jour, puis détail par phase (la somme des phases donne la première ligne)."""
    fig = plt.figure(figsize=(8, 5.6))
    ax = fig.add_axes([0.13, 0.2, 0.84, 0.66])
    v = np.vstack([1 - p[0], p[list(range(1, 9))].to_numpy().T]) * 100
    teintes = matplotlib.colors.LinearSegmentedColormap.from_list("p", ["#ffffff", "#9cc6d4", ACCENT, "#06374a"])
    y = np.r_[0, np.arange(8) + 1.35]
    for i in range(9):
        for k in range(v.shape[1]):
            ax.add_patch(plt.Rectangle((k + 0.03, y[i] + 0.04), 0.94, 0.92, facecolor=teintes(v[i, k] / 100), edgecolor=TRAIT, lw=0.5))
            if i == 0 or round(v[i, k]) >= 5:
                ax.text(k + 0.5, y[i] + 0.5, f"{v[i, k]:.0f}", ha="center", va="center", fontsize=10,
                        color="white" if v[i, k] > 50 else ENCRE)
    ax.set(xlim=(0, v.shape[1]), ylim=(9.4, 0))
    ax.set_yticks(y + 0.5, ["MJO active"] + [f"Phase {q}" for q in range(1, 9)], color=ENCRE)
    ax.get_yticklabels()[0].set_fontweight("bold")
    ax.set_xticks(np.arange(v.shape[1]) + 0.5,
                  [etat.date_courte(j).replace(" ", "\n") if k == 0 or j.day == 1 else str(j.day) for k, j in enumerate(p.index)])
    ax.tick_params(length=0, pad=5, labelsize=11)
    ax.spines[:].set_visible(False)
    entete(fig, r, "Probabilité en % : la première ligne est la somme des huit phases", titre, SOURCES_PREVISION)
    return fig


def scores(r, t):
    """Corrélation avec le RMM officiel selon l'échéance, avec intervalle à 90 %."""
    fig = plt.figure(figsize=(8, 4.8))
    ax = fig.add_axes([0.095, 0.25, 0.735, 0.55])
    ax.axhline(0.5, color=DISCRET, lw=1, ls=(0, (4, 3)), zorder=1)
    ax.text(1.2, 0.46, "limite d’utilité", fontsize=11, color=DISCRET, va="top")
    for nom, couleur, texte in (("persistance", "#8b98a3", "MJO figée\n(référence)"), ("gefs", AMERIQUE, "NOAA"), ("cep", EUROPE, "CEPMMT")):
        d = t[(t["modele"] == nom) & t["jour"].between(1, 28)]
        ax.fill_between(d["jour"], d["bas"], d["haut"], color=couleur, alpha=0.15, lw=0, zorder=2)
        ax.plot(d["jour"], d["correlation"], color=couleur, lw=2.6, zorder=3)
        fin = d.iloc[-1]
        ax.text(fin["jour"] + 0.5, fin["correlation"], texte, color=couleur if nom != "persistance" else DISCRET, weight="bold", va="center")
    ax.set(xlim=(1, 28), ylim=(-0.12, 1.02), yticks=np.arange(0, 1.1, 0.25), xticks=[1, 7, 14, 21, 28], ylabel="Corrélation")
    ax.set_yticks(ax.get_yticks(), [etat.nombre(v) for v in ax.get_yticks()])
    ax.set_xticks(ax.get_xticks(), ["1 jour", "7 jours", "14 jours", "21 jours", "28 jours"])
    ax.tick_params(length=0, pad=6, labelsize=11)
    ax.spines[["top", "right", "left"]].set_visible(False)
    n = int(t["previsions"].iloc[0])
    entete(fig, r, f"Accord avec le RMM observé selon l’échéance ({n} prévisions, 2025-2026)",
           "Des prévisions utiles au-delà de deux semaines", SOURCES_PREVISION)
    return fig


def fiabilite(r, t):
    """Probabilité annoncée de MJO active et fréquence réellement observée, sur les prévisions passées."""
    fig = plt.figure(figsize=(6, 7))
    ax = fig.add_axes([0.14, 0.17, 0.82, 0.82 * 6 / 7])
    ax.plot([0, 100], [0, 100], color=DISCRET, lw=1, ls=(0, (4, 3)), zorder=1)
    ax.text(12, 8, "accord parfait", fontsize=11, color=DISCRET, rotation=45, rotation_mode="anchor", va="top")
    for semaines, couleur, forme, decalage in (("1-2", ACCENT, "o", -0.6), ("3-4", "#b7791f", "D", 0.6)):
        d = t[t["semaines"] == semaines]
        x, y = d["annonce"] * 100 + decalage, d["arrive"] * 100
        ax.errorbar(x, y, yerr=[y - d["bas"] * 100, d["haut"] * 100 - y], fmt="none", ecolor=couleur, elinewidth=1.6, alpha=0.55, zorder=2)
        ax.scatter(x, y, s=75, marker=forme, color=couleur, edgecolor="white", linewidth=1, zorder=3, label=f"Semaines {semaines.replace('-', ' et ')}")
    graduations = np.arange(0, 101, 20)
    ax.set(xlim=(-2, 102), ylim=(-2, 102), xticks=graduations, yticks=graduations, xlabel="Probabilité annoncée de MJO active (%)",
           ylabel="Fréquence observée (%)", aspect="equal")
    ax.grid(color=TRAIT, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=6, labelsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper left", frameon=False, fontsize=12, handletextpad=0.3)
    entete(fig, r, "Tests sur 91 et 257 prévisions passées, barres : intervalle à 90 %", "Des probabilités fiables", SOURCES_PREVISION)
    return fig


def prevu_observe(r, suivi, echeance=7, jours=40):
    """Amplitude observée et amplitude annoncée `echeance` jours plus tôt."""
    fig = plt.figure(figsize=(8, 4.8))
    ax = fig.add_axes([0.075, 0.23, 0.885, 0.53])
    o = r.tail(jours)
    s = suivi[(suivi["echeance"] == echeance) & (suivi["jour"] >= o.index[0])]
    ax.axhline(1, color=DISCRET, lw=1, zorder=1)
    ax.plot(o.index, o["amplitude"], color=ACCENT, lw=2.8, zorder=3, label="Observé")
    for nom, couleur, texte, forme in (("cep", EUROPE, "CEPMMT", "o"), ("gefs", AMERIQUE, "NOAA", "D")):
        d = s[s["modele"] == nom].sort_values("jour")
        ax.plot(d["jour"], d["amplitude"], color=couleur, lw=1.2, alpha=0.6, marker=forme, ms=5.5, zorder=4, label=texte)
    haut = max(2.0, np.ceil(max(o["amplitude"].max(), s["amplitude"].max() if len(s) else 0) * 2 + 0.3) / 2)
    ax.text(o.index[0], 0.95, "seuil d’activité", fontsize=10, color=DISCRET, va="top").set_path_effects(
        [patheffects.withStroke(linewidth=3, foreground="white")])
    reperes = etat.reperes(o.index)
    ax.set(xlim=(o.index[0] - pd.Timedelta(hours=12), o.index[-1] + pd.Timedelta(hours=16)), ylim=(0, haut),
           yticks=np.arange(0, haut + 0.1, 0.5), ylabel="Amplitude")
    ax.set_yticks(ax.get_yticks(), [etat.nombre(v, 1) for v in ax.get_yticks()])
    ax.set_xticks([o.index[i] for i in reperes], list(reperes.values()))
    ax.tick_params(length=0, pad=6, labelsize=11)
    ax.spines[["top", "right", "left"]].set_visible(False)
    fig.legend(*ax.get_legend_handles_labels(), loc="center left", bbox_to_anchor=(0.03, 0.81), ncols=3, frameon=False,
               fontsize=11, handlelength=1.6, columnspacing=1.5, handletextpad=0.5)
    entete(fig, r, f"Amplitude annoncée {echeance} jours à l’avance (scénario médian)", "Prévu, puis observé", SOURCES_PREVISION)
    return fig


def carte_regime(r, reg, anomalie):
    """Anomalie de Z500 du dernier jour et régimes des 40 derniers jours."""
    fig = plt.figure(figsize=(8, 6.6))
    ax = fig.add_axes([0.04, 0.26, 0.82, 0.6])
    niveaux = [-360, -300, -240, -180, -120, -60, 60, 120, 180, 240, 300, 360]
    teintes = matplotlib.colors.LinearSegmentedColormap.from_list("z", ["#1e4f8a", "#6fa3d0", "#ffffff", "#f0a07a", "#a83210"])
    c = ax.contourf(z500.LONGITUDES, z500.LATITUDES, anomalie, niveaux, cmap=teintes, extend="both",
                    norm=matplotlib.colors.TwoSlopeNorm(0, -360, 360))
    for polygone in json.loads((DOCS.parent / "carto" / "terres.json").read_text(encoding="utf-8")):
        q = np.array(polygone, dtype=float)
        q[1:][np.abs(np.diff(q[:, 0])) > 180] = np.nan  # côtes qui franchissent la ligne de changement de date
        ax.plot(q[:, 0], q[:, 1], color="#44515c", lw=0.7)
    ax.set(xlim=(-90, 40), ylim=(20, 80), xticks=[], yticks=[], aspect=1.55)
    ax.spines[:].set_color(TRAIT)
    b = fig.colorbar(c, cax=fig.add_axes([0.885, 0.3, 0.018, 0.5]), ticks=[-300, -180, -60, 60, 180, 300])
    b.ax.set_yticklabels(["−300", "−180", "−60", "60", "180", "300"], fontsize=10)
    b.outline.set_visible(False)
    b.ax.tick_params(length=0)
    b.ax.set_title("mètres", fontsize=10, color=DISCRET, loc="left")

    bande = fig.add_axes([0.04, 0.165, 0.82, 0.035])
    d = reg.tail(JOURS)
    for i, (n, accord) in enumerate(zip(d["regime"], d["accord"])):
        bande.add_patch(plt.Rectangle((i + 0.04, 0), 0.92, 1, facecolor=COULEURS_REGIMES[n] if accord >= etat.ACCORD_MIN else "#d5dbe0", lw=0))
    reperes = etat.reperes(d.index)
    bande.set(xlim=(0, len(d)), ylim=(0, 1), yticks=[])
    bande.set_xticks([i + 0.5 for i in reperes], list(reperes.values()))
    bande.tick_params(length=0, labelsize=10, pad=3)
    bande.spines[:].set_visible(False)
    legendes = [*zip(COULEURS_REGIMES, regimes.NOMS), ("#d5dbe0", "Peu marqué")]
    fig.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c, _ in legendes], [n for _, n in legendes], loc="center left",
               bbox_to_anchor=(0.03, 0.225), ncols=5, frameon=False, fontsize=10, handlelength=0.9, handleheight=0.9,
               handletextpad=0.4, columnspacing=1.2)
    entete(fig, r, f"Écart à la normale de l’altitude à 500 hPa, le {etat.date_fr(reg.index[-1])}", etat.titre_regime(reg), SOURCES_REGIMES)
    return fig


def lien_regimes(r, lien):
    """Écart de fréquence de chaque régime 10 à 14 jours après chaque phase active de la MJO."""
    fig = plt.figure(figsize=(8, 4.9))
    ax = fig.add_axes([0.245, 0.23, 0.725, 0.56])
    t = lien[lien["jours_apres"] == "10-14"].set_index(["regime", "phase"])
    teintes = matplotlib.colors.LinearSegmentedColormap.from_list("e", ["#2b6cb0", "#ffffff", "#c2410c"])
    for i, nom in enumerate(regimes.NOMS):
        for p in range(1, 9):
            v, solide = int(round(t.loc[(nom, p), "ecart"])), t.loc[(nom, p), "p"] < 0.05
            ax.add_patch(plt.Rectangle((p - 1 + 0.03, i + 0.04), 0.94, 0.92, lw=0.6, edgecolor=TRAIT,
                                       facecolor=teintes(0.5 + v / 26) if solide else "#f5f7f8"))
            ax.text(p - 0.5, i + 0.5, ("+" if v > 0 else "−" if v < 0 else "") + str(abs(v)), ha="center", va="center",
                    fontsize=15 if solide else 11, weight="bold" if solide else "normal", color=ENCRE if solide else "#7b8791")
    frequences = t["frequence_normale"].groupby(level=0).first()
    ax.set(xlim=(0, 8), ylim=(4, 0))
    ax.set_yticks(np.arange(4) + 0.5, [f"{n}\n{frequences[n]:.0f} % des jours" for n in regimes.NOMS], color=ENCRE)
    ax.set_xticks(np.arange(8) + 0.5, [f"Phase {p}" for p in range(1, 9)], color=ENCRE)
    ax.xaxis.tick_top()
    ax.tick_params(length=0, pad=6, labelsize=11)
    ax.spines[:].set_visible(False)
    fig.text(0.97, 0.185, "En gris : écart qui peut être dû au hasard. Hivers 1979-2026, MJO active.", ha="right", fontsize=10, color=DISCRET)
    entete(fig, r, "Points de % en plus ou en moins, 10 à 14 jours après chaque phase", "La MJO fait pencher la NAO", SOURCES_REGIMES)
    return fig


def enregistrer(figures, dossier):
    with plt.rc_context(STYLE):
        for nom, dessiner in figures.items():
            fig = dessiner()
            fig.savefig(dossier / f"{nom}.png", facecolor="white")
            plt.close(fig)


def creer(rmm, dossier=DOCS):
    r = rmm.tail(JOURS)
    enregistrer({"diagramme_phase": lambda: diagramme(r), "amplitude": lambda: amplitude(r)}, dossier)


def creer_previsions(rmm, cep, gefs, p, titre, dossier=DOCS, cep46=None):
    enregistrer({"prevision": lambda: diagramme_prevision(rmm, cep, gefs, titre, cep46),
                 "semaines": lambda: semaines(rmm, p, titre),
                 "probabilites": lambda: probabilites(rmm, p, titre)}, dossier)


def creer_verification(rmm, t, suivi, tests, dossier=DOCS):
    enregistrer({"fiabilite": lambda: fiabilite(rmm, tests), "scores": lambda: scores(rmm, t), "prevu_observe": lambda: prevu_observe(rmm, suivi)}, dossier)


def creer_regimes(rmm, reg, anomalie, lien, dossier=DOCS):
    enregistrer({"regime": lambda: carte_regime(rmm, reg, anomalie), "lien_mjo_regimes": lambda: lien_regimes(rmm, lien)}, dossier)


if __name__ == "__main__":
    from calculer_rmm import lire_rmm
    creer(lire_rmm())
