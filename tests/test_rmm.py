import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import rmm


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
        modele = rmm.ajuster(self.champs, self.jours, apprentissage)
        pcs = rmm.projeter(self.champs, self.jours, modele)
        modele["rotation"] = rmm.aligner(pcs[apprentissage], self.verite[apprentissage])
        scores = rmm.comparer(rmm.projeter(self.champs, self.jours, modele)[~apprentissage],
                              self.verite[~apprentissage])
        self.assertGreater(scores["correlation"], 0.95, scores)
        self.assertLess(scores["ecart_angulaire_moyen"], 10, scores)

    def test_moyenne_120_jours(self):
        x = np.arange(200.0)[:, None]
        y = rmm.retirer_lent(x)
        self.assertTrue(np.isnan(y[:120]).all())
        self.assertAlmostEqual(y[120, 0], 120 - np.arange(120).mean())
        self.assertAlmostEqual(y[-1, 0], 199 - np.arange(79, 199).mean())


if __name__ == "__main__":
    unittest.main()
