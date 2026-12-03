import datetime as dt, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import rotation as r

D = dt.date


class RotationTest(unittest.TestCase):
    def test_known_days(self):
        # From Personal Assistant's calendar: day shifts Nov 26-27, nights Nov 28-29, off Nov 30-Dec 3.
        self.assertEqual(r.info(D(2026, 11, 26))["kind"], "day")
        self.assertEqual(r.info(D(2026, 11, 28))["kind"], "night")
        self.assertEqual([r.info(D(2026, 12, d))["kind"] for d in range(1, 9)],
                         ["off", "off", "off", "day", "day", "night", "night", "off"])

    def test_matches_personal_assistants_hand_made_crons(self):
        night = r.month_lists(r.parse_days("night"), D(2026, 12, 1), D(2027, 11, 30))
        self.assertEqual(sorted(night[(2026, 12)]), [6, 7, 14, 15, 22, 23, 30, 31])
        self.assertEqual(sorted(night[(2027, 2)]), [1, 8, 9, 16, 17, 24, 25])
        morn = r.month_lists(r.parse_days("day,off"), D(2026, 12, 1), D(2027, 11, 30))
        self.assertEqual(sorted(morn[(2027, 7)]), [1, 4, 5, 6, 7, 8, 9, 12, 13, 14, 15, 16, 17, 20, 21, 22, 23, 24, 25, 28, 29, 30, 31])

    def test_fitness_coach_dates(self):
        self.assertEqual([d.day for d in r.fire_dates([3], D(2026, 12, 1), D(2026, 12, 31))], [3, 11, 19, 27])
        self.assertEqual([d.day for d in r.fire_dates([0], D(2026, 12, 2), D(2026, 12, 31))], [8, 16, 24])

    def test_cron_fits_limit_and_covers_every_fire_date(self):
        days = r.parse_days("0,1,3,4")
        start, end = D(2026, 12, 1), D(2027, 11, 30)
        groups = r.cron_groups(days, start, end, max_crons=8)
        self.assertLessEqual(len(groups), 8)
        for d in r.fire_dates(days, start, end):
            self.assertTrue(any(d.month in ms and d.day in ds for ms, ds in groups), d)

    def test_cron_line_format(self):
        line = r.cron_lines([6, 7], D(2026, 12, 1), D(2026, 12, 31), "17:00")[0]
        self.assertEqual(line, "CRON_TZ=America/Vancouver 0 17 6,7,14,15,22,23,30,31 12 *")

    def test_gate_exit_codes(self):
        self.assertEqual(r.main(["today", "--date", "2026-12-06", "--is", "night"]), 0)
        self.assertEqual(r.main(["today", "--date", "2026-12-04", "--is", "night"]), 10)
        self.assertEqual(r.main(["today", "--date", "2026-12-04", "--is", "bogus"]), 2)



PA = "/workspace/personal-assistant"


@unittest.skipUnless(os.path.exists(os.path.join(PA, "night.cron")), "Personal Assistant crons not on this box")
class MatchesPersonalAssistant(unittest.TestCase):
    def dates(self, lines):
        s = set()
        for l in lines:
            f = l.split()
            for mo in map(int, f[4].split(",")):
                for d in map(int, f[3].split(",")):
                    try:
                        s.add(D(2026 if mo == 12 else 2027, mo, d))
                    except ValueError:
                        pass
        return s

    def test_same_fire_dates(self):
        for fname, spec in (("night.cron", "night"), ("morn.cron", "day,off")):
            raw = open(os.path.join(PA, fname)).read().replace("*CRON", "*\nCRON")
            theirs = self.dates([l for l in raw.splitlines() if l.strip()])
            ours = self.dates(r.cron_lines(r.parse_days(spec), D(2026, 12, 1), D(2027, 11, 30), "06:00"))
            self.assertEqual(theirs, ours, fname)


if __name__ == "__main__":
    unittest.main()
