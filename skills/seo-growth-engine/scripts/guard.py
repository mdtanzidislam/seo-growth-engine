#!/usr/bin/env python3
"""Catch SEO breakage around site changes.

  guard.py snapshot --urls urls.txt --out before.json
  guard.py diff before.json after.json        exit code 2 when something critical changed
"""
import argparse, datetime as dt, json, re, sys, time, urllib.parse
from _common import Page, abs_link, die, fetch, norm_url

BLOCK = (401, 403, 429, 503)


def robots_rules(txt, agent="googlebot"):
    groups, agents, rules = [], [], []
    for line in txt.splitlines():
        line = line.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        k, v = [x.strip() for x in line.split(":", 1)]
        k = k.lower()
        if k == "user-agent":
            if rules:
                groups.append((agents, rules)); agents, rules = [], []
            agents.append(v.lower())
        elif k in ("allow", "disallow") and agents:
            rules.append((k, v))
    if agents:
        groups.append((agents, rules))
    own = [r for ag, rs in groups if agent in ag for r in rs]
    if any(agent in ag for ag, _ in groups):
        return own
    return [r for ag, rs in groups if "*" in ag for r in rs]


def robots_allowed(rules, path):
    best = (-1, True)  # longest match wins; allow wins a tie
    for k, v in rules:
        if not v:
            continue
        end = v.endswith("$")
        rx = ".*".join(re.escape(x) for x in (v[:-1] if end else v).split("*")) + ("$" if end else "")
        if re.match(rx, path):
            best = max(best, (len(v), k == "allow"))
    return best[1]


def ld_types(blocks):
    out, bad = set(), 0

    def walk(o):
        if isinstance(o, dict):
            t = o.get("@type")
            for x in (t if isinstance(t, list) else [t]):
                if isinstance(x, str):
                    out.add(x)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for b in blocks:
        try:
            walk(json.loads(b, strict=False))
        except ValueError:
            bad += 1
    return sorted(out), bad


def snap(url, robots, allow_private):
    r = fetch(url, allow_private)
    s = dict(status=r["status"], error=r["error"], final_url=norm_url(r["final_url"]), hops=len(r["hops"]))
    p0 = urllib.parse.urlsplit(r["final_url"])
    root = "%s://%s" % (p0.scheme, p0.netloc)
    if root not in robots:
        q = fetch(root + "/robots.txt", allow_private)
        # 404/410 means no rules; anything else unreadable is recorded as unknown, not as "allowed"
        robots[root] = robots_rules(q["body"]) if q["status"] == 200 else ([] if q["status"] in (404, 410) else None)
    rules = robots[root]
    s["robots_allowed"] = None if rules is None else robots_allowed(rules, (p0.path or "/") + ("?" + p0.query if p0.query else ""))
    if r["status"] != 200:
        return s
    p = Page(r["body"])
    directives = " ".join(p.meta.get("robots", []) + p.meta.get("googlebot", []) + [r["headers"].get("x-robots-tag", "")]).lower()
    links = [abs_link(p, r["final_url"], l["href"]) for l in p.links]
    types, bad = ld_types(p.jsonld)
    s.update(title=p.title or "", description=(p.meta.get("description") or [""])[0].strip(), h1=p.h1,
             canonical=norm_url(abs_link(p, r["final_url"], p.canonical[0])) if p.canonical else "",
             canonical_count=len(p.canonical), noindex=bool(re.search(r"\b(noindex|none)\b", directives)),
             nosnippet="nosnippet" in directives, schema=types, schema_errors=bad, hreflang=sorted(set(p.hreflang)),
             words=p.words(), internal_links=len({norm_url(l) for l in links if urllib.parse.urlsplit(l).netloc == p0.netloc}))
    return s


def compare(b, c):
    out = []
    add = lambda sev, what, x="", y="": out.append(dict(severity=sev, change=what, before=x, after=y))
    if b["status"] != 200:
        if c["status"] == 200:
            add("INFO", "page now loads; it did not in the baseline", b["status"] or b["error"], 200)
        else:
            add("UNVERIFIED", "no usable baseline for this page", b["status"] or b["error"], c["status"] or c["error"])
        return out
    if c["status"] != 200:
        if c["status"] in BLOCK or c["status"] == 0:
            add("UNVERIFIED", "could not read the page now; open it in a browser", 200, c["status"] or c["error"])
        else:
            add("CRITICAL", "page no longer returns 200", 200, c["status"])
        return out
    if c["final_url"] != b["final_url"]:
        add("CRITICAL", "page now ends at a different URL", b["final_url"], c["final_url"])
    if c["noindex"] and not b["noindex"]:
        add("CRITICAL", "noindex was added")
    if b["robots_allowed"] and c["robots_allowed"] is False:
        add("CRITICAL", "robots.txt now blocks Googlebot")
    if c["robots_allowed"] is None:
        add("UNVERIFIED", "robots.txt could not be read")
    if c["canonical"] != b["canonical"]:
        add("CRITICAL" if c["canonical"] and c["canonical"] != c["final_url"] else "REVIEW", "canonical changed", b["canonical"], c["canonical"])
    if c["canonical_count"] > 1 >= b["canonical_count"]:
        add("HIGH", "more than one canonical tag", b["canonical_count"], c["canonical_count"])
    if c["nosnippet"] and not b["nosnippet"]:
        add("HIGH", "nosnippet was added")
    for f in ("title", "description", "h1"):
        if b[f] != c[f]:
            add("HIGH" if b[f] and not c[f] and f != "description" else "REVIEW", f + (" is now missing" if not c[f] else " changed"), b[f], c[f])
    for f in ("schema", "hreflang"):
        gone = sorted(set(b[f]) - set(c[f]))
        if gone:
            add("HIGH", f + " removed", gone)
    if c["schema_errors"] > b["schema_errors"]:
        add("HIGH", "schema JSON no longer parses", b["schema_errors"], c["schema_errors"])
    if b["words"] >= 100 and c["words"] < 0.6 * b["words"]:
        add("HIGH", "over 40% of page text disappeared from the HTML", b["words"], c["words"])
    if b["internal_links"] >= 10 and c["internal_links"] < 0.6 * b["internal_links"]:
        add("REVIEW", "over 40% of internal links disappeared", b["internal_links"], c["internal_links"])
    if c["hops"] > b["hops"]:
        add("REVIEW", "more redirect hops", b["hops"], c["hops"])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("--urls", required=True, help="text file, one URL per line")
    s.add_argument("--out", required=True)
    s.add_argument("--delay", type=float, default=1.0)
    s.add_argument("--allow-private", action="store_true", help="for local or staging hosts you own")
    d = sub.add_parser("diff")
    d.add_argument("before"); d.add_argument("after"); d.add_argument("--json")
    a = ap.parse_args()
    if a.cmd == "snapshot":
        urls = list(dict.fromkeys(l.strip() for l in open(a.urls, encoding="utf-8-sig") if l.strip() and not l.startswith("#")))
        if not urls:
            die("no URLs in %s" % a.urls)
        robots, pages = {}, {}
        for i, u in enumerate(urls):
            if i:
                time.sleep(a.delay)
            pages[u] = snap(u, robots, a.allow_private)
            print("%s %s %s" % (pages[u]["status"] or "ERR", u, pages[u]["error"] or ""))
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(dict(taken=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), pages=pages), f, indent=1, ensure_ascii=False)
        bad = sum(p["status"] != 200 for p in pages.values())
        print("Saved %d pages; %d not readable" % (len(pages), bad))
        return
    b, c = (json.load(open(x, encoding="utf-8")) for x in (a.before, a.after))
    res = {}
    for u, x in b["pages"].items():
        r = compare(x, c["pages"][u]) if u in c["pages"] else [dict(severity="UNVERIFIED", change="missing from the new snapshot", before="", after="")]
        if r:
            res[u] = r
    order = ["CRITICAL", "HIGH", "UNVERIFIED", "REVIEW", "INFO"]
    flat = sorted(((order.index(f["severity"]), u, f) for u, fs in res.items() for f in fs), key=lambda x: (x[0], x[1]))
    print("Baseline %s | now %s | %d pages, %d with findings" % (b["taken"], c["taken"], len(b["pages"]), len(res)))
    for _, u, f in flat:
        print("%-10s %s\n           %s%s" % (f["severity"], u, f["change"], " | %s -> %s" % (f["before"], f["after"]) if f["before"] != "" or f["after"] != "" else ""))
    if a.json:
        json.dump(res, open(a.json, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    sys.exit(2 if any(o == 0 for o, _, _ in flat) else 0)


if __name__ == "__main__":
    main()
