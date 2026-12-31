"""python -m unittest test_fea   (from scripts/). Needs gmsh, scikit-fem and matplotlib."""
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest

import gmsh

FEA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fea.py")
HOLE = "(x[0]-100)**2 + (x[1]-25)**2 < 15**2"


class PlateWithHole(unittest.TestCase):
    """200 x 50 x 10 plate, D10 hole, 10 kN tension: net stress 25 MPa, Kt = 2 + (1 - d/w)^3."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        gmsh.initialize()
        gmsh.option.setNumber("General.Terminal", 0)
        occ = gmsh.model.occ
        occ.cut([(3, occ.addBox(0, 0, 0, 200, 50, 10))], [(3, occ.addCylinder(100, 25, -1, 0, 0, 12, 5))])
        occ.synchronize()
        gmsh.write(os.path.join(self.dir, "plate.step"))
        gmsh.finalize()

    def fea(self, exclude):
        return subprocess.run(
            [sys.executable, FEA, "plate.step", "--E", "205000", "--nu", "0.29", "--fix", "x[0] < 1e-3",
             "--load", "x[0] > 199.999", "--force", "10000,0,0", "--size", "6", "--exclude", exclude],
            cwd=self.dir, capture_output=True, text=True)

    def test_peak_is_reported_and_exclusion_is_separate(self):
        r = self.fea(HOLE)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.dir, "fea.json")) as f:
            s = json.load(f)["static"]
        peak = 25 * (2 + 0.8 ** 3)
        self.assertAlmostEqual(s["max_von_mises_MPa"], peak, delta=0.1 * peak)
        self.assertLess(math.dist(s["max_vm_element_centroid"][:2], (100, 25)), 7)
        out = s["outside_exclude"]
        self.assertLess(out["max_von_mises_MPa"], 0.8 * peak)
        self.assertGreater(math.dist(out["max_vm_element_centroid"][:2], (100, 25)), 15)

    def test_exclusion_must_match_some_elements_but_not_all(self):
        for expr in ("x[0] > 500", "x[0] > -1"):
            with self.subTest(expr):
                r = self.fea(expr)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("--exclude", r.stderr)


class Arguments(unittest.TestCase):
    def test_incomplete_load_case_is_rejected(self):
        for extra, text in ((["--load", "x[0] > 1"], "must be given together"),
                            (["--force", "0,0,-1", "--modes", "3"], "must be given together"),
                            ([], "nothing to solve")):
            with self.subTest(extra):
                r = subprocess.run([sys.executable, FEA, "part.step", "--E", "205000", "--fix", "x[0] < 1", *extra],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 2)
                self.assertIn(text, r.stderr)


if __name__ == "__main__":
    unittest.main()
