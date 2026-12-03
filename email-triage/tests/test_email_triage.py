import contextlib, io, json, os, sys, tempfile, unittest
HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
import email_triage as e

SENDERS = {"promo": ["store-news@amazon.ca", "*-space@quora.com"], "scam": ["ledger@secureliveupdates.com"],
           "promoAlways": ["info@jomashop.com"]}
RULES = json.load(open(os.path.join(HERE, "..", "rules.json")))


def m(i, frm, subj):
    return {"message_id": str(i), "from": frm, "subject": subj}


class TriageTest(unittest.TestCase):
    def cls(self, msgs):
        return e.classify(msgs, SENDERS, RULES)

    def test_buckets(self):
        r = self.cls([
            m(1, "Amazon.ca <store-news@amazon.ca>", "Black Friday deals"),
            m(2, "Amazon.ca <store-news@amazon.ca>", "Your order has shipped"),
            m(3, "Ledger <ledger@secureliveupdates.com>", "Verify your wallet now"),
            m(4, "Jomashop <info@jomashop.com>", "Free shipping on watches"),
            m(5, "Jomashop <info@jomashop.com>", "Your order #123 receipt"),
            m(6, "Quora <tech-space@quora.com>", "Top stories"),
            m(7, "Someone <new@unknown.biz>", "Hello"),
        ])
        ids = lambda k: [x["id"] for x in r[k]]
        self.assertEqual(ids("trash"), ["1", "3", "4", "6"])
        self.assertEqual(ids("keep"), ["2", "5"])
        self.assertEqual(ids("review"), ["7"])

    def test_protected_always_wins(self):
        senders = {"scam": ["alerts@td.com", "x@evil.com"], "promo": ["news@e-news.wealthsimple.com"]}
        r = e.classify([
            m(1, "TD <alerts@td.com>", "Win a prize"),
            m(2, "TLDR <news@e-news.wealthsimple.com>", "Markets this week"),
            m(3, "Ashley Ryan <ashleyryan087@gmail.com>", "dinner?"),
            m(4, "TikTok <x@evil.com>", "Ashley Ryan opened your shared video"),
            m(5, "Tesla <no-reply@tesla.com>", "Order update"),
            m(6, "Fake <support@td.com.evil.ru>", "Unlock account"),
        ], senders, RULES)
        self.assertEqual([x["id"] for x in r["protected"]], ["1", "2", "3", "4", "5"])
        self.assertEqual([x["id"] for x in r["review"]], ["6"])  # lookalike domain is NOT protected, but not trashed blind either

    def test_approved_list(self):
        r = self.cls([m(1, "Indeed <donotreply@jobalert.indeed.com>", "Server jobs in Richmond"),
                      m(2, "Spotify <no-reply@spotify.com>", "Your receipt from Spotify")])
        self.assertEqual([x["id"] for x in r["trash"]], ["1"])
        self.assertEqual([x["id"] for x in r["review"]], ["2"])

    def test_graph_style_from(self):
        r = self.cls([{"id": "9", "from": {"emailAddress": {"name": "Amazon", "address": "Store-News@amazon.ca"}}, "subject": "Deals"}])
        self.assertEqual(r["trash"][0]["id"], "9")

    def test_cursor_parsing_ignores_prose(self):
        txt = ("- Cursor (update every run):\n  - outlook_window_end: 2022-08-27 (updated)\n  - gmail_window_end: 2017-01-31\n"
               "  - oldest_reached: no\nWhen the routine reports outlook_oldest_reached: yes, switch.\n")
        self.assertEqual(e.read_cursors(txt), {"outlook_window_end": "2022-08-27", "gmail_window_end": "2017-01-31", "oldest_reached": "no"})

    def test_cli_batches_and_exit(self):
        d = tempfile.mkdtemp()
        msgs = [m(i, "Amazon <store-news@amazon.ca>", "Deal %d" % i) for i in range(45)]
        p = os.path.join(d, "m.json"); json.dump({"messages": msgs}, open(p, "w"))
        s = os.path.join(d, "s.json"); json.dump(SENDERS, open(s, "w"))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = e.main(["classify", p, "--senders", s, "--json"])
        out = json.loads(buf.getvalue())
        self.assertEqual(code, 0); self.assertEqual([len(b) for b in out["trash_batches"]], [20, 20, 5])
        json.dump([m(1, "x <a@b.c>", "hi")], open(p, "w"))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(e.main(["classify", p, "--senders", s]), 10)


if __name__ == "__main__":
    unittest.main()
