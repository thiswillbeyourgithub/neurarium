"""``lib.parse.durations.PEAK_RE``: which lines the Tmax pass offers as naming a peak.

Missed wordings once kept real time-to-peak lines out of the worklist: "Maximum plasma
level ... about 2 hours" (lormetazepam, Europe PMC) and "maximal venous blood drug
concentration ... 1-2 hr" (alimemazine in children, PMID 2255680). A dose or an effect
called "maximum" is not a peak and must stay out.

Built with the help of Claude Code.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from lib.parse.durations import PEAK_RE  # noqa: E402

PEAKS = [
    "Maximum plasma level of active ingredient and total radioactivity were observed about 2 hours",
    "Median maximal venous blood drug concentration was reached 1-2 hr after dosing.",
    "maximal plasma concentration occurred at 3 h",
    "maximum plasma levels were reached within 1 h",
    "the maximum concentration was observed at 2 h",
    "the peak level was seen at 4 hours",
    "peak levels occur 1 to 2 hours after ingestion",
    "peak blood levels at 2 h",
    # French (BDPM RCPs, held papers)
    "La concentration maximale est atteinte en 2 heures.",
    "le pic plasmatique est observé après 1 heure",
    "le taux plasmatique maximal est atteint en 3 heures",
    "les taux sériques maximaux sont obtenus en 2 h",
    "Tmax 1.5 h",
]

NOT_PEAKS = [
    "The maximum dose is 40 mg per day.",
    "maximum daily dose 300 mg",
    "the maximal effect appeared after 2 hours",
    "maximum recommended dosage of 20 mg",
    "La dose maximale est de 40 mg.",
    "onset of action within 30 minutes",
    "the level of sedation was maximal at 2 hours",
]


class PeakReTest(unittest.TestCase):

    def test_peak_wordings_are_offered(self):
        for line in PEAKS:
            with self.subTest(line=line):
                self.assertIsNotNone(PEAK_RE.search(line))

    def test_near_misses_stay_out(self):
        for line in NOT_PEAKS:
            with self.subTest(line=line):
                self.assertIsNone(PEAK_RE.search(line))


if __name__ == "__main__":
    unittest.main()
