#!/usr/bin/env python3
"""Record SEO changes and test later whether they worked.

  prove.py log --page URL --date 2026-03-02 --type refresh --what "Rewrote intro" --expect "Recover rank"
  prove.py measure --data page-date.csv        columns: page, date, clicks

Each changed page is compared with the pages that were NOT changed over the same days, so
season and sitewide swings are not mistaken for success. It is evidence, not proof of cause.
"""
import argparse, collections, datetime as dt, json, math, os
from _common import die, norm_url
from find_opportunities import load


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ledger", default="seo-ledger.jsonl")
    sub = ap.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("log")
    l.add_argument("--page", required=True); l.add_argument("--date", default=dt.date.today().isoformat())
    l.add_argument("--type", required=True); l.add_argument("--what", required=True); l.add_argument("--expect", default="")
    m = sub.add_parser("measure")
    m.add_argument("--data", required=True); m.add_argument("--days", type=int, default=28)
    m.add_argument("--lag", type=int, default=7, help="days skipped after a change while Google recrawls")
    m.add_argument("--min-clicks", type=float, default=50); m.add_argument("--json")
    a = ap.parse_args()
    if a.cmd == "log":
        dt.date.fromisoformat(a.date)
        with open(a.ledger, "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(page=norm_url(a.page), date=a.date, type=a.type, what=a.what, expect=a.expect), ensure_ascii=False) + "\n")
        print("logged"); return
    if not os.path.exists(a.ledger):
        die("no ledger at %s" % a.ledger)
    changes = [json.loads(x) for x in open(a.ledger, encoding="utf-8") if x.strip()]
    rows, _ = load(a.data, need_impr=False)
    if not rows or rows[0]["date"] is None or rows[0]["page"] is None:
        die("--data needs page and date columns")
    by = collections.defaultdict(collections.Counter)
    for r in rows:
        by[r["page"]][r["date"]] += r["clicks"]
    first, last = min(r["date"] for r in rows), max(r["date"] for r in rows)
    D = dt.timedelta

    def total(p, a0, n):
        return sum(by[p].get(a0 + D(i), 0) for i in range(n)) if p in by else 0.0

    def compare(page, pre0, npre, post0, npost, skip):
        """Daily rate after against before, set against pages in no logged change. None when too few of those."""
        def ratio(p):
            x, y = total(p, pre0, npre), total(p, post0, npost)
            return x, y, math.log(((y + 1) / npost) / ((x + 1) / npre)), 1 / (x + 1) + 1 / (y + 1)
        ctl = [ratio(p) for p in by if p not in skip]
        ctl = [c for c in ctl if c[0] >= max(20, a.min_clicks / 2)]
        if len(ctl) < 10:
            return dict(controls=len(ctl))
        lr = sorted(c[2] for c in ctl); n = len(lr)
        trend = lr[n // 2] if n % 2 else (lr[n // 2 - 1] + lr[n // 2]) / 2  # median: one huge page cannot set it
        x, y, mine, noise = ratio(page)
        mean = sum(lr) / n
        # small pages jump by chance; what is left over is the normal spread between pages
        extra = max(0.0, sum((v - mean) ** 2 for v in lr) / (n - 1) - sum(c[3] for c in ctl) / n)
        exp = (x + 1) * math.exp(trend) * npost / npre - 1
        return dict(controls=n, before=x, after=y, expected=max(exp, 0.0), lift=math.exp(mine - trend) - 1, trend=math.exp(trend) - 1,
                    z=(mine - trend) / math.sqrt(extra + noise), beats=sum(v < mine for v in lr) / n)

    out = []
    for c in changes:
        day = dt.date.fromisoformat(c["date"])
        r = dict(page=c["page"], date=c["date"], type=c["type"], what=c["what"])
        out.append(r)
        post0 = day + D(a.lag)
        have_post, have_pre = (last - post0).days + 1, (day - first).days
        if have_post < a.days:
            r["verdict"] = "too early"; r["note"] = "needs data to %s" % (post0 + D(a.days - 1)); continue
        if have_pre < a.days:
            r["verdict"] = "not enough history"; r["note"] = "needs data from %s" % (day - D(a.days)); continue
        npost, npre = (2 * a.days if x >= 2 * a.days else a.days for x in (have_post, have_pre))  # longer windows see more and err less
        pre0, end = day - D(npre), post0 + D(npost - 1)
        skip = {x["page"] for x in changes if pre0 <= dt.date.fromisoformat(x["date"]) <= end}
        if total(c["page"], pre0, npre) + total(c["page"], post0, npost) < a.min_clicks:
            r["verdict"] = "too few clicks"; continue
        m = compare(c["page"], pre0, npre, post0, npost, skip)
        if m["controls"] < 10:
            r["verdict"] = "too few unchanged pages"; r["note"] = "%d usable, 10 needed" % m["controls"]; continue
        r.update(before=m["before"], after=m["after"], days_before=npre, days_after=npost, expected=round(m["expected"], 1),
                 extra_clicks=round(m["after"] - m["expected"], 1), lift=round(m["lift"], 3), site_trend=round(m["trend"], 3),
                 signal_to_noise=round(m["z"], 2), beats_unchanged_pages=round(m["beats"], 2), unchanged_pages=m["controls"])
        notes = []
        big = abs(m["lift"]) >= 0.1
        r["verdict"] = ("likely helped" if m["z"] > 0 else "likely hurt") if big and abs(m["z"]) >= 2.4 else "no clear effect"
        if r["verdict"] == "no clear effect" and big and abs(m["z"]) >= 1.96:
            notes.append("leans %s, but chance could do this; measure again later" % ("up" if m["z"] > 0 else "down"))
        if r["verdict"] == "likely helped" and have_pre >= 2 * a.days:
            # pages picked right after a dip bounce back on their own
            old0 = day - D(2 * a.days)
            d = compare(c["page"], old0, a.days, day - D(a.days), a.days, skip)
            e = compare(c["page"], old0, a.days, post0, npost, skip)
            if d["controls"] >= 10 and e["controls"] >= 10 and d["lift"] <= -0.15 and (e["lift"] < 0.1 or e["z"] < 1.64):
                r["verdict"] = "no clear effect"; notes.append("the page had dipped just before the change and is about back to its earlier level")
        if sum(x["page"] == c["page"] and pre0 <= dt.date.fromisoformat(x["date"]) <= end for x in changes) > 1:
            notes.append("several changes overlap on this page; the result belongs to all of them together")
        if notes:
            r["note"] = "; ".join(notes)
    for r in out:
        print("%-24s %s %-10s %s" % (r["verdict"].upper(), r["date"], r["type"], r["page"]))
        if "expected" in r:
            print("   %d clicks in %d days before, %d in %d days after, %.0f expected from the site trend (%+.0f%%); better than %d%% of %d unchanged pages"
                  % (r["before"], r["days_before"], r["after"], r["days_after"], r["expected"], 100 * r["lift"], r["beats_unchanged_pages"] * 100, r["unchanged_pages"]))
        if r.get("note"):
            print("   " + r["note"])
    if a.json:
        json.dump(out, open(a.json, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
