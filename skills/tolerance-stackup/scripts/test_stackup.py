"""python -m unittest test_stackup   (from scripts/)"""
import os
import tempfile
import unittest

import stackup


def load_bytes(data):
    with tempfile.TemporaryDirectory() as t:
        path = os.path.join(t, "chain.csv")
        with open(path, "wb") as f:
            f.write(data)
        return stackup.load(path)


def load(*rows):
    return load_bytes("\n".join(("name,nominal,plus,minus,direction,dist", *rows)).encode())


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

    def test_excel_formats(self):
        comma = "name,nominal,plus,minus,direction,dist,cpk\r\nTamaño,10.5,0.1,0.2,-1,normal,1.33\r\n"
        semicolon = "name;nominal;plus;minus;direction;dist;cpk\r\nTamaño;10,5;0,1;0,2;-1;normal;1,33\r\n"
        want = [dict(name="Tamaño", nominal=10.5, plus=0.1, minus=0.2, direction=-1, dist="normal", cpk=1.33)]
        for text in (comma, semicolon):
            for encoding in ("utf-8", "utf-8-sig", "cp1252"):
                with self.subTest(text[4], encoding=encoding):
                    self.assertEqual(load_bytes(text.encode(encoding)), want)

    def test_distribution_name(self):
        with self.assertRaisesRegex(SystemExit, "unknown dist 'uniforme'"):
            load("a,10,0.1,0.1,1,uniforme")
        res, _ = stackup.analyse(load("a,10,0.1,0.1,1,Uniform"), None, None)
        self.assertAlmostEqual(res["monte_carlo"]["std"], 0.1 / 3 ** 0.5, places=3)
        self.assertEqual(load("a,10,0.1,0.1,1,")[0]["dist"], "normal")


if __name__ == "__main__":
    unittest.main()
