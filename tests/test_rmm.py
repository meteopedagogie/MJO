import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from generer_page import construire
from telecharger_rmm import controler, lire

# Extrait réel du fichier du BoM, plus une ligne manquante fictive.
TEXTE = """ RMM values up to "real time".
 year, month, day, RMM1, RMM2, phase, amplitude.  Missing Value= 1.E36 or 999
        1978           3          17   1.E36   1.E36             999   1.E36      Missing_value
        2026          12          14  0.98096991      -2.7974615               3   2.9644718      Gottschalk10_method:_OLR_&_ACCESS_wind
        2026          12          27  0.42573336      0.55011344               6  0.69561028      Gottschalk10_method:_OLR_&_ACCESS_wind
        2026          12          28  2.28100084E-02  0.79882121               6  0.79914683      Gottschalk10_method:_OLR_&_ACCESS_wind
"""


class TestRMM(unittest.TestCase):
    def setUp(self):
        self.jours = lire(TEXTE)

    def test_lecture(self):
        self.assertEqual(len(self.jours), 3)
        self.assertEqual(self.jours[-1], (date(2026, 12, 28), 0.0228100084, 0.79882121, 6, 0.79914683))

    def test_controles(self):
        for mauvais, connue, minimum in (
            (self.jours, None, 100),
            (self.jours[::-1], None, 1),
            (self.jours[:1], date(2026, 12, 28), 1),
            ([(date(2026, 12, 1), 1.0, 1.0, 5, 9.0)], None, 1),
        ):
            with self.assertRaises(ValueError):
                controler(mauvais, connue, minimum)

    def test_page(self):
        maintenant = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        faible = construire(self.jours, maintenant)
        self.assertIn("MJO peu active", faible)
        self.assertNotIn('class="alerte"', faible)
        active = construire(self.jours[:1], maintenant)
        self.assertIn("MJO active en phase 3", active)
        self.assertIn('class="alerte"', active)


if __name__ == "__main__":
    unittest.main()
