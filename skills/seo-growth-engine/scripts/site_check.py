#!/usr/bin/env python3
"""Technical and internal-link check of your own site.

  site_check.py --sitemap https://example.com/sitemap_index.xml --home https://example.com/ --max 300
  site_check.py --urls urls.txt --home https://example.com/

Obeys robots.txt for Googlebot, waits between requests, stays on one host.
"""
import argparse, collections, json, re, time, urllib.parse
from _common import Page, abs_link, die, fetch, norm_url
from guard import ld_types, robots_allowed, robots_rules

SKIP_EXT = re.compile(r"\.(jpe?g|png|gif|webp|svg|pdf|zip|mp4|mp3|css|js|ico|xml|woff2?)$", re.I)
GENERIC = {"click here", "here", "read more", "more", "learn more", "this", "link", "continue reading"}


def sitemap_urls(url, allow_private, limit, notes):
    todo, seen, out = [url], set(), []
    while todo and len(seen) < 60:
        u = todo.pop(0)
        if u in seen:
            continue
        seen.add(u)
        r = fetch(u, allow_private)
        if r["status"] != 200:
            notes.append("Sitemap not readable: %s (%s)" % (u, r["status"] or r["error"])); continue
        locs = [x.strip().replace("&amp;", "&") for x in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</loc>", r["body"], re.S)]
        if "<sitemapindex" in r["body"]:
            todo += locs
        else:
            out += locs
    out = list(dict.fromkeys(norm_url(x) for x in out))
    if len(out) > limit:
        notes.append("Sitemap lists %d URLs; only %d were checked. Orphan results are therefore not final." % (len(out), limit))
    return out[:limit], len(out) > limit


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sitemap"); ap.add_argument("--urls"); ap.add_argument("--home", required=True)
    ap.add_argument("--max", type=int, default=300); ap.add_argument("--delay", type=float, default=1.0)
    ap.add_argument("--allow-private", action="store_true"); ap.add_argument("--out", default="site-check.json")
    a = ap.parse_args()
    if not a.sitemap and not a.urls:
        die("give --sitemap or --urls")
    notes, cut = [], False
    if a.sitemap:
        urls, cut = sitemap_urls(a.sitemap, a.allow_private, a.max, notes)
    else:
        urls = list(dict.fromkeys(norm_url(l) for l in open(a.urls, encoding="utf-8-sig") if l.strip() and not l.startswith("#")))
        cut, urls = len(urls) > a.max, urls[:a.max]
    if not urls:
        die("no URLs found. " + " ".join(notes))
    home = norm_url(a.home)
    host = urllib.parse.urlsplit(home).netloc
    other = [u for u in urls if urllib.parse.urlsplit(u).netloc != host]
    if other:
        notes.append("%d listed URLs are on another host than %s and were skipped, e.g. %s" % (len(other), host, other[0]))
    listed = [u for u in urls if urllib.parse.urlsplit(u).netloc == host]
    rb = fetch(urllib.parse.urljoin(home, "/robots.txt"), a.allow_private)
    if rb["status"] == 200:
        rules = robots_rules(rb["body"])
    elif rb["status"] in (404, 410):
        rules = []
    else:
        rules = []; notes.append("robots.txt could not be read (%s); blocking was not checked" % (rb["status"] or rb["error"]))

    issues = collections.defaultdict(list)
    pages, links = {}, {}
    queue = list(dict.fromkeys([home] + listed))
    for i, u in enumerate(queue):
        sp = urllib.parse.urlsplit(u)
        if not robots_allowed(rules, sp.path + ("?" + sp.query if sp.query else "")):
            issues["in_sitemap_but_blocked_by_robots"].append(u); continue
        if i:
            time.sleep(a.delay)
        r = fetch(u, a.allow_private)
        final = norm_url(r["final_url"])
        if r["status"] in (0, 401, 403, 429, 503):
            issues["could_not_read"].append("%s (%s)" % (u, r["status"] or r["error"])); continue
        if r["status"] != 200:
            issues["listed_page_error"].append("%s (%s)" % (u, r["status"])); continue
        if final != u:
            issues["listed_page_redirects"].append("%s -> %s" % (u, final))
        if "html" not in r["headers"].get("content-type", "html") or final in pages or urllib.parse.urlsplit(final).netloc != host:
            continue
        p = Page(r["body"])
        rob = " ".join(p.meta.get("robots", []) + p.meta.get("googlebot", []) + [r["headers"].get("x-robots-tag", "")]).lower()
        canon = norm_url(abs_link(p, r["final_url"], p.canonical[0])) if p.canonical else ""
        desc = (p.meta.get("description") or [""])[0].strip()
        types, bad = ld_types(p.jsonld)
        noindex = bool(re.search(r"\b(noindex|none)\b", rob))
        pages[final] = dict(title=p.title or "", description=desc, h1=p.h1, words=p.words(), schema=types, noindex=noindex, canonical=canon)
        if noindex: issues["listed_but_noindex"].append(final)
        if canon and canon != final: issues["canonical_points_elsewhere"].append("%s -> %s" % (final, canon))
        if len(p.canonical) > 1: issues["several_canonicals"].append(final)
        if not p.title: issues["title_missing"].append(final)
        if not desc: issues["description_missing"].append(final)
        if len(p.h1) != 1: issues["h1_missing" if not p.h1 else "several_h1"].append(final)
        if bad: issues["schema_does_not_parse"].append(final)
        L = {}
        for l in p.links:
            t = norm_url(abs_link(p, r["final_url"], l["href"]))
            q = urllib.parse.urlsplit(t)
            if q.scheme in ("http", "https") and q.netloc == host and not SKIP_EXT.search(q.path) and t != final:
                L.setdefault(t, " ".join(l["text"].split())[:100])
        links[final] = L

    for f in ("title", "description"):
        g = collections.defaultdict(list)
        for u, p in pages.items():
            if p[f] and not p["noindex"] and p["canonical"] in ("", u):
                g[p[f].lower()].append(u)
        for v in g.values():
            if len(v) > 1:
                issues["duplicate_" + f].append(v)

    # links that point at pages we did not fetch: test each target once
    src = collections.defaultdict(list)
    for s, L in links.items():
        for t in L:
            src[t].append(s)
    known = set(pages)
    test = sorted((t for t in src if t not in known), key=lambda t: -len(src[t]))
    if len(test) > a.max:
        notes.append("%d linked URLs were found outside the list; the %d most linked were tested." % (len(test), a.max))
    alias = {}
    for t in test[:a.max]:
        sp = urllib.parse.urlsplit(t)
        if not robots_allowed(rules, sp.path + ("?" + sp.query if sp.query else "")):
            continue
        time.sleep(a.delay)
        r = fetch(t, a.allow_private)
        row = dict(target=t, linked_from=len(src[t]), examples=src[t][:3])
        if r["status"] in (404, 410) or r["status"] >= 500 and r["status"] != 503:
            issues["broken_internal_link"].append(dict(row, status=r["status"]))
        elif r["hops"]:
            alias[t] = norm_url(r["final_url"])
            issues["internal_link_redirects"].append(dict(row, ends_at=alias[t], hops=len(r["hops"])))

    n = len(links)
    inl = collections.defaultdict(set)
    anchors = collections.defaultdict(collections.Counter)
    for s, L in links.items():
        for t, txt in L.items():
            t = alias.get(t, t)
            if t != s:
                inl[t].add(s)
                if txt: anchors[t][txt.lower()] += 1
    depth, todo = {home: 0}, [home]
    while todo:
        s = todo.pop(0)
        for t in links.get(s, {}):
            t = alias.get(t, t)
            if t in pages and t not in depth:
                depth[t] = depth[s] + 1; todo.append(t)
    if home not in links:
        notes.append("The home page could not be read, so click depth is not available.")
    for u, p in pages.items():
        p.update(inlinks=len(inl[u]), click_depth=depth.get(u), top_anchors=[x for x, _ in anchors[u].most_common(5)])
        if u == home or p["noindex"]:
            continue
        if p["inlinks"] == 0: issues["no_internal_links_found"].append(u)
        elif p["inlinks"] <= 2 and n >= 20: issues["only_1_or_2_internal_links"].append(u)
        if (p["click_depth"] or 0) > 4: issues["more_than_4_clicks_from_home"].append(u)
        if p["top_anchors"] and all(x in GENERIC for x in p["top_anchors"]): issues["only_generic_anchor_text"].append(u)
    if cut and issues.get("no_internal_links_found"):
        notes.append("Some pages were not crawled, so a page with no links found may still be linked from one of those.")

    json.dump(dict(notes=notes, issues=issues, pages=pages), open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for x in notes: print("NOTE", x)
    print("Read %d pages of %d requested" % (len(pages), len(queue)))
    for k, v in sorted(issues.items(), key=lambda x: -len(x[1])):
        print(" %-34s %d" % (k, len(v)))
    print("Wrote", a.out)


if __name__ == "__main__":
    main()
