import contextlib, io, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import change_gate as g


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = g.main(argv)
    return code, buf.getvalue()


class GateTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.f = os.path.join(self.d, "sheet.csv"); self.st = os.path.join(self.d, "state.json")
        open(self.f, "w").write("Rent,1025\nGroceries,200\n")

    def test_first_then_unchanged_then_changed(self):
        self.assertEqual(run(["hash", self.f, "--state", self.st])[0], 0)
        open(self.f, "w").write("Rent,1025  \r\nGroceries,200\n\n")  # whitespace-only edits don't count
        self.assertEqual(run(["hash", self.f, "--state", self.st])[0], 10)
        open(self.f, "w").write("Rent,1025\nGroceries,260\n")
        code, out = run(["hash", self.f, "--state", self.st])
        self.assertEqual(code, 0); self.assertIn("+Groceries,260", out); self.assertIn("-Groceries,200", out)

    def test_dry_run_does_not_save(self):
        run(["hash", self.f, "--state", self.st, "--dry-run"])
        self.assertFalse(os.path.exists(self.st))

    def test_ignore_regex(self):
        run(["hash", self.f, "--state", self.st])
        open(self.f, "a").write("Last updated 2026-12-02 9:00\n")
        self.assertEqual(run(["hash", self.f, "--state", self.st, "--ignore", "^Last updated"])[0], 10)

    def test_new_lines_mode(self):
        a = os.path.join(self.d, "shows.txt"); open(a, "w").write("12|- Gwar · Vogue - Nov 25\n13|- Trivium · UBC - Dec 8\n")
        self.assertEqual(run(["new", a, "--state", self.st, "--strip", r"^\d+\|", "--commit"])[0], 0)
        open(a, "w").write("- gwar · vogue - nov 25\n- Kings of Leon · Rogers - Sep 14\n")
        code, out = run(["new", a, "--state", self.st, "--commit"])
        self.assertEqual(code, 0); self.assertEqual(out.strip(), "- Kings of Leon · Rogers - Sep 14")
        self.assertEqual(run(["new", a, "--state", self.st])[0], 10)

    def test_slots_are_independent(self):
        run(["hash", self.f, "--state", self.st, "--name", "a"])
        self.assertEqual(run(["hash", self.f, "--state", self.st, "--name", "b"])[0], 0)
        self.assertEqual(run(["hash", self.f, "--state", self.st, "--name", "a"])[0], 10)


if __name__ == "__main__":
    unittest.main()
