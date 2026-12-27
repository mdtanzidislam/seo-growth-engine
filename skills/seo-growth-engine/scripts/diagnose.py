#!/usr/bin/env python3
"""Why did clicks change? Splits the change into demand, ranking and result-page effects, then checks the
answer against GA4, Bing and the Search Console generative AI report.

  diagnose.py --now gsc-now.csv --before gsc-last-year.csv [--recent gsc-last-month.csv]
              [--ai ai.csv] [--ga4 ga4.csv] [--channels channels.csv] [--bing bing.csv] [--brand "acme"] [--json out.json]

--now/--before   Search Console rows with clicks, impressions, position. Page + query rows give the best split;
                 page rows work. Use the same weeks last year for --before.
--ai             page, impressions (and clicks) from the generative AI report, same dates as --now
--ga4            page, now, before: organic search sessions by landing page
--channels       channel, now, before: GA4 sessions by channel, or by source / medium to compare search engines
--bing           page (or query), now, before: Bing clicks
"""
import argparse, collections, json, math, random
from _common import die, norm_url, num, read_csv
from find_opportunities import agg, load


def fit_curve(rows):
    """CTR falls with position roughly as a power law. Fitted on this site's own earlier period."""
    b = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
    for m in rows:
        if m["pos"] and m["pos"] <= 30 and m["impr"] > 0:
            k = round(math.log(m["pos"]) * 4)
            b[k][0] += m["clicks"]; b[k][1] += m["impr"]; b[k][2] += math.log(m["pos"]) * m["impr"]
    pts = [(v[2] / v[1], math.log(v[0] / v[1]), v[0]) for v in b.values() if v[0] >= 5]
    if len(pts) < 3 or sum(p[2] for p in pts) < 200:
        return None
    w = sum(p[2] for p in pts); mx = sum(p[0] * p[2] for p in pts) / w; my = sum(p[1] * p[2] for p in pts) / w
    sxx = sum(p[2] * (p[0] - mx) ** 2 for p in pts)
    if sxx == 0:
        return None
    return max(0.2, min(2.5, -sum(p[2] * (p[0] - mx) * (p[1] - my) for p in pts) / sxx))


def pairs(path, name):
    h, rows = read_csv(path)
    hl = [x.strip().lower() for x in h]
    try:
        n, b = hl.index("now"), hl.index("before")
    except ValueError:
        die("%s needs a name column plus columns called now and before" % name)
    k = next(i for i in range(len(hl)) if i not in (n, b))
    out = collections.defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        if len(r) > max(k, n, b):
            out[r[k].strip()][0] += num(r[n]); out[r[k].strip()][1] += num(r[b])
    return dict(out)


def path_of(u):
    p = norm_url(u)
    p = p.split("://", 1)[1] if "://" in p else p
    p = "/" + p.split("/", 1)[1] if "/" in p and not p.startswith("/") else p
    return p.split("?")[0].rstrip("/").lower() or "/"


def pct(now, before):
    return None if not before else now / before - 1


def show(x):
    return "n/a" if x is None else "%+.0f%%" % (100 * x)


def median(v):
    v = sorted(v); n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for x in ("--now", "--before"):
        ap.add_argument(x, required=True)
    for x in ("--recent", "--ai", "--ga4", "--channels", "--bing", "--json"):
        ap.add_argument(x)
    ap.add_argument("--brand", default="")
    a = ap.parse_args()
    now, _ = load(a.now); old, _ = load(a.before)
    if not now or not old:
        die("both periods need rows")
    pq = now[0]["query"] is not None and now[0]["page"] is not None
    keys = ("page", "query") if pq else (("page",) if now[0]["page"] is not None else ("query",))
    N, O = agg(now, *keys), agg(old, *keys)
    tn, to = sum(m["clicks"] for m in N.values()), sum(m["clicks"] for m in O.values())
    out = dict(clicks_now=tn, clicks_before=to, change=pct(tn, to), notes=[], causes=[], checks={})
    note = out["notes"].append
    if to < 200:
        note("Fewer than 200 clicks before. The split below is unstable.")
    note("Rows used: %s. %s" % (" + ".join(keys), "Query rows leave out rare queries." if "query" in keys else
         "Average position of a page mixes many queries, so the ranking and result-page parts are rough. Page + query rows are better."))
    brand = [b.strip().lower() for b in a.brand.split(",") if b.strip()]
    fitrows = [m for k, m in O.items() if not (brand and "query" in keys and any(b in (k[-1] or "") for b in brand))]
    slope = fit_curve(fitrows)
    if slope is None:
        slope = 1.0
        note("Too little earlier data to learn how this site's CTR falls with position; a plain 1/position curve was used.")
    out["ctr_slope"] = round(slope, 2)

    # exact split: demand + ranking + result page = change
    zero = dict(clicks=0.0, impr=0.0, ctr=0.0, pos=None)
    parts, per = collections.Counter(), collections.defaultdict(collections.Counter)
    # A page that sinks is also shown less, and that is a ranking loss, not falling demand. Rows that kept
    # their position show how far demand itself moved; what sinking rows lost beyond that goes to ranking.
    worse = lambda n, o: bool(n["pos"] and o["pos"] and n["pos"] >= 1.25 * o["pos"] and n["pos"] - o["pos"] >= 1)
    held = [math.log(N[k]["impr"] / o["impr"]) for k, o in O.items() if k in N and o["impr"] >= 200 and N[k]["impr"] > 0
            and N[k]["pos"] and o["pos"] and 0.8 <= N[k]["pos"] / o["pos"] <= 1.25]
    base = min(0.0, median(held)) if len(held) >= 8 else 0.0
    if len(held) >= 8:
        out["checks"]["impressions_where_position_held"] = math.exp(median(held)) - 1
    moved = 0.0
    for k in set(N) | set(O):
        n, o = N.get(k, zero), O.get(k, zero)
        d = n["clicks"] - o["clicks"]
        pg = k[0]
        if o["impr"] == 0:
            x = dict(new=d)
        elif n["impr"] == 0:
            x = dict(disappeared=d)
        else:
            demand = (n["impr"] - o["impr"]) * o["ctr"]
            move = (n["pos"] / o["pos"]) ** -slope if n["pos"] and o["pos"] else 1.0
            should = min(1.0, o["ctr"] * move)
            rank = n["impr"] * (should - o["ctr"])
            rest = d - demand - rank
            if demand < 0 and worse(n, o):
                shown = max(n["impr"], o["impr"] * math.exp(base))  # what demand alone would have left
                sunk = (n["impr"] - shown) * o["ctr"]
                demand -= sunk; rank += sunk; moved += sunk
            x = dict(demand=demand, ranking=rank, result_page=rest)
        for p, v in x.items():
            parts[p] += v; per[pg][p] += v
        per[pg]["clicks_now"] += n["clicks"]; per[pg]["clicks_before"] += o["clicks"]
    out["split"] = {k: round(v, 1) for k, v in parts.items()}
    if moved < -0.05 * max(to, 1):
        note("%d of the lost clicks come from pages that sank and were therefore shown less. They are counted as ranking. %s" % (-moved,
             "Rows that kept their position moved %s in impressions, which was used as the demand change." % show(math.exp(median(held)) - 1) if len(held) >= 8 else
             "Too few rows kept their position to measure demand on its own, so check Google Trends."))

    # pages that vanished completely, with enough earlier clicks to matter
    if "page" in keys:
        PN, PO = agg(now, "page"), agg(old, "page")
        gone = sorted((k[0] for k, o in PO.items() if o["clicks"] >= 30 and PN.get(k, zero)["impr"] == 0), key=lambda p: -PO[(p,)]["clicks"])
        out["pages_gone"] = gone
        if gone:
            out["causes"].append(dict(cause="pages missing from search", clicks=-sum(PO[(p,)]["clicks"] for p in gone), confidence="high",
                why="%d pages with real traffic have no impressions now" % len(gone), pages=gone[:50], settle="Check status, noindex, canonical, robots and redirects of each."))

    if a.recent:
        rc, _ = load(a.recent, need_impr=False); r = pct(tn, sum(x["clicks"] for x in rc)); y = out["change"]
        out["checks"]["against_recent_period"] = r
        if r is not None and y is not None and r > -0.05 and y < -0.15:
            note("Against the recent period clicks look fine (%s), against last year they are down (%s). The season hides the loss." % (show(r), show(y)))
        elif r is not None and y is not None and r < -0.15 and y > -0.1:
            note("Clicks fell against the recent period (%s) but not against last year (%s). This looks seasonal." % (show(r), show(y)))

    # ---- AI answers: did exposed pages lose more CTR than barely exposed ones?
    ai_note = None
    if a.ai:
        if "page" not in keys:
            die("--ai needs page rows in --now and --before")
        ar, _ = load(a.ai, need_clicks=False)
        A = agg(ar, "page"); rows = []
        for k, n in PN.items():
            o = PO.get(k)
            if not o or o["clicks"] < 20 or o["impr"] < 200 or n["impr"] < 200:
                continue
            q = per[k[0]]; kept = q["clicks_now"]; exp = kept - q["result_page"]  # clicks if CTR for its position had held
            rows.append((min(1.0, A.get(k, zero)["impr"] / n["impr"]), math.log((kept + 1) / (max(exp, 0) + 1)), k[0]))
        rows.sort()
        t = len(rows) // 3
        if t >= 8 and rows[-t][0] >= 2 * rows[t - 1][0] + 0.02:
            lo, hi = [r[1] for r in rows[:t]], [r[1] for r in rows[-t:]]
            diff = median(hi) - median(lo)
            rnd, pool, hit = random.Random(7), lo + hi, 0
            for _ in range(2000):
                rnd.shuffle(pool)
                hit += median(pool[:t]) - median(pool[t:]) <= diff
            p = (hit + 1) / 2001
            ai_note = dict(pages_each=t, least_exposed_ctr_change=math.exp(median(lo)) - 1, most_exposed_ctr_change=math.exp(median(hi)) - 1, chance=round(p, 3))
            out["checks"]["ai_exposure"] = ai_note
            ai_note["reading"] = ("exposed pages lost clearly more" if p <= 0.05 and diff < -0.1 else "no clear difference")
        else:
            note("AI comparison skipped: it needs at least 24 pages with traffic and a clear gap in AI exposure.")

    # ---- GA4: is the drop real, or a measuring problem?
    if a.ga4:
        g = pairs(a.ga4, "--ga4"); gn, gb = sum(v[0] for v in g.values()), sum(v[1] for v in g.values())
        out["checks"]["ga4_organic"] = c = pct(gn, gb)
        S = {path_of(k[0]): m["clicks"] for k, m in agg(now, "page").items()} if "page" in keys else {}
        SB = {path_of(k[0]): m["clicks"] for k, m in agg(old, "page").items()} if "page" in keys else {}
        # dark = GA4 shows under a quarter of the visits it should, given how Google clicks to the same page moved
        dark = sorted(k for k, v in g.items() if v[1] >= 30 and S.get(path_of(k), 0) >= 30 and
                      v[0] <= 0.25 * v[1] * min(1.0, S[path_of(k)] / max(SB.get(path_of(k), 0), 1)))
        gap = c - out["change"] if c is not None and out["change"] is not None else None
        if dark or (gap is not None and gap <= -0.2):
            out["causes"].append(dict(cause="GA4 is losing visits it should record", clicks=None, confidence="high" if dark else "medium",
                why="GA4 organic %s against Search Console %s%s" % (show(c), show(out["change"]), "; %d pages still get Google clicks but almost no GA4 sessions: %s" % (len(dark), ", ".join(dark[:8])) if dark else ""),
                settle="Check the tag, consent banner and template on the affected pages. This part is a measuring fault, not an SEO loss.", pages=dark[:50]))
        if gap is not None and gap >= 0.2:
            note("GA4 organic (%s) fell much less than Search Console (%s). Check that both cover the same site, dates and search engines, and whether channel rules changed." % (show(c), show(out["change"])))
        elif gap is not None and gap > -0.2:
            note("Overall GA4 moved with Search Console (%s and %s), so the change is not just a measuring fault." % (show(c), show(out["change"])))
    if a.channels:
        ch = pairs(a.channels, "--channels")
        org = [v for k, v in ch.items() if "organic search" in k.lower()]
        rest = [v for k, v in ch.items() if "organic search" not in k.lower()]
        if org and rest:
            r, o = pct(sum(v[0] for v in rest), sum(v[1] for v in rest)), pct(sum(v[0] for v in org), sum(v[1] for v in org))
            out["checks"]["other_channels"] = r
            if r is not None and o is not None and r <= -0.2 and o <= -0.2:
                note("Every channel fell (organic %s, others %s). Look for tracking, outage or demand before blaming search." % (show(o), show(r)))

        eng = {k: v for k, v in ch.items() if k.lower().endswith("/ organic")}
        gg = [v for k, v in eng.items() if k.lower().startswith("google")]
        ot = [v for k, v in eng.items() if not k.lower().startswith("google")]
        if gg and ot and sum(v[1] for v in ot) >= 100:
            g1, o1 = pct(sum(v[0] for v in gg), sum(v[1] for v in gg)), pct(sum(v[0] for v in ot), sum(v[1] for v in ot))
            out["checks"]["engines"] = dict(google=g1, others=o1)
            if g1 is not None and g1 <= -0.15:
                note("Search engines in GA4: Google %s, all others together %s. %s" % (show(g1), show(o1),
                     "Only Google moved much, so look at Google first." if o1 >= g1 / 3 else
                     "All fell alike, so look at the site, demand or season before blaming Google." if o1 <= 0.7 * g1 else
                     "Part of the loss is shared by every engine; the rest is specific to Google."))

    # ---- Bing: is it Google only?
    if a.bing:
        b = pairs(a.bing, "--bing"); bn, bb = sum(v[0] for v in b.values()), sum(v[1] for v in b.values())
        out["checks"]["bing"] = c = pct(bn, bb)
        if bb < 100:
            note("Bing had only %d clicks before; too few to compare." % bb)
        elif c is not None and out["change"] is not None and out["change"] <= -0.15:
            if c >= out["change"] / 3:
                note("Bing held up (%s) while Google fell (%s). That points away from falling demand or a broken site and toward Google itself." % (show(c), show(out["change"])))
            elif c <= out["change"] * 0.7:
                note("Bing fell too (%s). Demand, season or a site problem is more likely than something only Google did." % show(c))
            else:
                note("Bing fell as well (%s), but less than Google (%s). Part of the loss is shared by all search engines; the rest is specific to Google." % (show(c), show(out["change"])))

    # ---- causes come from the pages that lost, so gains elsewhere cannot hide a loss
    drops = sorted(((p, v) for p, v in per.items() if v["clicks_now"] < v["clicks_before"]), key=lambda x: x[1]["clicks_now"] - x[1]["clicks_before"])
    main_of = lambda v: min(("demand", "ranking", "result_page", "disappeared"), key=lambda k: v[k])
    real = [(p, v) for p, v in drops if v["clicks_before"] - v["clicks_now"] >= max(20, 0.1 * v["clicks_before"])]
    lost = sum(v["clicks_before"] - v["clicks_now"] for _, v in real)
    out["lost_on_losing_pages"] = round(lost)
    text = dict(demand=("fewer impressions", "These pages are shown less often, and their average position did not clearly worsen. It can be demand, or queries that dropped out.",
                        "Compare Google Trends for the topics, and look for queries that vanished."),
                ranking=("lower rankings", "Positions got worse, so the pages are clicked less and shown less.",
                         "Look at who moved above, and whether a Google update overlaps the dates."),
                disappeared=("queries or pages no longer shown", "Rows that had clicks before are absent now.",
                             "Check indexing first, then whether only small queries dropped out."),
                result_page=("fewer clicks at the same position", "The pages rank where they did, or better, and still get fewer clicks.",
                             "Open the live results for the top queries and note AI answers, ads and other features."))
    gone = set(out.get("pages_gone", []))
    for k, (nm, why, settle) in text.items():
        grp = [(p, v) for p, v in real if main_of(v) == k and p not in gone]
        loss = sum(v["clicks_before"] - v["clicks_now"] for _, v in grp)
        if not grp or loss < 0.05 * lost:
            continue
        conf = "medium" if pq else "low"
        if k == "result_page" and ai_note:
            if ai_note["reading"].startswith("exposed"):
                nm = "fewer clicks at the same position, linked to AI answers"
                why += " Across the site, the pages most shown in AI features moved %s in CTR for their position; the least shown moved %s." % (
                    show(ai_note["most_exposed_ctr_change"]), show(ai_note["least_exposed_ctr_change"]))
            else:
                why += " Pages much shown in AI features did not lose more than others, so AI answers are not supported as the main cause."
        out["causes"].append(dict(cause=nm, clicks=-round(loss), confidence=conf, why=why, settle=settle, page_count=len(grp), pages=[p for p, _ in grp[:50]]))
    out["causes"].sort(key=lambda c: (c["clicks"] is None, c["clicks"] or 0))
    out["pages"] = [dict(page=p, before=v["clicks_before"], now=v["clicks_now"], main=main_of(v),
                         **{k: round(v[k]) for k in ("demand", "ranking", "result_page", "disappeared", "new")}) for p, v in drops[:50]]

    print("CLICKS %d -> %d (%s)" % (to, tn, show(out["change"])))
    print("NET SPLIT  " + "  ".join("%s %+d" % (k, v) for k, v in sorted(parts.items(), key=lambda x: x[1])))
    print("LIKELY CAUSES by losing pages (%d clicks lost there; gains elsewhere are not netted)" % lost if out["causes"] else "No loss large enough to explain.")
    for c in out["causes"]:
        print(" - %s%s, confidence %s\n     %s\n     To settle it: %s" % (c["cause"], "" if c["clicks"] is None else " (%d clicks%s)" % (c["clicks"], ", %d pages" % len(c["pages"]) if c.get("pages") else ""), c["confidence"], c["why"], c["settle"]))
        if c.get("pages"):
            print("     Pages: " + ", ".join(path_of(p) for p in c["pages"][:6]) + (" ..." if len(c["pages"]) > 6 else ""))
    print("NOTES"); [print(" -", n) for n in out["notes"]]
    print("TOP LOSING PAGES")
    for p in out["pages"][:12]:
        print(" %6d -> %-6d %-12s %s" % (p["before"], p["now"], p["main"], p["page"]))
    if a.json:
        json.dump(out, open(a.json, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
