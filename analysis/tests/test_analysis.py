import unittest

from urbanscan_analysis import budget, link, mass, optics, orbit, power


class OpticsTests(unittest.TestCase):
    def test_design_values(self):
        report = optics.optics_report()
        self.assertAlmostEqual(report.gsd_m, 2.5, delta=0.01)
        self.assertAlmostEqual(report.swath_km, 18.18, delta=0.05)
        self.assertEqual(report.pixels, 7273)
        self.assertLess(report.diffraction_gsd_m, 2.5)
        self.assertAlmostEqual(report.required_focal_length_m, 1.1, delta=0.01)
        self.assertTrue(report.gsd_ok)
        self.assertTrue(report.swath_ok)
        self.assertTrue(report.diffraction_ok)


class OrbitTests(unittest.TestCase):
    def test_period_and_sso(self):
        self.assertAlmostEqual(orbit.orbital_period_s(500_000.0) / 60.0, 94.6, delta=0.2)
        self.assertAlmostEqual(orbit.orbital_velocity_m_s(500_000.0) / 1000.0, 7.61, delta=0.02)
        self.assertAlmostEqual(orbit.sso_inclination_deg(500_000.0), 97.4, delta=0.2)

    def test_revisit_returns_passes(self):
        report = orbit.revisit_stats("Самара", 53.2, 50.1, days=3.0, step_s=60.0)
        self.assertGreater(report.passes, 0)
        self.assertIsNotNone(report.mean_days)
        self.assertGreater(report.access_radius_km, 9.0)


class LinkTests(unittest.TestCase):
    def test_margin_and_volume(self):
        report = link.link_report()
        self.assertGreater(report.margin_db, 3.0)
        self.assertAlmostEqual(report.pass_volume_gb, 4.5, delta=0.1)


class BudgetAndPowerTests(unittest.TestCase):
    def test_power_balance(self):
        report = power.power_report()
        self.assertGreater(report.net_energy_wh, 0.0)
        self.assertLess(report.depth_of_discharge_pct, 40.0)
        self.assertTrue(report.ok)

    def test_mass_limit(self):
        report = mass.mass_report()
        self.assertLessEqual(report.total_kg, 14.0)
        self.assertTrue(report.ok)

    def test_budget_total(self):
        report = budget.budget_report()
        self.assertEqual(report.total_rub, 1_130_000)
        self.assertTrue(report.ok)


if __name__ == "__main__":
    unittest.main()
