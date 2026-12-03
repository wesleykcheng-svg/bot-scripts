#!/usr/bin/env python3
"""Email Organizer: classify a batch of search results with the vetted sender lists, so each
run doesn't rebuild the classifier or read all of state.md.

  classify  Read messages JSON (list, or {"messages"|"value"|"results": [...]}) with
            message_id/id, from, subject. Print buckets: trash (ID batches of 20 for
            batch_move / batch_modify_labels), protected, keep, review. Read-only.
  windows   Next backward date windows from the cursors in state.md, as ready-to-paste
            Outlook KQL / Gmail queries.

Rules: protected (rules.json) always wins. scam list -> trash. promoAlways -> trash unless
the subject is a strong keep (your order, receipt, security...). promo -> trash unless the
subject trips the keep regex. Unknown senders -> review (the bot's judgement).
"""
import argparse, datetime as dt, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SENDERS = "/workspace/email-organizer/phase2-senders.json"
STATE = "/workspace/email-organizer/state.md"
EXIT_NOTHING = 10


def parse_from(s):
    s = s or ""
    if isinstance(s, dict):  # Graph style {"emailAddress": {"name","address"}}
        e = s.get("emailAddress", s)
        return (e.get("name") or ""), (e.get("address") or "").lower()
    m = re.search(r"<([^>]+)>", s)
    addr = (m.group(1) if m else s).strip().strip('"').lower()
    name = s[: m.start()].strip().strip('"') if m else ""
    return name, addr


def domain_match(addr, domains):
    dom = addr.rsplit("@", 1)[-1]
    return any(dom == d or dom.endswith("." + d) for d in domains)


def compile_lists(senders):
    exact, wild = {}, []
    for bucket in ("scam", "promoAlways", "promo"):  # order = precedence
        for a in senders.get(bucket, []):
            a = a.lower()
            if "*" in a:
                wild.append((re.compile("^" + re.escape(a).replace(r"\*", ".*") + "$"), bucket))
            else:
                exact.setdefault(a, bucket)
    return exact, wild


def sender_bucket(addr, exact, wild):
    if addr in exact:
        return exact[addr]
    for rx, b in wild:
        if rx.match(addr):
            return b
    return None


def classify(msgs, senders, rules):
    exact, wild = compile_lists(senders)
    keep_rx = re.compile(rules["keep_subject_regex"], re.I)
    strong_rx = re.compile(rules["strong_keep_subject_regex"], re.I)
    name_rx = re.compile(rules["protected_name_regex"], re.I)
    prot_addr = {a.lower() for a in rules["protected_addresses"]}
    appr_addr = {a.lower() for a in rules.get("approved_trash_addresses", [])}
    out = {"trash": [], "protected": [], "keep": [], "review": []}
    for m in msgs:
        mid = m.get("message_id") or m.get("id")
        name, addr = parse_from(m.get("from") or m.get("sender"))
        subj = m.get("subject") or ""
        rec = {"id": mid, "from": addr, "name": name, "subject": subj, "date": m.get("date") or m.get("receivedDateTime")}
        if addr in prot_addr or domain_match(addr, rules["protected_domains"]) or name_rx.search(name) or name_rx.search(subj):
            out["protected"].append(rec); continue
        b = sender_bucket(addr, exact, wild)
        if b is None and (addr in appr_addr or domain_match(addr, rules.get("approved_trash_domains", []))):
            b = "approved"
        rec["list"] = b
        if b == "approved":
            (out["review"] if strong_rx.search(subj) else out["trash"]).append(rec)
        elif b == "scam":
            out["trash"].append(rec)
        elif b == "promoAlways":
            (out["keep"] if strong_rx.search(subj) else out["trash"]).append(rec)
        elif b == "promo":
            (out["keep"] if keep_rx.search(subj) else out["trash"]).append(rec)
        else:
            out["review"].append(rec)
    return out


def jload(path, **kw):
    with open(path) as f:
        return json.load(f, **kw)


def load_msgs(path):
    d = json.load(sys.stdin, strict=False) if path == "-" else jload(path, strict=False)
    if isinstance(d, dict):
        for k in ("messages", "value", "results", "items"):
            if isinstance(d.get(k), list):
                return d[k]
        raise ValueError("no message list found in JSON")
    return d


def read_cursors(state_text):
    cur = {}
    for k in ("outlook_window_end", "gmail_window_end", "oldest_reached", "outlook_oldest_reached"):
        # only real cursor bullets ("  - key: value"), not prose that mentions the key
        m = re.search(rf"^\s*-\s*{k}:\s*([0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}|yes|no)\b", state_text, re.M)
        if m:
            cur[k] = m.group(1)
    return cur


def windows(end, days, count):
    """Backward windows ending (exclusive) at `end`."""
    out = []
    for _ in range(count):
        start = end - dt.timedelta(days=days)
        out.append((start, end)); end = start
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("classify"); c.add_argument("messages", help="JSON file or - for stdin")
    c.add_argument("--senders", default=SENDERS); c.add_argument("--rules", default=os.path.join(HERE, "rules.json"))
    c.add_argument("--batch", type=int, default=20); c.add_argument("--json", action="store_true")
    w = sub.add_parser("windows"); w.add_argument("--state", default=STATE)
    w.add_argument("--outlook-days", type=int, default=1); w.add_argument("--gmail-days", type=int, default=3)
    w.add_argument("-n", type=int, default=5)
    a = ap.parse_args(argv)
    if a.cmd == "windows":
        with open(a.state) as f:
            cur = read_cursors(f.read())
        print(json.dumps(cur))
        if "outlook_window_end" in cur:
            for s, e in windows(dt.date.fromisoformat(cur["outlook_window_end"]), a.outlook_days, a.n):
                print(f"outlook  received:{s}..{e}")
        if "gmail_window_end" in cur:
            for s, e in windows(dt.date.fromisoformat(cur["gmail_window_end"]), a.gmail_days, a.n):
                print(f"gmail    after:{s:%Y/%m/%d} before:{e:%Y/%m/%d}")
        return 0
    res = classify(load_msgs(a.messages), jload(a.senders), jload(a.rules))
    ids = [r["id"] for r in res["trash"] if r["id"]]
    batches = [ids[i:i + a.batch] for i in range(0, len(ids), a.batch)]
    if a.json:
        print(json.dumps({**res, "trash_batches": batches}, indent=1))
    else:
        counts = {}
        for r in res["trash"]:
            counts[r["from"]] = counts.get(r["from"], 0) + 1
        print(f"trash {len(res['trash'])} | protected {len(res['protected'])} | keep {len(res['keep'])} | review {len(res['review'])}")
        print("trash by sender: " + "; ".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda x: -x[1])))
        for r in res["review"]:
            print(f"REVIEW {r['from']} | {r['subject'][:80]}")
        for r in res["keep"]:
            print(f"KEEP   {r['from']} | {r['subject'][:80]}")
        for i, b in enumerate(batches, 1):
            print(f"BATCH {i}: " + json.dumps(b))
    return 0 if ids else EXIT_NOTHING


if __name__ == "__main__":
    sys.exit(main())
