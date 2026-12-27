#!/usr/bin/env python3
"""On which day did clicks change? Finds sudden steps in daily data and lists Google updates that overlap.

  timeline.py --daily daily.csv [--json out.json]      columns: date, clicks (position optional), 16 months if possible

Comparing two periods hides this: a site can lose half its traffic in three days and look like a slow decline.
An overlap with an update is a lead to check, not proof.
"""
import argparse, collections, datetime as dt, json, math, os
from _common import die, num, read_csv
from find_opportunities import parse_date


def median(v):
    v = sorted(v); n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def mean(v):
    return sum(v) / len(v)


def steps(day, least=0.25, w=14):
    """day: {date: clicks}. Returns sudden level changes, oldest first."""
    ds = sorted(day)
    first, last = ds[0], ds[-1]
    D = dt.timedelta
    x = {d: math.log(day[d] + 1) for d in ds}
    week = {d: mean([x[e] for e in (d + D(i) for i in range(-3, 4)) if e in x]) for d in ds}
    res = collections.defaultdict(list)
    for d in ds:
        res[d.weekday()].append(x[d] - week[d])
    y = {d: x[d] - median(res[d.weekday()]) for d in ds}  # weekday pattern removed

    def diff(d, n):
        a = [y[e] for e in (d - D(i) for i in range(1, n + 1)) if e in y]
        b = [y[e] for e in (d + D(i) for i in range(n)) if e in y]
        return mean(b) - mean(a) if len(a) >= n * .7 and len(b) >= n * .7 else None
    # judged on two short windows, so a slow slide does not count as a sudden step
    every = {}
    d = first
    while d <= last:
        full, near = diff(d, w), diff(d, 5)
        if full is not None and near is not None:
            every[d] = (full, near)
        d += D(1)
    if not every:
        return []
    c = median([f for f, _ in every.values()])
    wobble = 1.48 * median([abs(f - c) for f, _ in every.values()])  # how much this site's level moves in an ordinary fortnight
    need = max(math.log(1 + least), 3 * wobble)
    cand = {d: v for d, v in every.items() if abs(v[0]) >= need and v[0] * v[1] > 0 and abs(v[1]) >= .6 * abs(v[0])}
    out = []
    for d in sorted(cand, key=lambda k: -abs(cand[k][0]) - abs(cand[k][1])):
        if all(abs((d - s["day"]).days) >= w for s in out):
            f = cand[d][0]
            a, b = [mean([day[e] for e in (d + D(i) for i in r) if e in day]) for r in (range(-w, 0), range(w))]
            ly = diff(d - D(364), w)
            out.append(dict(day=d, change=math.exp(f) - 1, per_day_before=a, per_day_after=b,
                            same_last_year=None if ly is None else math.exp(ly) - 1))
    return sorted(out, key=lambda s: s["day"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--daily", required=True); ap.add_argument("--json")
    a = ap.parse_args()
    head, rows = read_csv(a.daily); hl = [h.strip().lower() for h in head]
    try:
        i, j = hl.index("date"), next(k for k, h in enumerate(hl) if h in ("clicks", "sessions"))
    except (ValueError, StopIteration):
        die("--daily needs date and clicks (or sessions) columns")
    day = collections.Counter()
    for r in rows:
        if len(r) > max(i, j):
            d = parse_date(r[i])
            if d:
                day[d] += num(r[j])
    if len(day) < 42:
        die("at least six weeks of daily data are needed")
    ref = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "google_updates.json"), encoding="utf-8"))
    D, F = dt.timedelta, dt.date.fromisoformat
    found = steps(day)
    if mean(list(day.values())) < 20:
        print("Fewer than 20 clicks a day on average: steps below may be chance.")
    if not found:
        print("NO CLEAR SUDDEN STEP. Any change was gradual or within the normal wobble: look at demand, competitors, ageing pages and AI answers rather than one event.")
    for s in found:
        s["updates"] = [u[0] for u in ref["updates"] if "Discover" not in u[0] and F(u[1]) - D(2) <= s["day"] <= F(u[2]) + D(3)]
        print("%s  %+.0f%%  (%d -> %d clicks a day)" % (s["day"], 100 * s["change"], s["per_day_before"], s["per_day_after"]))
        ly = s["same_last_year"]
        if ly is not None:
            print("   same dates last year: %+.0f%%%s" % (100 * ly, ". Part of this looks seasonal" if ly * s["change"] > 0 and abs(ly) >= abs(s["change"]) / 2 else ""))
        print("   Google updates overlapping: " + (", ".join(s["updates"]) or "none on the list. Check releases, redirects, robots, hosting, tracking and seasonal events on that day"))
    print("Update list checked %s against %s. Look for newer ones." % (ref["checked"], ref["source"]))
    if a.json:
        json.dump([dict(s, day=s["day"].isoformat()) for s in found], open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
