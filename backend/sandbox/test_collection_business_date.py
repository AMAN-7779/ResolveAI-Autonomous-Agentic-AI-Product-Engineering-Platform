import unittest

from collection_business_date import business_date


class BranchReportingTests(unittest.TestCase):
    def test_pune_after_midnight(self):
        self.assertEqual(
            business_date("2026-12-09T18:45:00+00:00", "Asia/Kolkata"), "2026-12-10"
        )

    def test_new_york_previous_evening(self):
        self.assertEqual(
            business_date("2026-12-10T02:00:00+00:00", "America/New_York"), "2026-12-09"
        )

    def test_ordinary_daytime_payment(self):
        self.assertEqual(
            business_date("2026-12-10T10:00:00+00:00", "Asia/Kolkata"), "2026-12-10"
        )
