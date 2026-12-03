#!/usr/bin/env python3
"""Bet Scout: fetch The Odds API odds with a cache, a per-run credit cap, and a compact board.

Credits are billed as (number of markets) x (number of regions) per call; passing
--bookmakers (<=10 keys) bills as ONE region. Cached responses younger than --max-age-h
are reused for free. Output is a small best-price / no-vig board instead of 400 KB JSON.
Key: env var ODDS_API_KEY (never printed).
"""
import argparse, datetime as dt, glob, json, os, re, sys, urllib.parse, urllib.request

API = "https://api.the-odds-api.com/v4/sports/{sport}/odds/"
DEFAULT_SPORTS = ["basketball_nba", "americanfootball_nfl", "mma_mixed_martial_arts"]
DEFAULT_BOOKS = ["bet365", "pinnacle", "draftkings", "fanduel", "betmgm", "betrivers",
                 "bovada", "betonlineag", "williamhill", "betway"]
SHARP = "pinnacle"


def credit_cost(markets, regions=1, bookmakers=None):
    if bookmakers:
        regions = (len(bookmakers) + 9) // 10
    return len(markets) * regions


def implied(american):
    a = float(american)
    return 100 / (a + 100) if a > 0 else -a / (-a + 100)


def no_vig(prices):
    """prices: list of American odds for all outcomes of one market -> fair probs."""
    imps = [implied(p) for p in prices]
    s = sum(imps)
    return [x / s for x in imps]


def latest_cache(cache_dir, sport, now, max_age_h):
    best = None
    for f in glob.glob(os.path.join(cache_dir, f"{sport}_odds_*.json")):
        m = re.search(r"_odds_(\d{8}T\d{6}Z)\.json$", f)
        if not m:
            continue
        t = dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
        if now - t <= dt.timedelta(hours=max_age_h) and (best is None or t > best[0]):
            best = (t, f)
    return best


def fetch(sport, markets, books, key, opener=urllib.request.urlopen):
    q = {"apiKey": key, "markets": ",".join(markets), "oddsFormat": "american",
         "bookmakers": ",".join(books)}
    url = API.format(sport=sport) + "?" + urllib.parse.urlencode(q)
    with opener(urllib.request.Request(url, headers={"User-Agent": "bet-scout/1"})) as r:
        body = r.read()
        hdr = {k.lower(): v for k, v in r.headers.items()}
    return json.loads(body), body, hdr


def board(events, books_pref=("bet365",)):
    """One row per event/market/outcome: best price + book, bet365 price, pinnacle no-vig."""
    rows = []
    for e in events:
        for mk in ("h2h", "spreads", "totals"):
            offers = {}  # (outcome name, point) -> list of (price, book)
            sharp = None
            for b in e.get("bookmakers", []):
                for m in b.get("markets", []):
                    if m["key"] != mk:
                        continue
                    if b["key"] == SHARP:
                        sharp = m["outcomes"]
                    for o in m["outcomes"]:
                        offers.setdefault((o["name"], o.get("point")), []).append((o["price"], b["key"]))
            fair = {}
            if sharp and len(sharp) >= 2:
                for o, p in zip(sharp, no_vig([o["price"] for o in sharp])):
                    fair[(o["name"], o.get("point"))] = p
            for (name, point), lst in offers.items():
                price, book = min(lst, key=lambda x: implied(x[0]))  # best payout = lowest implied prob
                pref = next((p for p, bk in lst if bk in books_pref), None)
                rows.append({"event": f"{e['away_team']} @ {e['home_team']}", "start_utc": e["commence_time"],
                             "market": mk, "outcome": name, "point": point, "best": price, "best_book": book,
                             "bet365": pref, "books": len(lst),
                             "fair_prob": round(fair[(name, point)], 4) if (name, point) in fair else None,
                             "best_implied": round(implied(price), 4)})
    for r in rows:
        r["edge_vs_fair_pts"] = round((r["fair_prob"] - r["best_implied"]) * 100, 1) if r["fair_prob"] else None
    return rows


def main_lines(rows):
    """Keep only the consensus line (the point most books quote) per event/market."""
    tally, sharp = {}, {}
    for r in rows:
        if r["point"] is not None and r["fair_prob"] is not None:
            sharp[(r["event"], r["market"])] = abs(r["point"]) if r["market"] == "spreads" else r["point"]
        if r["point"] is not None:
            k = (r["event"], r["market"]); pk = abs(r["point"]) if r["market"] == "spreads" else r["point"]
            tally.setdefault(k, {}).setdefault(pk, 0); tally[k][pk] += r["books"]
    keep = {k: sharp.get(k, max(v, key=v.get)) for k, v in tally.items()}  # pinnacle's line first
    return [r for r in rows if r["point"] is None or
            (abs(r["point"]) if r["market"] == "spreads" else r["point"]) == keep[(r["event"], r["market"])]]


def fmt(rows):
    out = []
    for r in rows:
        pt = "" if r["point"] is None else f" {r['point']:+g}" if r["market"] == "spreads" else f" {r['point']:g}"
        b365 = r["bet365"] if r["bet365"] is not None else "n/a"
        fair = f"{r['fair_prob']*100:.1f}%" if r["fair_prob"] else "n/a"
        edge = f"{r['edge_vs_fair_pts']:+.1f}" if r["edge_vs_fair_pts"] is not None else "n/a"
        out.append(f"{r['start_utc'][:16]}Z | {r['event']} | {r['market']} {r['outcome']}{pt} | best {r['best']:+d} "
                   f"({r['best_book']}) | bet365 {b365} | pinnacle no-vig {fair} | edge {edge}")
    return "\n".join(out)


def main(argv=None, now=None, opener=urllib.request.urlopen):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sports", default=",".join(DEFAULT_SPORTS))
    p.add_argument("--markets", default="h2h,spreads,totals")
    p.add_argument("--bookmakers", default=",".join(DEFAULT_BOOKS), help="<=10 keys bills as one region")
    p.add_argument("--cache-dir", default="/workspace/bet-scout/cache")
    p.add_argument("--max-age-h", type=float, default=3.0)
    p.add_argument("--cap", type=int, default=12, help="max credits this run")
    p.add_argument("--offline", action="store_true", help="cache only, never call the API")
    p.add_argument("--any-age", action="store_true", help="with --offline, use newest cache regardless of age")
    p.add_argument("--hours-ahead", type=float, default=36, help="only events starting within N hours")
    p.add_argument("--all-lines", action="store_true", help="include alternate spreads/totals")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    now = now or dt.datetime.now(dt.timezone.utc)
    sports = [s for s in a.sports.split(",") if s]
    markets = [m for m in a.markets.split(",") if m]
    books = [b for b in a.bookmakers.split(",") if b]
    cost = credit_cost(markets, bookmakers=books)
    key = os.environ.get("ODDS_API_KEY", "")
    spent, rows, notes = 0, [], []
    for sport in sports:
        c = latest_cache(a.cache_dir, sport, now, 1e9 if (a.offline and a.any_age) else a.max_age_h)
        if c:
            with open(c[1]) as f:
                events = json.load(f)
            notes.append(f"{sport}: cache {os.path.basename(c[1])} (age {(now - c[0]).total_seconds()/3600:.1f}h, 0 credits)")
        elif a.offline:
            notes.append(f"{sport}: no usable cache, skipped (offline)"); continue
        elif spent + cost > a.cap:
            notes.append(f"{sport}: skipped, would cost {cost} credits and cap is {a.cap} (spent {spent})"); continue
        elif not key:
            print("error: ODDS_API_KEY not set", file=sys.stderr); return 3
        else:
            try:
                events, body, hdr = fetch(sport, markets, books, key, opener)
            except Exception as e:  # network / HTTP error: never echo the URL (it holds the key)
                print(f"error: fetch {sport} failed: {type(e).__name__}", file=sys.stderr); return 4
            stamp = now.strftime("%Y%m%dT%H%M%SZ")
            os.makedirs(a.cache_dir, exist_ok=True)
            base = os.path.join(a.cache_dir, f"{sport}_odds_{stamp}")
            with open(base + ".json", "wb") as f:
                f.write(body)
            meta = {k: hdr.get(k) for k in ("x-requests-remaining", "x-requests-used", "x-requests-last")}
            with open(base + ".meta.txt", "w") as f:
                f.write(f"sport={sport}\nfetched_utc={stamp}\n" + "".join(f"{k}={v}\n" for k, v in meta.items()))
            last = int(meta.get("x-requests-last") or cost)
            spent += last
            notes.append(f"{sport}: fetched, {last} credits, {meta.get('x-requests-remaining')} left this month")
        horizon = now + dt.timedelta(hours=a.hours_ahead)
        events = [e for e in events if now <= dt.datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00")) <= horizon]
        b = board(events)
        rows += b if a.all_lines else main_lines(b)
    if a.json:
        print(json.dumps({"credits_spent": spent, "notes": notes, "rows": rows}, indent=1))
    else:
        print(f"# odds board, credits spent this run: {spent}/{a.cap}")
        print("\n".join("# " + n for n in notes))
        print(fmt(rows) if rows else "# no events in window")
    return 0 if rows else 10


if __name__ == "__main__":
    sys.exit(main())
