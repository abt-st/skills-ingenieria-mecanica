"""python -m unittest test_stackup   (from scripts/)"""
import os
import tempfile
import unittest

import stackup


def load(*rows):
    with tempfile.TemporaryDirectory() as t:
        path = os.path.join(t, "chain.csv")
        with open(path, "w") as f:
            f.write("\n".join(("name,nominal,plus,minus,direction,dist", *rows)))
        return stackup.load(path)


class Stackup(unittest.TestCase):
    HOLE = "hole H7,25,0.021,0,1,uniform"

    def test_negative_deviation_is_rejected(self):
        for row in ("shaft f7,25,-0.020,-0.041,-1,uniform", "shaft,25,0.1,-0.1,-1,uniform"):
            with self.subTest(row), self.assertRaisesRegex(SystemExit, "shift the nominal"):
                load(self.HOLE, row)

    def test_h7_f7_fit_with_shifted_nominal(self):
        res, _ = stackup.analyse(load(self.HOLE, "shaft f7,24.980,0,0.021,-1,uniform"), 0, None)
        self.assertAlmostEqual(res["worst_case"]["min"], 0.020)
        self.assertAlmostEqual(res["worst_case"]["max"], 0.062)
        self.assertEqual(res["spec"]["mc_reject_rate"], 0)

    def test_distribution_name(self):
        with self.assertRaisesRegex(SystemExit, "unknown dist 'uniforme'"):
            load("a,10,0.1,0.1,1,uniforme")
        res, _ = stackup.analyse(load("a,10,0.1,0.1,1,Uniform"), None, None)
        self.assertAlmostEqual(res["monte_carlo"]["std"], 0.1 / 3 ** 0.5, places=3)
        self.assertEqual(load("a,10,0.1,0.1,1,")[0]["dist"], "normal")


if __name__ == "__main__":
    unittest.main()
