#!/usr/bin/env python3
"""Turn rows read from the Search Console screen into checked CSV files. Nothing is downloaded.

  ingest.py capture.txt --out now.csv --previous-out before.csv [--prefix https://www.example.com] [--page URL]

capture.txt holds one row per line, fields split by "|", in the order the browser snippet gives:
  key | clicks now | clicks before | impressions now | impressions before | position now | position before
or, without a comparison:
  key | clicks | impressions | position
--page marks a query table that was filtered to one page, so rows become page + query.
Several captures can be given; use FILE::PAGE-URL to give each its own page.
"""
import argparse, csv
from _common import die, num


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("captures", nargs="+"); ap.add_argument("--out", required=True); ap.add_argument("--previous-out")
    ap.add_argument("--prefix", default=""); ap.add_argument("--page")
    ap.add_argument("--kind", choices=["page", "query"], help="what the key column holds; guessed when left out")
    a = ap.parse_args()
    now, old, bad, seen = [], [], [], set()
    for cap in a.captures:
        path, _, pg = cap.partition("::")
        page = pg or a.page
        for i, l in enumerate(open(path, encoding="utf-8-sig"), 1):
            l = l.rstrip("\n")
            if not l.strip():
                continue
            p = l.split("|")
            isnum = lambda x: x.strip().replace(",", "").replace(".", "", 1).replace("%", "").isdigit()
            n = 7 if len(p) >= 7 and all(map(isnum, p[-6:])) else 4
            if len(p) < 4:
                bad.append("%s line %d: %d fields" % (path, i, len(p))); continue
            k = "|".join(p[:len(p) - n + 1]).strip()  # a query may contain "|"
            v = p[len(p) - n + 1:]
            if not all(map(isnum, v)):
                bad.append("%s line %d: not a number" % (path, i)); continue
            v = [num(x) for x in v]
            sets = [(v[0], v[2], v[4]), (v[1], v[3], v[5])] if n == 7 else [(v[0], v[1], v[2])]
            err = next(("clicks above impressions" for c, m, _ in sets if c > m), None) or \
                next(("position below 1" for _, m, q in sets if m > 0 and 0 < q < 1), None)
            if err:
                bad.append("%s line %d: %s" % (path, i, err)); continue
            kind = "query" if page else a.kind or ("page" if k.startswith(("http", "/")) else "query")
            key = (page or "", k)
            if key in seen:
                bad.append("%s line %d: repeated row" % (path, i)); continue
            seen.add(key)
            row = [page, k] if page else ([a.prefix + k if k.startswith("/") else k, None] if kind == "page" else [None, k])
            for dst, (c, m, q) in zip((now, old), sets):
                if m > 0:
                    dst.append(row + [int(c), int(m), q])
    if not now and not old:
        die("no usable rows. " + "; ".join(bad[:5]))
    if len(bad) > max(3, 0.02 * (len(seen) + len(bad))):
        die("%d of %d rows look misread; read the screen again. First: %s" % (len(bad), len(seen) + len(bad), "; ".join(bad[:5])))

    def write(path, rows):
        use = [j for j in (0, 1) if any(r[j] for r in rows)]
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f); w.writerow([("page", "query")[j] for j in use] + ["clicks", "impressions", "position"])
            w.writerows([r[j] for j in use] + r[2:] for r in rows)
        print("%s: %d rows, %d clicks, %d impressions" % (path, len(rows), sum(r[2] for r in rows), sum(r[3] for r in rows)))
    write(a.out, now)
    if old:
        if not a.previous_out:
            die("the capture has a comparison period; add --previous-out")
        write(a.previous_out, old)
    for b in bad:
        print("SKIPPED", b)
    print("Compare the click totals with the total shown on the screen. Rows you left out explain a gap; anything else means a misread.")


if __name__ == "__main__":
    main()
