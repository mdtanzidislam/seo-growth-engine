#!/usr/bin/env python3
"""Turn Search Console exports into a ranked work queue.

Inputs (any one of these):
  --current now.csv [--previous before.csv]   page and/or query rows for each period
  --current compare.csv                       Search Console UI "Compare" export (two Clicks columns)
  --current dated.csv --days 28 [--yoy]       rows with a date column; windows are cut automatically
Optional:
  --brand "acme,ac me"    brand terms to leave out of CTR and overlap checks
"""
import argparse, collections, csv, datetime as dt, json, math, os, re
from _common import die, norm_url, num, read_csv

PAGE = ("top pages", "page", "pages", "url", "landing page", "address")
QUERY = ("top queries", "query", "queries", "keyword", "search query")


def cols(header):
    h = [c.strip().lower() for c in header]
    out = {"page": None, "query": None, "date": None, "clicks": [], "impressions": [], "position": []}
    for i, c in enumerate(h):
        if c in PAGE and out["page"] is None:
            out["page"] = i
        elif c in QUERY and out["query"] is None:
            out["query"] = i
        elif c in ("date", "day") and out["date"] is None:
            out["date"] = i
        elif "difference" in c or "change" in c or "%" in c:
            continue
        elif c.endswith("clicks"):
            out["clicks"].append(i)
        elif c.endswith("impressions"):
            out["impressions"].append(i)
        elif c.endswith("position"):
            out["position"].append(i)
    return out


def parse_date(s):
    s = s.strip()
    for f in ("%Y-%m-%d", "%Y%m%d", "%b %d, %Y"):
        try:
            return dt.datetime.strptime(s, f).date()
        except ValueError:
            pass
    die("unrecognised date %r (use YYYY-MM-DD)" % s)


def load(path, which=0, need_impr=True, need_clicks=True):
    head, rows = read_csv(path)
    c = cols(head)
    if c["page"] is None and c["query"] is None:
        die("%s needs a page or query column; found: %s" % (path, ", ".join(head)))
    if (need_clicks and len(c["clicks"]) <= which) or (need_impr and len(c["impressions"]) <= which):
        die("%s needs clicks and impressions columns; found: %s" % (path, ", ".join(head)))
    out = []
    for r in rows:
        r = r + [""] * (len(head) - len(r))
        pos = num(r[c["position"][which]]) if len(c["position"]) > which else 0.0
        out.append(dict(page=norm_url(r[c["page"]]) if c["page"] is not None else None,
                        query=r[c["query"]].strip().lower() if c["query"] is not None else None,
                        date=parse_date(r[c["date"]]) if c["date"] is not None else None,
                        clicks=num(r[c["clicks"][which]]) if len(c["clicks"]) > which else 0.0, impr=num(r[c["impressions"][which]]) if len(c["impressions"]) > which else 0.0, pos=pos))
    labels = [head[i] for i in c["clicks"]]
    return out, labels


def agg(rows, *keys):
    d = {}
    for r in rows:
        k = tuple(r[x] for x in keys)
        a = d.setdefault(k, [0.0, 0.0, 0.0, 0.0])
        a[0] += r["clicks"]
        a[1] += r["impr"]
        if r["pos"] > 0:
            a[2] += r["pos"] * r["impr"]
            a[3] += r["impr"]
    return {k: dict(clicks=a[0], impr=a[1], ctr=a[0] / a[1] if a[1] else 0.0,
                    pos=a[2] / a[3] if a[3] else None) for k, a in d.items()}


def ctr_curve(pq, min_rows=5, min_impr=500):
    """The site's own CTR by position. No industry benchmark is used."""
    b = collections.defaultdict(lambda: [0.0, 0.0, 0])
    for m in pq.values():
        if m["pos"] and m["pos"] <= 20.5 and m["impr"] > 0:
            x = b[int(m["pos"] + 0.5)]
            x[0] += m["clicks"]; x[1] += m["impr"]; x[2] += 1
    return {p: v for p, v in b.items() if v[2] >= min_rows and v[1] >= min_impr}


def expected(curve, m):
    v = curve.get(int(m["pos"] + 0.5)) if m["pos"] else None
    if not v or v[1] - m["impr"] < 300:
        return None
    return (v[0] - m["clicks"]) / (v[1] - m["impr"])  # leave this row out


def diagnose(now, old):
    di = now["impr"] / old["impr"] - 1 if old["impr"] else 0
    dp = (now["pos"] - old["pos"]) if now["pos"] and old["pos"] else None
    if now["impr"] == 0:
        return "gone", "No impressions now. Check status, noindex, canonical and redirects before touching content."
    ctr_change = now["ctr"] / old["ctr"] - 1 if old["ctr"] else 0
    if (dp is None or dp < 1.0) and ctr_change <= -0.25 and ctr_change <= di:
        return "click_loss", ("Rank held or improved, but CTR fell %.0f%%. Look at the live result page: AI answer, snippet, ads, "
                              "other features. Rewriting for rank will not fix this alone." % (-ctr_change * 100))
    if dp is not None and dp >= 1.0:
        return "ranking_loss", "Average position fell by %.1f. Compare with the pages that overtook it." % dp
    if di <= -0.20:
        return "demand_or_coverage_loss", ("Impressions fell %.0f%% with stable position. Check seasonality (same period "
                                           "last year), lost queries and indexing." % (-di * 100))
    if old["ctr"] and now["ctr"] / old["ctr"] - 1 <= -0.15:
        return "click_loss", "Rank and impressions held but CTR fell. Look at the live result page: snippet, AI answer, ads, new features."
    return "mixed", "No single cause stands out. Break it down by query before deciding."


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--current", required=True)
    ap.add_argument("--previous")
    ap.add_argument("--days", type=int, default=28)
    ap.add_argument("--yoy", action="store_true", help="compare with the same weekdays one year earlier")
    ap.add_argument("--last-year", action="store_true", help="say that --previous is the same period last year")
    ap.add_argument("--brand", default="")
    ap.add_argument("--min-impr", type=float, default=200)
    ap.add_argument("--min-clicks", type=float, default=30, help="previous-period clicks needed to call a decline")
    ap.add_argument("--out", default="seo-findings")
    a = ap.parse_args()

    notes = []
    now, labels = load(a.current)
    old = []
    if a.previous:
        old, _ = load(a.previous)
    elif len(labels) >= 2:
        old, _ = load(a.current, 1)
        notes.append("Compare export: treated %r as current and %r as previous. Confirm this order." % tuple(labels[:2]))
    elif now and now[0]["date"]:
        last = max(r["date"] for r in now)
        first = min(r["date"] for r in now)
        gap = dt.timedelta(days=364 if a.yoy else a.days)
        span = dt.timedelta(days=a.days - 1)
        allr = now
        now = [r for r in allr if last - span <= r["date"] <= last]
        if first <= last - span - gap:
            old = [r for r in allr if last - span - gap <= r["date"] <= last - gap]
            notes.append("Windows: %s to %s against %s to %s." % (last - span, last, last - span - gap, last - gap))
        else:
            notes.append("Dated file is too short for a full comparison window; declines were not calculated.")
    if not old:
        notes.append("No previous period, so declines cannot be found.")
    elif a.previous and not a.last_year:
        notes.append("Only one comparison was given. If it is the previous month, also compare with the same weeks last year: "
                     "a seasonal rise can hide a real loss.")

    has_page = now and now[0]["page"] is not None
    has_query = now and now[0]["query"] is not None
    if has_page and has_query:
        notes.append("Page totals are sums of query rows. Google hides rare queries, so real totals are higher.")
    if not (has_page and has_query):
        notes.append("Overlap, CTR and near-page-one checks need page and query on the same row; skipped.")
    brand = [re.escape(b.strip().lower()) for b in a.brand.split(",") if b.strip()]
    brand_re = re.compile("|".join(brand)) if brand else None
    is_brand = lambda q: bool(brand_re and q and brand_re.search(q))

    P = agg(now, "page") if has_page else {}

    # declines
    declines, site = [], {}
    if old:
        tn, to = sum(r["clicks"] for r in now), sum(r["clicks"] for r in old)
        site = dict(clicks_now=tn, clicks_before=to, change=tn / to - 1 if to else None)
    if old and has_page:
        O = agg(old, "page")
        big = [(k, o) for k, o in O.items() if o["clicks"] >= a.min_clicks]
        zero = dict(clicks=0.0, impr=0.0, ctr=0.0, pos=None)
        down = 0
        for k, o in big:
            n = P.get(k, zero)
            ch = n["clicks"] / o["clicks"] - 1
            down += ch <= -0.2
            if ch <= -0.2:
                kind, why = diagnose(n, o)
                declines.append(dict(page=k[0], clicks_before=o["clicks"], clicks_now=n["clicks"], change=ch,
                                     lost_clicks=o["clicks"] - n["clicks"], pos_before=o["pos"], pos_now=n["pos"],
                                     diagnosis=kind, check=why))
        declines.sort(key=lambda d: -d["lost_clicks"])
        if len(big) >= 10:
            site["share_of_pages_down_20pct"] = down / len(big)
            if down / len(big) >= 0.5:
                kinds = collections.Counter(d["diagnosis"] for d in declines)
                site["decline_kinds"] = dict(kinds)
                top, cnt = kinds.most_common(1)[0]
                notes.append("SITEWIDE: %d of %d pages with traffic are down 20%% or more. Look for a common cause (indexing, "
                             "template or plugin change, Google update, tracking, season, AI answers) before editing pages. "
                             "Most common pattern: %s on %d of %d declining pages." % (down, len(big), top, cnt, len(declines)))

    near, lowctr, overlap = [], [], []
    if has_page and has_query:
        nb = [r for r in now if not is_brand(r["query"])]
        PQ = agg(nb, "page", "query")
        curve = ctr_curve(PQ)
        target = next((curve[p][0] / curve[p][1] for p in (3, 2, 4) if p in curve), None)
        if target is None:
            notes.append("Too little data near position 3 to estimate gains; near-page-one items are ranked by impressions.")
        for (pg, q), m in PQ.items():
            if m["impr"] < a.min_impr or not m["pos"]:
                continue
            if 4 <= m["pos"] <= 20:
                gain = max(0.0, m["impr"] * (target - m["ctr"])) if target is not None else None
                near.append(dict(page=pg, query=q, position=m["pos"], impressions=m["impr"], clicks=m["clicks"],
                                 upper_bound_clicks=gain))
            e = expected(curve, m)
            if e and m["pos"] <= 10 and m["ctr"] < 0.6 * e:
                z = (e - m["ctr"]) / math.sqrt(e * (1 - e) / m["impr"])
                if z >= 2.5:
                    lowctr.append(dict(page=pg, query=q, position=m["pos"], impressions=m["impr"], ctr=m["ctr"],
                                       site_ctr_here=e, missed_clicks=m["impr"] * (e - m["ctr"])))
        near.sort(key=lambda d: -(d["upper_bound_clicks"] if d["upper_bound_clicks"] is not None else d["impressions"]))
        lowctr.sort(key=lambda d: -d["missed_clicks"])
        byq = collections.defaultdict(list)
        for (pg, q), m in PQ.items():
            byq[q].append((pg, m))
        weeks = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
        if nb and nb[0]["date"]:
            for r in nb:
                weeks[r["query"]][r["date"].isocalendar()[:2]][r["page"]] += r["impr"]
        for q, ps in byq.items():
            tot = sum(m["impr"] for _, m in ps)
            main_ps = sorted([(p, m) for p, m in ps if tot and m["impr"] / tot >= 0.15], key=lambda x: -x[1]["impr"])
            if tot < a.min_impr or len(main_ps) < 2:
                continue
            both_top = sum(1 for _, m in main_ps if m["pos"] and m["pos"] <= 10) >= 2
            lead = [max(w.items(), key=lambda x: x[1])[0] for _, w in sorted(weeks[q].items())] if q in weeks else []
            flips = sum(x != y for x, y in zip(lead, lead[1:])) if lead else None
            overlap.append(dict(query=q, impressions=tot, leader_changes_by_week=flips,
                                hint="both on page one: usually leave alone" if both_top else "candidate: compare intent before acting",
                                pages=[dict(page=p, impressions=m["impr"], clicks=m["clicks"], position=m["pos"]) for p, m in main_ps]))
        overlap.sort(key=lambda d: (d["hint"].startswith("both"), -(d["leader_changes_by_week"] or 0), -d["impressions"]))

    # one row per page; the largest single opportunity is used, never the sum, to avoid double counting
    opp = collections.defaultdict(lambda: collections.defaultdict(float))
    diag = {}
    for d in declines:
        opp[d["page"]]["recover_decline"] += d["lost_clicks"]; diag[d["page"]] = d["diagnosis"]
    for d in near:
        opp[d["page"]]["move_up"] += d["upper_bound_clicks"] or 0
    for d in lowctr:
        opp[d["page"]]["improve_snippet"] += d["missed_clicks"]
    ov_pages = {p["page"] for o in overlap if o["hint"].startswith("cand") for p in o["pages"]}
    queue = []
    for pg, o in opp.items():
        reason, clicks = max(o.items(), key=lambda x: x[1])
        if clicks < 1:
            continue
        queue.append(dict(page=pg, main_reason=reason, diagnosis=diag.get(pg, ""), max_clicks=round(clicks, 1),
                          also=";".join(sorted(k for k, x in o.items() if x >= 1 and k != reason)),
                          overlap_with_other_page="yes" if pg in ov_pages else ""))
    queue.sort(key=lambda r: -r["max_clicks"])

    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "findings.json"), "w", encoding="utf-8") as f:
        json.dump(dict(notes=notes, site=site, queue=queue, declines=declines, near_page_one=near,
                       low_ctr=lowctr, overlap=overlap), f, indent=1, ensure_ascii=False)
    with open(os.path.join(a.out, "queue.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, ["page", "main_reason", "diagnosis", "max_clicks", "also", "overlap_with_other_page"])
        w.writeheader()
        for r in queue:  # a leading = + @ would run as a formula in a spreadsheet
            w.writerow({k: ("'" + v if isinstance(v, str) and v[:1] in "=+@" and v else v) for k, v in r.items()})

    print("NOTES"); [print(" -", n) for n in notes]
    if site:
        print("SITE clicks %d -> %d" % (site["clicks_before"], site["clicks_now"]))
    print("COUNTS declines=%d near_page_one=%d low_ctr=%d overlap=%d" % (len(declines), len(near), len(lowctr), len(overlap)))
    print("TOP OF QUEUE (upper bounds, not forecasts)")
    for r in queue[:15]:
        print(" %-9s %-16s %-24s %s" % (r["max_clicks"], r["main_reason"], r["diagnosis"], r["page"]))
    print("Wrote %s/findings.json and queue.csv" % a.out)


if __name__ == "__main__":
    main()
