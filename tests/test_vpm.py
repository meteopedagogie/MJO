import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from generer_page import construire
from telecharger_vpm import controler, lire, phase_mjo

# Extrait réel du fichier de la NOAA, plus une ligne manquante fictive.
TEXTE = """2026 11 30  0    1.01625    -0.99343     1.42115
2026 12  1  0  -999.000    -999.000     999.000
2026 12 11  0   -0.66549    -2.03443     2.14051
2026 11 22  0   -0.27416    -0.64918     0.70470
"""


class TestVPM(unittest.TestCase):
    def setUp(self):
        self.jours = lire(TEXTE)

    def test_lecture(self):
        self.assertEqual(len(self.jours), 3)
        self.assertEqual(self.jours[0], (date(2026, 11, 30), -1.01625, -0.99343, 1, 1.42115))

    def test_phases_du_bom(self):
        # Couples RMM1, RMM2 et phases publiés par le BoM.
        for x, y, phase in ((-0.905, -0.914, 2), (0.791, -2.825, 3), (1.128, -0.967, 4),
                            (0.568, 0.298, 5), (0.023, 0.799, 6), (-0.102, 2.723, 7)):
            self.assertEqual(phase_mjo(x, y), phase)

    def test_controles(self):
        for mauvais, connue, minimum in (
            (self.jours, None, 100),
            (self.jours, None, 1),
            (self.jours[:1], date(2026, 12, 28), 1),
            ([(date(2026, 12, 1), 1.0, 1.0, 5, 9.0)], None, 1),
        ):
            with self.assertRaises(ValueError):
                controler(mauvais, connue, minimum)

    def test_page(self):
        faible = construire(self.jours, datetime(2026, 11, 24, tzinfo=timezone.utc))
        self.assertIn("MJO peu active", faible)
        self.assertNotIn("Dernière donnée disponible", faible)
        active = construire(self.jours[:2], datetime(2026, 12, 30, tzinfo=timezone.utc))
        self.assertIn("MJO active en phase 3", active)
        self.assertIn("Dernière donnée disponible", active)


if __name__ == "__main__":
    unittest.main()
