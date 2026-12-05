"""``lib.parse.numbers``: one figure reader + writer, each caller's semantics pinned.

The helper replaced five private copies, so every case below is what one former copy
returned, named after its caller: the durations / BDPM unit / occupancy readers take a
decimal comma, the AGNP table and the Ki prose a thousands comma (AGNP also keeps a
whole figure an int), B3DB's logBB column no comma at all and ``None`` on junk.

Built with the help of Claude Code.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from lib.parse.numbers import fmt_number, fmt_range, number  # noqa: E402


class NumberTest(unittest.TestCase):
    def test_decimal_comma_durations_bdpm_units_occupancy(self):
        self.assertEqual(number("1,5"), 1.5)
        self.assertEqual(number("5.8"), 5.8)
        r = number("12")
        self.assertEqual(r, 12.0)
        self.assertIsInstance(r, float)
        with self.assertRaises(ValueError):
            number("abc")

    def test_thousands_comma_agnp_table(self):
        r = number("1,200", comma="thousands", integral=True)
        self.assertEqual(r, 1200)
        self.assertIsInstance(r, int)
        self.assertEqual(number("0.5", comma="thousands", integral=True), 0.5)
        self.assertIsInstance(number("0.5", comma="thousands", integral=True), float)

    def test_thousands_comma_ki_prose(self):
        r = number("3,900", comma="thousands")
        self.assertEqual(r, 3900.0)
        self.assertIsInstance(r, float)

    def test_no_comma_b3db_logbb(self):
        self.assertEqual(number("-1.2", comma=None, default=None), -1.2)
        self.assertIsNone(number("0,8", comma=None, default=None))
        self.assertIsNone(number(None, comma=None, default=None))
        self.assertIsNone(number("", comma=None, default=None))

    def test_raises_without_default(self):
        with self.assertRaises(TypeError):
            number(None)


class FormatTest(unittest.TestCase):
    def test_fmt_number_dose_units_occupancy(self):
        self.assertEqual(fmt_number(5.0), "5")
        self.assertEqual(fmt_number(37.5), "37.5")
        self.assertEqual(fmt_number(75), "75")

    def test_fmt_range_occupancy_bioavailability(self):
        self.assertEqual(fmt_range(76.1), "76.1")
        self.assertEqual(fmt_range(76, None), "76")
        self.assertEqual(fmt_range(60.0, 80.0), "60-80")


if __name__ == "__main__":
    unittest.main()
