#!/usr/bin/env python3
"""'Did anything change since last run?' gate, so a routine can exit before doing any work.

  hash   Normalise and hash one or more inputs (files or '-' for stdin). Compare with the
         saved state. Exit 0 = changed (or first run), 10 = unchanged. Prints a unified
         diff of what changed (handy for Finance Bot's sheet snapshot).
  new    Line-set mode: print only lines in the input that were never seen before
         (Couple Planner's concert list, Email Organizer's new senders). Exit 0 if any
         new lines, 10 if none. --commit records them as seen.

State lives in --state (a small JSON file); nothing else is written.
"""
import argparse, difflib, hashlib, json, os, re, sys, tempfile


def normalise(text, ignore=None, strip=None):
    lines = []
    for ln in text.replace("\r\n", "\n").split("\n"):
        if strip:
            ln = re.sub(strip, "", ln)
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        if ignore and re.search(ignore, ln):
            continue
        if ln:
            lines.append(ln)
    return lines


def key_of(line):
    return re.sub(r"\s+", " ", line.strip().lower())


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save(path, data):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)  # atomic: a crashed run never leaves half a state file


def read_inputs(paths):
    out = {}
    for p in paths:
        if p == "-":
            out[p] = sys.stdin.read()
        else:
            with open(p, encoding="utf-8", errors="replace") as f:
                out[p] = f.read()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("hash"); h.add_argument("inputs", nargs="+"); h.add_argument("--state", required=True)
    h.add_argument("--name", default="default", help="slot name, so one state file can gate several things")
    h.add_argument("--ignore", help="regex; matching lines are ignored (timestamps etc.)")
    h.add_argument("--dry-run", action="store_true", help="compare but don't save")
    h.add_argument("--max-diff", type=int, default=60)
    n = sub.add_parser("new"); n.add_argument("inputs", nargs="+"); n.add_argument("--state", required=True)
    n.add_argument("--name", default="default"); n.add_argument("--ignore")
    n.add_argument("--strip", help="regex removed from each line before comparing (e.g. '^\\d+\\|' line numbers)")
    n.add_argument("--commit", action="store_true", help="record the new lines as seen")
    a = ap.parse_args(argv)
    st = load(a.state)
    slot = st.get(a.name, {})
    texts = read_inputs(a.inputs)
    if a.cmd == "hash":
        lines = []
        for p in a.inputs:
            lines += [f"## {os.path.basename(p)}"] + normalise(texts[p], a.ignore)
        digest = hashlib.sha256("\n".join(lines).encode()).hexdigest()
        if slot.get("sha256") == digest:
            print(f"unchanged ({a.name}, sha256 {digest[:12]})")
            return 10
        old = slot.get("lines", [])
        diff = list(difflib.unified_diff(old, lines, "previous", "current", lineterm="", n=0))
        print(f"changed ({a.name})" if old else f"first run ({a.name}), baseline saved")
        if old:
            print("\n".join(diff[: a.max_diff]) + (f"\n... {len(diff) - a.max_diff} more diff lines" if len(diff) > a.max_diff else ""))
        if not a.dry_run:
            st[a.name] = {"sha256": digest, "lines": lines}
            save(a.state, st)
        return 0
    seen = set(slot.get("seen", []))
    new, newkeys = [], []
    for p in a.inputs:
        for ln in normalise(texts[p], a.ignore, a.strip):
            k = key_of(ln)
            if k not in seen and k not in newkeys:
                new.append(ln); newkeys.append(k)
    print("\n".join(new) if new else "no new lines")
    if a.commit and new:
        st[a.name] = {"seen": sorted(seen | set(newkeys))}
        save(a.state, st)
    return 0 if new else 10


if __name__ == "__main__":
    sys.exit(main())
