#!/usr/bin/env python3
"""One next action, and a memory of what was done.

  next_action.py --site https://example.com [--state seo-state.json] [--ledger seo-ledger.jsonl]
                 [--diagnosis diagnosis.json] [--guard guard.json] [--site-check site-check.json] [--queue findings/findings.json]
  next_action.py --site https://example.com --done KEY      mark an action finished
  next_action.py --site https://example.com --skip KEY --reason "client said no"

Order: broken things, results that are due, measuring problems, sitewide causes, then the best page.
"""
import argparse, datetime as dt, json, os


def read(p, d):
    if not p or not os.path.exists(p):
        return d
    with open(p, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()] if p.endswith(".jsonl") else json.load(f)


def candidates(a, today):
    g = read(a.guard, {})
    for u, fs in g.items():
        for f in fs:
            if f["severity"] == "CRITICAL":
                yield "guard:%s:%s" % (u, f["change"]), "Fix now: %s on %s" % (f["change"], u), "A recent site change broke something search engines rely on.", "protect.md"
    d = read(a.diagnosis, {})
    for p in d.get("pages_gone", [])[:20]:
        yield "gone:" + p, "Find out why %s vanished from Google" % p, "It had real traffic and now has no impressions.", "technical.md"
    s = read(a.site_check, {}).get("issues", {})
    if s.get("in_sitemap_but_blocked_by_robots"):
        yield "robots", "Unblock or delist %d pages that robots.txt blocks" % len(s["in_sitemap_but_blocked_by_robots"]), "The sitemap asks for pages that robots.txt forbids.", "technical.md"
    if s.get("listed_but_noindex"):
        yield "noindex", "Check %d pages in the sitemap that say noindex" % len(s["listed_but_noindex"]), "If this is not intended, they cannot rank.", "technical.md"
    changes = read(a.ledger, [])
    for c in changes:
        due = dt.date.fromisoformat(c["date"]) + dt.timedelta(days=38)  # 7 days lag + 28 days + 3 for late data
        if due <= today and c["page"].startswith(a.site.rstrip("/")):
            yield "measure:%s:%s" % (c["page"], c["date"]), "Measure the %s on %s" % (c["type"], c["page"]), "It went live on %s, so the result can be read now." % c["date"], "prove.md"
    for c in d.get("causes", []):
        if c["cause"].startswith("GA4"):
            yield "ga4", "Repair GA4 tracking before judging traffic", c["why"], "sources.md"
    if s.get("broken_internal_link"):
        yield "broken", "Repair %d broken internal links" % len(s["broken_internal_link"]), "Start with the target linked from most pages.", "technical.md"
    recent = {c["page"] for c in changes if (today - dt.date.fromisoformat(c["date"])).days < 38}
    for q in read(a.queue, {}).get("queue", [])[:30]:
        if q["page"] in recent:
            continue  # still being measured: a second change would spoil the test
        yield "page:%s:%s" % (q["page"], q["main_reason"]), "Work on %s (%s)" % (q["page"], q["main_reason"].replace("_", " ")), \
            "Largest opportunity left, up to %s clicks%s." % (q["max_clicks"], "; diagnosis: " + q["diagnosis"].replace("_", " ") if q.get("diagnosis") else ""), "decide.md"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", required=True); ap.add_argument("--state", default="seo-state.json"); ap.add_argument("--ledger", default="seo-ledger.jsonl")
    for x in ("--diagnosis", "--guard", "--site-check", "--queue", "--done", "--skip"):
        ap.add_argument(x)
    ap.add_argument("--reason", default=""); ap.add_argument("--today")
    a = ap.parse_args()
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    st = read(a.state, {}); me = st.setdefault(a.site.rstrip("/"), dict(closed={}))
    if a.done or a.skip:
        me["closed"][a.done or a.skip] = dict(date=today.isoformat(), result="done" if a.done else "skipped", reason=a.reason)
        with open(a.state, "w", encoding="utf-8") as f:
            json.dump(st, f, indent=1, ensure_ascii=False)
        print("saved"); return
    left = [c for c in candidates(a, today) if c[0] not in me["closed"]]
    if not left:
        print("NOTHING DUE. Take a fresh reading of the data, or leave the site alone until the next result is due."); return
    k, what, why, ref = left[0]
    print("NEXT: %s\nWHY:  %s\nHOW:  references/%s\nKEY:  %s\n(%d more waiting)" % (what, why, ref, k, len(left) - 1))


if __name__ == "__main__":
    main()
