"""python -m unittest test_me_sizing   (from scripts/)"""
import contextlib
import io
import json
import sys
import unittest
from unittest import mock

import me_sizing as m


def run(line):
    out = io.StringIO()
    with mock.patch.object(sys, "argv", ["me_sizing.py", *line.split()]), contextlib.redirect_stdout(out):
        m.main()
    return json.loads(out.getvalue())["values"]


class Bearing(unittest.TestCase):
    BASE = "bearing --Fr 2500 --rpm 1800 --hours 20000 "

    def test_axial_load_needs_both_factors(self):
        for extra in ("--Fa 5000", "--Fa 5000 --X 0.56", "--Fa 5000 --Y 1.6"):
            with self.subTest(extra), self.assertRaisesRegex(SystemExit, "--X and --Y"):
                run(self.BASE + extra)

    def test_equivalent_load(self):
        for extra, P in (("", 2500), ("--Fa 5000 --X 0.56 --Y 1.6", 9400),
                         ("--Fa 100 --X 1 --Y 0", 2500), ("--Fa 5000 --P 7000", 7000)):
            with self.subTest(extra):
                self.assertAlmostEqual(run(self.BASE + extra)["P_equiv_N"], P)


class Shaft(unittest.TestCase):
    BASE = "shaft --Ma 70000 --Tm 120000 --Kf 1.7 --Kfs 1.5 "

    def test_surface_factor_matches_shigley_11(self):
        # Problem 6-25: AISI 1040 CD, Sut = 590 MPa, machined -> ka = 0.76
        self.assertAlmostEqual(m.marin_Se(590, 25, "machined", 0.5)[1]["ka"], 0.76, places=2)
        # Other finishes at 590 MPa, from the same table 6-2
        for finish, ka in (("ground", 0.900), ("hot-rolled", 0.610), ("forged", 0.436)):
            with self.subTest(finish):
                self.assertAlmostEqual(m.marin_Se(590, 25, finish, 0.5)[1]["ka"], ka, places=3)

    def test_non_ferrous_fatigue_strength(self):
        al = self.BASE + "--Sut 310 --Sy 276 "
        steel_rule, given = run(al), run(al + "--Se-prime 97")
        self.assertEqual(steel_rule["marin"]["Se_prime"], 155)
        self.assertEqual(given["marin"]["Se_prime"], 97)
        self.assertGreater(given["d_required_mm"], 1.1 * steel_rule["d_required_mm"])


if __name__ == "__main__":
    unittest.main()
