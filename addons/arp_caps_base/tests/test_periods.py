from datetime import date

from odoo.tests import TransactionCase, tagged

from odoo.addons.arp_caps_base.models import periods


@tagged("post_install", "-at_install")
class TestPeriods(TransactionCase):

    def test_codes_follow_dhis2_format(self):
        self.assertEqual(periods.get_period("mensuelle", 2025, 3).code, "202503")
        self.assertEqual(periods.get_period("trimestrielle", 2025, 1).code, "2025Q1")
        self.assertEqual(periods.get_period("semestrielle", 2025, 2).code, "2025S2")
        self.assertEqual(periods.get_period("annuelle", 2025, 1).code, "2025")

    def test_bounds_and_labels(self):
        q4 = periods.get_period("trimestrielle", 2024, 4)
        self.assertEqual((q4.date_start, q4.date_end), (date(2024, 10, 1), date(2024, 12, 31)))
        self.assertEqual(q4.label, "T4 2024")
        feb = periods.get_period("mensuelle", 2024, 2)
        self.assertEqual(feb.date_end, date(2024, 2, 29), "2024 est bissextile")
        self.assertEqual(feb.label, "Février 2024")

    def test_period_count(self):
        self.assertEqual([len(periods.periods_of_year(f, 2025)) for f, _ in periods.FREQUENCIES], [12, 4, 2, 1])
        with self.assertRaises(ValueError):
            periods.get_period("trimestrielle", 2025, 5)
