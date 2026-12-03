#!/usr/bin/env python3
"""Wesley's 8-day 4-on/4-off shift rotation: what today is, and cron lists for routines.

Rotation (anchor 2026-11-30 = day 0, confirmed by Personal Assistant + Fitness Coach):
  day 0-3 off, day 4-5 day shift (7 AM-7 PM), day 6-7 night shift (7 PM-7 AM).
"""
import argparse, datetime as dt, json, sys

ANCHOR = dt.date(2026, 11, 30)
CYCLE = 8
KINDS = {0: "off", 1: "off", 2: "off", 3: "off", 4: "day", 5: "day", 6: "night", 7: "night"}
GROUPS = {"off": [0, 1, 2, 3], "day": [4, 5], "night": [6, 7], "work": [4, 5, 6, 7],
          "first-off": [0], "last-off": [3], "first-on": [4], "last-on": [7]}


def rot_day(d, anchor=ANCHOR):
    return (d - anchor).days % CYCLE


def info(d, anchor=ANCHOR):
    r = rot_day(d, anchor)
    return {"date": d.isoformat(), "weekday": d.strftime("%a"), "rotation_day": r, "kind": KINDS[r]}


def parse_days(spec):
    """'0,1,3' or 'night' or 'day,off' -> sorted set of rotation days."""
    out = set()
    for tok in spec.split(","):
        tok = tok.strip()
        if not tok:
            continue
        if tok in GROUPS:
            out.update(GROUPS[tok])
        elif tok.isdigit() and 0 <= int(tok) < CYCLE:
            out.add(int(tok))
        else:
            raise ValueError(f"bad day spec: {tok!r} (use 0-7 or {', '.join(GROUPS)})")
    return sorted(out)


def fire_dates(days, start, end, anchor=ANCHOR):
    d = start
    while d <= end:
        if rot_day(d, anchor) in days:
            yield d
        d += dt.timedelta(days=1)


def month_lists(days, start, end, anchor=ANCHOR):
    """{(year, month): set(day-of-month)} for fire dates in range."""
    m = {}
    for d in fire_dates(days, start, end, anchor):
        m.setdefault((d.year, d.month), set()).add(d.day)
    return m


def cron_groups(days, start, end, max_crons=8, anchor=ANCHOR):
    """Group months that share a day list; if still > max_crons, merge the pair
    whose union adds the fewest spare fires. Returns list of (months, daylist).
    Spare fires are harmless only if the routine prompt also gates on rotation_day."""
    by_list = {}
    for (y, mo), ds in sorted(month_lists(days, start, end, anchor).items()):
        by_list.setdefault(frozenset(ds), []).append(mo)
    groups = [(sorted(set(ms)), set(ds)) for ds, ms in by_list.items()]
    while len(groups) > max_crons:
        best = None
        for i in range(len(groups)):
            for j in range(i + 1, len(groups)):
                u = groups[i][1] | groups[j][1]
                cost = sum(len(u - g[1]) * len(g[0]) for g in (groups[i], groups[j]))
                if best is None or cost < best[0]:
                    best = (cost, i, j)
        _, i, j = best
        merged = (sorted(set(groups[i][0] + groups[j][0])), groups[i][1] | groups[j][1])
        groups = [g for k, g in enumerate(groups) if k not in (i, j)] + [merged]
    groups.sort(key=lambda g: g[0][0] if g[0][0] >= start.month else g[0][0] + 12)
    return [(ms, sorted(ds)) for ms, ds in groups]


def cron_lines(days, start, end, hhmm, tz="America/Vancouver", max_crons=8, anchor=ANCHOR):
    h, m = (int(x) for x in hhmm.split(":"))
    return [f"CRON_TZ={tz} {m} {h} {','.join(map(str, ds))} {','.join(map(str, ms))} *"
            for ms, ds in cron_groups(days, start, end, max_crons, anchor)]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--anchor", default=ANCHOR.isoformat(), help="date that is rotation day 0")
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("today", help="rotation info for a date (default today)")
    t.add_argument("--date")
    t.add_argument("--is", dest="is_", help="exit 0 if the date matches this spec, else 10")
    t.add_argument("--json", action="store_true")
    n = sub.add_parser("next", help="next N dates matching a spec")
    n.add_argument("spec"); n.add_argument("-n", type=int, default=5); n.add_argument("--from", dest="frm")
    c = sub.add_parser("cron", help="cron lines that fire only on matching rotation days")
    c.add_argument("spec"); c.add_argument("--time", required=True, help="HH:MM local")
    c.add_argument("--start", required=True); c.add_argument("--end", required=True)
    c.add_argument("--tz", default="America/Vancouver"); c.add_argument("--max", type=int, default=8)
    a = p.parse_args(argv)
    anchor = dt.date.fromisoformat(a.anchor)
    try:
        if a.cmd == "today":
            d = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
            i = info(d, anchor)
            if a.json:
                print(json.dumps(i))
            else:
                print(f"{i['date']} {i['weekday']} rotation_day={i['rotation_day']} kind={i['kind']}")
            if a.is_:
                return 0 if i["rotation_day"] in parse_days(a.is_) else 10
            return 0
        if a.cmd == "next":
            days = parse_days(a.spec)
            d = dt.date.fromisoformat(a.frm) if a.frm else dt.date.today()
            for k, x in enumerate(fire_dates(days, d, d + dt.timedelta(days=8 * a.n + 8), anchor)):
                if k >= a.n:
                    break
                i = info(x, anchor); print(f"{i['date']} {i['weekday']} day{i['rotation_day']} {i['kind']}")
            return 0
        if a.cmd == "cron":
            for line in cron_lines(parse_days(a.spec), dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end),
                                   a.time, a.tz, a.max, anchor):
                print(line)
            return 0
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
