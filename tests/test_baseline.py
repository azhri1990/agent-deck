"""Baseline lock: the pre-existing suite must keep passing.

Runs the root ``test_deck.py`` suite in a subprocess so a failure here is
always attributable to a regression in that suite (never to this file).
"""

import os
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class BaselineSuiteTests(unittest.TestCase):
    def test_root_suite_passes(self):
        proc = subprocess.run(
            ["python3", "-m", "unittest", "test_deck"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            proc.returncode,
            0,
            msg="baseline test_deck suite failed:\n" + proc.stdout[-4000:] + proc.stderr[-4000:],
        )


if __name__ == "__main__":
    unittest.main()