"""python -m unittest test_me_sizing   (from scripts/)"""
import contextlib
import io
import json
import sys
import unittest
from unittest import mock

import me_sizing as m


def report(line):
    out = io.StringIO()
    with mock.patch.object(sys, "argv", ["me_sizing.py", *line.split()]), contextlib.redirect_stdout(out):
        m.main()
    return json.loads(out.getvalue())


def run(line):
    return report(line)["values"]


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

    def test_required_diameter_meets_n_in_fatigue_and_yield(self):
        fatigue = self.BASE + "--Sut 690 --Sy 580 --n 1.5"
        yielding = "shaft --Tm 120000 --Sut 440 --Sy 370 --n 1.5"  # steady torque only
        for line, governs in ((fatigue, "d_fatigue_mm"), (yielding, "d_yield_mm")):
            with self.subTest(governs):
                r = report(line)
                self.assertEqual(r["values"]["d_required_mm"], r["values"][governs])
                self.assertEqual([c["status"] for c in r["checks"]], ["PASS", "PASS"])
                self.assertAlmostEqual(min(c["value"] for c in r["checks"]), 1.5)
        # by hand: d = (16 n sqrt(3) T / (pi Sy))^(1/3)
        self.assertAlmostEqual(run(yielding)["d_yield_mm"], 16.252, places=2)

    def test_chosen_diameter(self):
        # Shigley example 7-1 (d = 1.1 in, Sut = 105 kpsi, Sy = 82 kpsi) with 11th ed. ka: n_f = 1.52, n_y = 4.48
        line = ("shaft --d 27.94 --Ma 142360 --Tm 124280 --Kf 1.58 --Kfs 1.39 --Sut 723.95 --Sy 565.37 --n {}")
        nf, ny = report(line.format(1.5))["checks"]
        self.assertAlmostEqual(nf["value"], 1.52, delta=0.01)
        self.assertAlmostEqual(ny["value"], 4.48, delta=0.02)
        self.assertEqual((nf["status"], ny["status"]), ("PASS", "PASS"))
        self.assertEqual([c["status"] for c in report(line.format(2))["checks"]], ["FAIL", "PASS"])


class Gear(unittest.TestCase):
    LINE = "gear --module 3 --F 35 --T 50000 --rpm 1200 --Sy 400 --N "

    def test_tooth_count_below_table_is_rejected(self):
        with self.assertRaisesRegex(SystemExit, "starts at 12 teeth"):
            run(self.LINE + "11")
        for N, Y in ((12, 0.245), (23, 0.334), (500, 0.480)):
            with self.subTest(N=N):
                self.assertAlmostEqual(run(self.LINE + str(N))["Y"], Y)


if __name__ == "__main__":
    unittest.main()
