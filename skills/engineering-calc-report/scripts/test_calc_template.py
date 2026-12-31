"""python -m unittest test_calc_template   (from scripts/)"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


class Report(unittest.TestCase):
    def test_mm4_is_written_as_utf8(self):
        with open(os.path.join(HERE, "calc_template.py"), encoding="utf-8") as f:
            src = f.read()
        marker = "\ncheck("  # add one more step before the checks, as a user would
        self.assertIn(marker, src)
        src = src.replace(marker, '\nstep("I", r"I = \\pi d^4 / 64", 3.14159 * d ** 4 / 64, "", "mm**4")' + marker, 1)
        with tempfile.TemporaryDirectory() as t:
            # PYTHONUTF8=0: use the Windows code page, which has no superscript 4
            r = subprocess.run([sys.executable, "-c", src], cwd=t, capture_output=True, text=True,
                               env={**os.environ, "PYTHONUTF8": "0"})
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(os.path.join(t, "calc_steps.md"), encoding="utf-8") as f:
                self.assertIn("201.1 mm⁴", f.read())


if __name__ == "__main__":
    unittest.main()
