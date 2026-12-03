import contextlib, datetime as dt, io, json, os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import odds_fetch as o

FIX = os.path.join(os.path.dirname(__file__), "fixtures")
NOW = dt.datetime(2026, 12, 3, 3, 0, tzinfo=dt.timezone.utc)


class FakeResp:
    """Recorded Odds API response (real body captured by Bet Scout on Dec 2, trimmed)."""
    def __init__(self, body, hdr):
        self.body, self.headers = body, hdr
    def read(self):
        return self.body
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


def run(argv, opener=None):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = o.main(argv, now=NOW, opener=opener or (lambda req: (_ for _ in ()).throw(AssertionError("network"))))
    return code, buf.getvalue()


class OddsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.body = open(os.path.join(FIX, "nba_sample.json"), "rb").read()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_math(self):
        self.assertAlmostEqual(o.implied(-110), 0.5238, 3)
        self.assertAlmostEqual(o.implied(150), 0.4, 6)
        self.assertAlmostEqual(sum(o.no_vig([-110, -110])), 1.0)
        self.assertEqual(o.credit_cost(["h2h", "spreads", "totals"], bookmakers=["a"] * 10), 3)
        self.assertEqual(o.credit_cost(["h2h"], bookmakers=["a"] * 11), 2)

    def test_fresh_cache_costs_nothing(self):
        shutil.copy(os.path.join(FIX, "nba_sample.json"), os.path.join(self.tmp, "basketball_nba_odds_20261203T021156Z.json"))
        code, out = run(["--sports", "basketball_nba", "--cache-dir", self.tmp])
        self.assertEqual(code, 0)
        self.assertIn("0 credits", out)
        self.assertIn("pinnacle no-vig", out)

    def test_fetch_writes_cache_and_hides_key(self):
        os.environ["ODDS_API_KEY"] = "SECRET123"
        seen = {}
        def opener(req):
            seen["url"] = req.full_url
            return FakeResp(self.body, {"x-requests-remaining": "470", "x-requests-used": "30", "x-requests-last": "3"})
        code, out = run(["--sports", "basketball_nba", "--cache-dir", self.tmp], opener)
        self.assertEqual(code, 0)
        self.assertIn("bookmakers=", seen["url"]); self.assertNotIn("regions=", seen["url"])
        self.assertNotIn("SECRET123", out)
        self.assertTrue(any(f.endswith(".json") for f in os.listdir(self.tmp)))
        self.assertNotIn("SECRET123", "".join(open(os.path.join(self.tmp, f)).read() for f in os.listdir(self.tmp) if f.endswith(".txt")))

    def test_credit_cap_skips(self):
        os.environ["ODDS_API_KEY"] = "x"
        code, out = run(["--sports", "basketball_nba,americanfootball_nfl", "--cache-dir", self.tmp, "--cap", "2"])
        self.assertIn("skipped, would cost 3 credits", out)
        self.assertEqual(code, 10)

    def test_no_key(self):
        os.environ.pop("ODDS_API_KEY", None)
        with contextlib.redirect_stderr(io.StringIO()):
            code, _ = run(["--sports", "basketball_nba", "--cache-dir", self.tmp])
        self.assertEqual(code, 3)

    def test_best_price_is_highest_payout(self):
        ev = [{"away_team": "A", "home_team": "B", "commence_time": "2026-12-03T04:00:00Z", "bookmakers": [
            {"key": "pinnacle", "markets": [{"key": "h2h", "outcomes": [{"name": "A", "price": 120}, {"name": "B", "price": -140}]}]},
            {"key": "fanduel", "markets": [{"key": "h2h", "outcomes": [{"name": "A", "price": 130}, {"name": "B", "price": -150}]}]}]}]
        rows = {r["outcome"]: r for r in o.board(ev)}
        self.assertEqual((rows["A"]["best"], rows["A"]["best_book"]), (130, "fanduel"))
        self.assertEqual((rows["B"]["best"], rows["B"]["best_book"]), (-140, "pinnacle"))
        self.assertGreater(rows["A"]["edge_vs_fair_pts"], 0)


if __name__ == "__main__":
    unittest.main()
