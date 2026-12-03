import contextlib, csv, io, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import bet_ledger as b

PRED_HDR = "date_suggested,contract,conid,side,expiry,price_at_suggestion,fair_prob,edge_pts,suggested_stake_usd,settlement_source,taken,stake_usd,fill_price,outcome,pnl_usd,notes\n"
PICK_HDR = "date,sport,event,bet,odds,stake,est_prob,implied_prob,result,pl,closing_odds\n"


def write(path, text):
    open(path, "w").write(text); return path


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = b.main(argv)
    return code, buf.getvalue()


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.pred = write(os.path.join(self.d, "p.csv"), PRED_HDR +
            "2026-12-02,F&G Fear,,YES,2026-12-04,0.71,0.77,6,10,CNN,yes,25,0.71,,,\n"
            "2026-12-02,Rain KSAN,,NO,2026-12-04,0.35,0.65,30,5,KSAN,yes,5,0.35,won,9.29,\n"
            "2026-12-01,CPI idea,1,YES,2027-01-13,0.08,0.27,19,10,BLS,,,,,,\n"
            "2026-12-02,Payrolls >50k,,YES,2026-12-04,0.74,0.83,9,5,BLS,yes,5,0.74,lost,-5,\n")
        self.picks = write(os.path.join(self.d, "k.csv"), PICK_HDR +
            "2026-12-05,NBA,A @ B,A ML,+120,10,0.5,0.45,lost,-10,\n"
            "2026-12-08,NBA,C @ D,C ML,+120,10,0.5,0.45,won,12,\n")

    def test_pnl_math(self):
        self.assertEqual(b.contract_pnl(25, 0.71, True), 10.21)
        self.assertEqual(b.contract_pnl(5, 0.35, False), -5)
        self.assertEqual(b.american_pnl(10, "+150", True), 15.0)
        self.assertEqual(b.american_pnl(10, "-200", True), 5.0)

    def test_open_bets(self):
        code, out = run(["open", "--predictions", self.pred, "--date", "2026-12-04"])
        self.assertEqual(code, 0)
        self.assertIn("F&G Fear", out); self.assertNotIn("Rain KSAN", out); self.assertNotIn("CPI idea", out)
        self.assertIn("due-today", out); self.assertIn("$25.00", out)

    def test_open_none_exits_10(self):
        p = write(os.path.join(self.d, "e.csv"), PRED_HDR)
        self.assertEqual(run(["open", "--predictions", p])[0], 10)

    def test_weekly_combined(self):
        code, out = run(["weekly", "--predictions", self.pred, "--picks", self.picks, "--date", "2026-12-03", "--limit", "50", "--json"])
        self.assertEqual(code, 0)
        self.assertIn('"net_pnl": -5.71', out)  # +9.29 -5 (USD) -10 (CAD); Dec 8 pick is next week

    def test_weekly_limit_hit(self):
        code, out = run(["weekly", "--predictions", self.pred, "--picks", self.picks, "--date", "2026-12-03", "--limit", "5"])
        self.assertEqual(code, 20); self.assertIn("HIT", out)

    def test_weekly_fx(self):
        code, out = run(["weekly", "--predictions", self.pred, "--picks", self.picks, "--date", "2026-12-03", "--usdcad", "1.4", "--json"])
        self.assertIn('"net_pnl": -3.99', out)  # (9.29-5)*1.4 - 10 = -3.994

    def test_lint_finds_duplicate(self):
        p = write(os.path.join(self.d, "dup.csv"), PRED_HDR +
            "2026-12-02,US Nov payrolls Above 50000,,YES,2026-12-04,0.74,0.83,9,5,BLS,yes,5,0.74,,,a\n"
            "2026-12-02,US Nov nonfarm payrolls Above 50000,,YES,2026-12-04,0.74,0.83,9,5,BLS,yes,5,0.74,,,b\n")
        code, out = run(["lint", "--predictions", p])
        self.assertEqual(code, 30); self.assertIn("duplicate", out)


if __name__ == "__main__":
    unittest.main()
