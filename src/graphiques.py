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
EUROPE, AMERIQUE = "#c2410c", "#6d4bb3"
SOURCES = "Sources : CEPMMT, NOAA\nCalage : ERA5 (Copernicus), BoM"
SOURCES_PREVISION = "Sources : CEPMMT (ENS), NOAA (GEFS)\nCalage : ERA5 (Copernicus), BoM"
SIGNATURE = "Réalisation : @MeteoPedagogie"
for police in (DOCS.parent / "polices").glob("*.otf"):
    font_manager.fontManager.addfont(police)
STYLE = {"font.family": "Inter", "font.size": 12, "text.color": ENCRE, "axes.edgecolor": TRAIT,
         "axes.labelcolor": DISCRET, "xtick.color": DISCRET, "ytick.color": DISCRET, "savefig.dpi": 200}


def periode(r):
    return f"Du {etat.date_fr(r.index[0], r.index[0].year != r.index[-1].year)} au {etat.date_fr(r.index[-1])}"


def entete(fig, r, sous_titre, titre=None, sources=SOURCES):
    d, grand = r.iloc[-1], fig.get_figheight() > 5
    fig.text(0.04, 0.957, titre or etat.titre(d.rmm1, d.rmm2, int(d.phase), d.amplitude), fontsize=20, weight="bold", va="center")
    fig.text(0.04, 0.957 - 0.34 / fig.get_figheight(), sous_titre, fontsize=12, color=DISCRET, va="center")
    y = 0.035 if grand else 0.055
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


def diagramme_prevision(r, cep, gefs, titre, horizon_gefs=21):
    """Observations récentes, puis moyenne et scénarios de chaque modèle."""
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
    ax.scatter(x0, y0, s=110, facecolor="white", edgecolor=ACCENT, linewidth=3, zorder=6)
    e = Etiquettes(ax, limite, numeros, courbes)
    e.dater(x0, y0, etat.date_courte(dernier), dernier=True, color=ACCENT)
    for v, jours, couleur, _ in suites:
        m = v.mean(axis=0)
        e.dater(*m[-1], etat.date_courte(jours[-1]), dernier=True, color=couleur)
    m, jours = suites[0][0].mean(axis=0), suites[0][1]
    for i in range(2, len(m) - 2, 3):
        e.dater(*m[i], etat.date_courte(jours[i]) if i == 2 else str(jours[i].day), color=EUROPE)
    fig.legend(*ax.get_legend_handles_labels(), loc="center left", bbox_to_anchor=(0.025, 0.874), ncols=3, frameon=False,
               fontsize=11, handlelength=1.4, columnspacing=1.5, handletextpad=0.5)
    entete(fig, r, f"Du {etat.date_fr(suites[0][1][0], False)} au {etat.date_fr(suites[1][1][-1])} : moyennes et scénarios", titre, SOURCES_PREVISION)
    return fig


def probabilites(r, p, titre):
    """Probabilité de chaque phase, jour par jour, et de MJO faible."""
    fig = plt.figure(figsize=(8, 5.6))
    ax = fig.add_axes([0.13, 0.2, 0.84, 0.66])
    ordre = [*range(1, 9), 0]
    v = p[ordre].to_numpy().T * 100
    teintes = matplotlib.colors.LinearSegmentedColormap.from_list("p", ["#ffffff", "#9cc6d4", ACCENT, "#06374a"])
    y = np.r_[np.arange(8), 8.35]
    for i in range(9):
        for k in range(v.shape[1]):
            ax.add_patch(plt.Rectangle((k + 0.03, y[i] + 0.04), 0.94, 0.92, facecolor=teintes(v[i, k] / 100), edgecolor=TRAIT, lw=0.5))
            if round(v[i, k]) >= 10:
                ax.text(k + 0.5, y[i] + 0.5, f"{v[i, k]:.0f}", ha="center", va="center", fontsize=11,
                        color="white" if v[i, k] > 45 else ENCRE)
    ax.set(xlim=(0, v.shape[1]), ylim=(9.4, 0))
    ax.set_yticks(y + 0.5, [f"Phase {q}" for q in range(1, 9)] + ["MJO faible"], color=ENCRE)
    ax.set_xticks(np.arange(v.shape[1]) + 0.5,
                  [etat.date_courte(j).replace(" ", "\n") if k == 0 or j.day == 1 else str(j.day) for k, j in enumerate(p.index)])
    ax.tick_params(length=0, pad=5, labelsize=11)
    ax.spines[:].set_visible(False)
    entete(fig, r, "Probabilité en %, modèles européen (75 %) et américain (25 %)", titre, SOURCES_PREVISION)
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


def enregistrer(figures, dossier):
    with plt.rc_context(STYLE):
        for nom, dessiner in figures.items():
            fig = dessiner()
            fig.savefig(dossier / f"{nom}.png", facecolor="white")
            plt.close(fig)


def creer(rmm, dossier=DOCS):
    r = rmm.tail(JOURS)
    enregistrer({"diagramme_phase": lambda: diagramme(r), "amplitude": lambda: amplitude(r)}, dossier)


def creer_previsions(rmm, cep, gefs, p, titre, dossier=DOCS):
    enregistrer({"prevision": lambda: diagramme_prevision(rmm, cep, gefs, titre),
                 "probabilites": lambda: probabilites(rmm, p, titre)}, dossier)


def creer_verification(rmm, t, suivi, dossier=DOCS):
    enregistrer({"scores": lambda: scores(rmm, t), "prevu_observe": lambda: prevu_observe(rmm, suivi)}, dossier)


if __name__ == "__main__":
    from calculer_rmm import lire_rmm
    creer(lire_rmm())
