#!/usr/bin/env python3
"""Betting ledger for Market Analyst, Bet Scout and Finance Bot (read-only on the CSVs).

  open    Market Analyst's open bets (taken=yes, outcome empty) with exposure and due flags.
  pnl     P/L for a binary contract or American-odds bet (so nobody does it by hand).
  weekly  Combined Monday-Sunday P/L across predictions.csv (USD) and picks.csv (CAD)
          versus one weekly loss limit.
  lint    Duplicate / malformed rows in predictions.csv.
"""
import argparse, csv, datetime as dt, json, sys

PRED = "/workspace/market-analyst/predictions.csv"
PICKS = "/workspace/bet-scout/picks.csv"
EXIT_NONE, EXIT_LIMIT, EXIT_LINT = 10, 20, 30


def read(path):
    try:
        with open(path, newline="") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def num(x):
    try:
        return float(str(x).replace("$", "").strip())
    except (TypeError, ValueError):
        return None


def contract_pnl(stake, fill, won):
    """Binary contract bought at `fill` (0-1): win pays stake/fill, loss loses stake."""
    return round(stake / fill - stake, 2) if won else -round(stake, 2)


def american_pnl(stake, odds, won):
    if not won:
        return -round(stake, 2)
    o = float(odds)
    return round(stake * (o / 100 if o > 0 else 100 / -o), 2)


def open_bets(rows, today):
    out = []
    for i, r in enumerate(rows, start=2):
        if (r.get("taken") or "").strip().lower() == "yes" and not (r.get("outcome") or "").strip():
            exp = (r.get("expiry") or "")[:10]
            try:
                due = "past-expiry" if dt.date.fromisoformat(exp) < today else "due-today" if dt.date.fromisoformat(exp) == today else "open"
            except ValueError:
                due = "unknown-expiry"
            out.append({"line": i, "contract": r.get("contract"), "side": r.get("side"), "expiry": exp,
                        "stake_usd": num(r.get("stake_usd")), "fill": num(r.get("fill_price")),
                        "settlement_source": r.get("settlement_source"), "status": due})
    return out


def week_bounds(d):
    start = d - dt.timedelta(days=d.weekday())
    return start, start + dt.timedelta(days=6)


def settled_in_week(pred, picks, start, end):
    items = []
    for r in pred:
        pnl = num(r.get("pnl_usd"))
        if (r.get("taken") or "").lower() == "yes" and pnl is not None:
            d = (r.get("settled_date") or r.get("expiry") or "")[:10]
            items.append(("market_analyst", d, r.get("contract"), pnl, "USD"))
    for r in picks:
        pnl = num(r.get("pl"))
        if pnl is not None and (r.get("result") or "").strip():
            items.append(("bet_scout", (r.get("date") or "")[:10], f"{r.get('event')} {r.get('bet')}", pnl, "CAD"))
    out = []
    for it in items:
        try:
            if start <= dt.date.fromisoformat(it[1]) <= end:
                out.append(it)
        except ValueError:
            pass
    return out


def lint(rows):
    problems, seen = [], {}
    for i, r in enumerate(rows, start=2):
        key = (r.get("date_suggested"), (r.get("contract") or "").lower().replace("nonfarm ", ""),
               r.get("side"), r.get("taken"), r.get("stake_usd"), r.get("fill_price"))
        if key in seen and r.get("taken") == "yes":
            problems.append(f"line {i}: looks like a duplicate of line {seen[key]} ({r.get('contract')})")
        seen.setdefault(key, i)
        if r.get("taken") == "yes" and (num(r.get("stake_usd")) is None or num(r.get("fill_price")) is None):
            problems.append(f"line {i}: taken=yes but stake_usd/fill_price not numeric")
        if (r.get("outcome") or "").strip() and num(r.get("pnl_usd")) is None and r.get("taken") == "yes":
            problems.append(f"line {i}: outcome set but pnl_usd empty")
    return problems


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("open"); o.add_argument("--predictions", default=PRED); o.add_argument("--date")
    o.add_argument("--json", action="store_true")
    q = sub.add_parser("pnl"); q.add_argument("--stake", type=float, required=True)
    g = q.add_mutually_exclusive_group(required=True)
    g.add_argument("--fill", type=float, help="binary contract price 0-1"); g.add_argument("--odds", help="American odds")
    q.add_argument("--result", choices=["won", "lost"], required=True)
    w = sub.add_parser("weekly"); w.add_argument("--predictions", default=PRED); w.add_argument("--picks", default=PICKS)
    w.add_argument("--date"); w.add_argument("--limit", type=float, help="weekly loss limit (positive number)")
    w.add_argument("--usdcad", type=float, help="convert Market Analyst USD to CAD; omit to sum as-is")
    w.add_argument("--json", action="store_true")
    l = sub.add_parser("lint"); l.add_argument("--predictions", default=PRED)
    a = p.parse_args(argv)
    today = dt.date.fromisoformat(a.date) if getattr(a, "date", None) else dt.date.today()

    if a.cmd == "pnl":
        won = a.result == "won"
        print(contract_pnl(a.stake, a.fill, won) if a.fill is not None else american_pnl(a.stake, a.odds, won))
        return 0
    if a.cmd == "lint":
        probs = lint(read(a.predictions))
        print("\n".join(probs) if probs else "ok")
        return EXIT_LINT if probs else 0
    if a.cmd == "open":
        ob = open_bets(read(a.predictions), today)
        if a.json:
            print(json.dumps(ob, indent=1))
        else:
            for b in ob:
                print(f"line {b['line']}: {b['contract']} | {b['side']} | stake ${b['stake_usd']} @ {b['fill']} | "
                      f"expiry {b['expiry']} | {b['status']} | settles on {b['settlement_source']}")
            if ob:
                print(f"open exposure: ${sum(b['stake_usd'] or 0 for b in ob):.2f} USD across {len(ob)} bets")
        return 0 if ob else EXIT_NONE
    if a.cmd == "weekly":
        start, end = week_bounds(today)
        items = settled_in_week(read(a.predictions), read(a.picks), start, end)
        fx = a.usdcad or 1.0
        total = round(sum(x[3] * (fx if x[4] == "USD" and a.usdcad else 1) for x in items), 2)
        unit = "CAD" if a.usdcad else "mixed USD+CAD (no --usdcad given)"
        hit = a.limit is not None and total <= -abs(a.limit)
        res = {"week": [start.isoformat(), end.isoformat()], "settled": len(items), "net_pnl": total, "unit": unit,
               "limit": a.limit, "limit_hit": hit,
               "remaining_before_limit": None if a.limit is None else round(abs(a.limit) + total, 2),
               "by_bot": {b: round(sum(x[3] for x in items if x[0] == b), 2) for b in ("market_analyst", "bet_scout")},
               "items": [{"bot": x[0], "date": x[1], "bet": x[2], "pnl": x[3], "ccy": x[4]} for x in items]}
        if a.json:
            print(json.dumps(res, indent=1))
        else:
            print(f"week {start}..{end}: {len(items)} settled, net {total:+.2f} {unit} "
                  f"(Market Analyst {res['by_bot']['market_analyst']:+.2f} USD, Bet Scout {res['by_bot']['bet_scout']:+.2f} CAD)")
            if a.limit is not None:
                left = "HIT, pause new picks" if hit else "%.2f left" % res["remaining_before_limit"]
                print(f"limit ${abs(a.limit):.2f}: {left}")
        return EXIT_LIMIT if hit else 0


if __name__ == "__main__":
    sys.exit(main())
