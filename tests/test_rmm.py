import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import calibrer
import etat
import graphiques
import pandas as pd
import prevoir
import publiees
import regimes
import rmm
import statistique
import verifier
from calculer_rmm import DECIMALES, calculer, charger_modele, lire_bande, lire_rmm, series_observees
from generer_page import construire, ecrire_readme


class TestRMM(unittest.TestCase):
    """Signal de synthèse : onde vers l'est de 45 jours, cycle saisonnier, dérive lente et bruit."""

    @classmethod
    def setUpClass(cls):
        hasard = np.random.default_rng(0)
        n, lon = 365 * 12, np.radians(np.arange(0, 360, 10))
        t = np.arange(n)
        amplitude = 1.2 + 0.8 * np.sin(2 * np.pi * t / 400)
        angle = 2 * np.pi * t / 45
        cls.verite = np.c_[amplitude * np.cos(angle), amplitude * np.sin(angle)]
        cls.jours = t % 365.25 + 1
        cls.champs = {}
        for c, gain, dephasage in (("olr", 15, 0), ("u850", 2, 1.5), ("u200", 5, -1.5)):
            onde = amplitude[:, None] * np.cos(lon - angle[:, None] + dephasage)
            saison = 3 * np.cos(2 * np.pi * t / 365.25)[:, None] * np.cos(2 * lon)
            lent = 1.5 * np.sin(2 * np.pi * t / 1500)[:, None] * np.cos(lon)
            cls.champs[c] = 200 + gain * (onde + saison + lent + hasard.normal(0, 1, (n, len(lon))))

    def test_retrouve_le_signal(self):
        apprentissage = np.arange(len(self.jours)) < 365 * 8
        modele = rmm.apprendre_eof(self.champs, self.jours, apprentissage)
        modele["coefficients"] = rmm.apprendre_coefficients(self.champs, self.jours, self.verite, apprentissage, modele)
        r = rmm.calculer(self.champs, self.jours, modele)
        scores = rmm.comparer(r[~apprentissage], self.verite[~apprentissage])
        self.assertGreater(scores["correlation"], 0.95, scores)
        self.assertLess(scores["ecart_angulaire"], 10, scores)

    def test_moyenne_120_jours(self):
        x = np.arange(200.0)[:, None]
        y = rmm.retirer_lent(x)
        self.assertTrue(np.isnan(y[:120]).all())
        self.assertAlmostEqual(y[120, 0], 120 - np.arange(120).mean())
        self.assertAlmostEqual(y[-1, 0], 199 - np.arange(79, 199).mean())

    def test_phases_du_bom(self):
        # Couples RMM1, RMM2 et phases publiés par le BoM.
        x = np.array([(-0.905, -0.914), (0.791, -2.825), (1.128, -0.967), (0.568, 0.298), (0.023, 0.799), (-0.102, 2.723)])
        self.assertEqual(list(rmm.phases(x)), [2, 3, 4, 5, 6, 7])

    def test_calcul_reproduit_l_archive(self):
        # Les bandes enregistrées redonnent le RMM validé contre le BoM (novembre 2026).
        r = calculer({c: lire_bande(c) for c in DECIMALES}, charger_modele())["2026-11-14":"2026-11-20"]
        attendu = lire_rmm().loc[r.index]
        self.assertLess(np.abs(r[["rmm1", "rmm2"]] - attendu[["rmm1", "rmm2"]]).to_numpy().max(), 0.05)

    def test_page(self):
        jours = [(date(2026, 12, 14), 0.8, -2.8, 3, 2.9, 0), (date(2026, 12, 24), 0.4, 0.1, 5, 0.4, 1)]
        faible = construire(jours, datetime(2026, 12, 25, tzinfo=timezone.utc))
        self.assertIn("MJO peu active", faible)
        self.assertNotIn('class="alerte"', faible)
        active = construire(jours[:1], datetime(2026, 12, 30, tzinfo=timezone.utc))
        self.assertIn("MJO active en phase 3", active)
        self.assertIn('class="alerte"', active)

    def test_cas_limites(self):
        self.assertEqual([etat.signal(a) for a in (0.89, 0.95, 1.05, 1.2)], ["faible", "limite", "limite", "active"])
        c = lambda degres: (np.cos(np.radians(degres)), np.sin(np.radians(degres)))
        self.assertEqual(etat.phases_voisines(*c(271), 3), (2, 3))
        self.assertEqual(etat.phases_voisines(*c(269), 2), (2, 3))
        self.assertEqual(etat.phases_voisines(*c(181), 1), (8, 1))
        self.assertEqual(etat.phases_voisines(*c(179), 8), (8, 1))
        self.assertEqual(etat.phases_voisines(*c(290), 3), (3,))

    def test_graphiques(self):
        with tempfile.TemporaryDirectory() as dossier:
            graphiques.creer(lire_rmm(), Path(dossier))
            self.assertEqual(len(list(Path(dossier).glob("*.png"))), 2)

    def test_prevision_parfaite(self):
        # Une « prévision » égale aux observations doit redonner exactement le RMM observé.
        modele, series = charger_modele(), series_observees({c: lire_bande(c) for c in DECIMALES})
        run = pd.Timestamp("2026-12-01")
        x = np.stack([series[c][run:].iloc[:15].to_numpy() for c in rmm.CHAMPS], axis=1)[None]
        r = prevoir.convertir(x, run, series, modele, np.zeros((15, 3, 144)))[0]
        attendu = calculer({c: lire_bande(c) for c in DECIMALES}, modele)[["rmm1", "rmm2"]][run:].iloc[:15]
        self.assertLess(np.abs(r - attendu.to_numpy()).max(), 1e-3)

    def test_combinaison(self):
        observe, p = lire_rmm(), calibrer.charger()
        run = observe.index[-1] + pd.Timedelta(days=1)
        cep, gefs = (run, np.full((5, 15, 2), (0.1, -2.5))), (run, np.full((3, 35, 2), (0.1, -2.5)))
        t = prevoir.combiner(cep, gefs, observe, p)
        self.assertEqual(len(t), 21)
        self.assertTrue(np.allclose(t[list(range(9))].sum(axis=1), 1))
        self.assertEqual(int(t[list(range(9))].iloc[2].idxmax()), 3)
        with tempfile.TemporaryDirectory() as dossier:
            graphiques.creer_previsions(observe, cep, gefs, t, etat.titre_prevision([0.7, 0.5, 0.3]), Path(dossier))
            self.assertEqual(len(list(Path(dossier).glob("*.png"))), 3)
        self.assertEqual(list(graphiques.arrondir(np.array([10.6, 10.6, 10.6]))), [11, 11, 10])

        # Avec le CEPMMT à 46 jours, parti deux jours plus tôt : quatre semaines
        cep46 = (run - pd.Timedelta(days=2), np.full((4, 35, 2), (0.1, -2.5)))
        t = prevoir.combiner(cep, gefs, observe, p, cep46)
        self.assertEqual(len(t), 28)
        self.assertTrue(np.allclose(t[list(range(9))].sum(axis=1), 1))
        self.assertEqual(int(t[list(range(1, 9))].iloc[20].idxmax()), 3)
        with tempfile.TemporaryDirectory() as dossier:
            graphiques.creer_previsions(observe, cep, gefs, t, "Essai", Path(dossier), cep46)
            self.assertEqual(len(list(Path(dossier).glob("*.png"))), 3)

    def test_calibration_retrouve_des_facteurs_connus(self):
        hasard, n = np.random.default_rng(1), 400
        vrai = hasard.normal(size=(n, calibrer.HORIZON + 1, 2))
        e = {"obs": vrai + hasard.normal(0, 0.1, vrai.shape), "cep": vrai / 0.9, "gefs": vrai * 2, "stat": 0 * vrai,
             "var_cep": np.ones(vrai.shape[:2]), "var_gefs": np.ones(vrai.shape[:2]), "poids": np.ones(n)}
        p = calibrer.ajuster(e, np.ones(vrai.shape[:2], bool))
        self.assertAlmostEqual(p["a_cep"][5], 0.9, 2)
        self.assertAlmostEqual(p["a_gefs"][20], 0.5, 2)
        self.assertAlmostEqual(p["sigma"][20], 0.1, 2)

    def test_modele_statistique(self):
        observe = lire_rmm()
        r = statistique.prevoir(observe, pd.Timestamp("2026-12-10"), statistique.apprendre(observe))
        self.assertLess(np.hypot(*(r[0] - observe.loc["2026-12-11", ["rmm1", "rmm2"]].to_numpy(float))), 0.6)
        self.assertLess(np.hypot(*r[34]), 1)

    def test_verification(self):
        observe = lire_rmm()
        suivi = verifier.comparer_archive(observe)
        l = suivi.iloc[0]
        attendu = np.hypot(l["rmm1"] - observe.loc[l["jour"], "rmm1"], l["rmm2"] - observe.loc[l["jour"], "rmm2"])
        self.assertAlmostEqual(l["erreur"], attendu)
        self.assertTrue((suivi["jour"] - suivi["run"]).dt.days.eq(suivi["echeance"]).all())
        self.assertIn(5, set(verifier.bilan(suivi)["echeance"]))

    def test_notes_de_la_prevision_publiee(self):
        observe, ancien = lire_rmm(), publiees.FICHIER
        jours = observe.index[-10:]
        o = observe.loc[jours, ["rmm1", "rmm2"]].to_numpy(float)
        parfaite = pd.DataFrame(np.eye(9)[np.where(np.hypot(*o.T) >= 1, rmm.phases(o), 0)], index=jours)
        parfaite.insert(0, "rmm2", o[:, 1]), parfaite.insert(0, "rmm1", o[:, 0])
        with tempfile.TemporaryDirectory() as d:
            try:
                publiees.FICHIER = Path(d) / "p.csv"
                publiees.archiver(parfaite, jours[0])
                publiees.archiver(parfaite, jours[0])  # même jour : remplacé, pas ajouté
                self.assertEqual(len(publiees.lire()), 10)
                b = publiees.bilan(publiees.noter(observe))
            finally:
                publiees.FICHIER = ancien
        self.assertEqual(list(b["semaine"]), [1, 2])
        self.assertEqual(b["note"].max(), 0)
        self.assertGreater(b["climatologie"].min(), 0.3)

    def test_regimes(self):
        # La carte type de chaque régime doit être classée dans ce régime.
        m = regimes.charger_modele()
        cartes = (m["centres"] @ m["eof"] + m["moyenne"]).reshape(4, 25, 53) / regimes.poids()
        numero, accord = regimes.classer(cartes, m)
        self.assertEqual(list(numero), [0, 1, 2, 3])
        self.assertGreater(accord.min(), 0.99)
        with np.load(regimes.CARTE) as f:
            dernier, _ = regimes.classer(f["anomalie"][None].astype(float), m)
            jour = pd.Timestamp(f["date"].item())
        archive = regimes.lire_regimes()["regime"]
        if jour in archive.index:
            self.assertEqual(int(dernier[0]), int(archive[jour]))

    def test_readme(self):
        s = {"page": "https://exemple/", "genere_le": "2026-12-30T10:23Z", "prevision": None, "regime_europe": None,
             "observation": {"date": "2026-12-29", "titre": "MJO peu active", "amplitude": 0.71}}
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "README.md"
            f.write_text("Début\n<!-- situation -->\nancien\n<!-- /situation -->\nFin\n", encoding="utf-8")
            for _ in range(2):  # relancer ne duplique rien
                ecrire_readme(s, f)
            texte = f.read_text(encoding="utf-8")
        self.assertNotIn("ancien", texte)
        self.assertEqual(texte.count("MJO peu active, amplitude 0,71"), 1)
        self.assertTrue(texte.startswith("Début") and texte.endswith("Fin\n"))


if __name__ == "__main__":
    unittest.main()
