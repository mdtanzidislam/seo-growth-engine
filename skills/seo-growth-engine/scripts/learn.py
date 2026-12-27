#!/usr/bin/env python3
"""The agent's memory: which sources to read next, what was learned, how strong the proof is.

  learn.py due --n 10                          sources to read today
  learn.py add findings.json                   store findings (a JSON array), graded by method
  learn.py checked S012 --result ok            ok | nothing-new | unreachable
  learn.py ask titles --site-type recipe       what is known, strongest proof first
  learn.py conflicts                           topics where results point different ways
  learn.py stats
Options before the command: --dir FOLDER with sources.json and knowledge.json (default: assets beside this script)

A finding needs: topic (list), claim (own words, under 300 characters), url, method, direction.
The grade comes from the method, never from how confident the source sounds:
  A official            Google or Bing states it (what they say, not proof of effect)
  B randomized, split-test, review, own-test
  C quasi-experiment, observational
  D case, report        one site, no control
  E opinion
"""
import argparse, collections, datetime as dt, json, os, re, sys, urllib.parse
from _common import die

GRADE = {"official": "A", "randomized": "B", "split-test": "B", "review": "B", "own-test": "B",
         "quasi-experiment": "C", "observational": "C", "case": "D", "report": "D", "opinion": "E"}
DIRS = ("positive", "negative", "neutral", "context", "do", "avoid")
OFFICIAL = ("google.com", "google", "bing.com", "microsoft.com", "schema.org", "w3.org")
USE = {"A": "follow as a rule", "B": "try, and measure on your own site", "C": "a hint: test on a few pages first",
       "D": "an idea only", "E": "do not act on this alone"}


def load(p):
    if not os.path.exists(p):
        die("missing %s" % p)
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save(p, rows):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n")
    os.replace(tmp, p)


def today():
    return dt.date.today()


def due(sources, day):
    out = []
    for s in sources:
        if s.get("fails", 0) >= 3:
            continue
        last = s.get("last_checked")
        late = (day - dt.date.fromisoformat(last)).days / s["every_days"] if last else 50 + 1 / s["every_days"]
        if late >= 1:
            out.append((0 if s["every_days"] == 1 else 1, -late, s))
    out.sort(key=lambda x: (x[0], x[1], x[2]["id"]))
    # take turns between kinds of source, so one kind cannot fill a day
    daily = [s for a, _, s in out if a == 0]
    by = collections.OrderedDict()
    for a, _, s in out:
        if a:
            by.setdefault(s["tier"], []).append(s)
    mix = []
    while any(by.values()):
        for k in by:
            if by[k]:
                mix.append(by[k].pop(0))
    return daily + mix


def host_ok(url, names):
    h = (urllib.parse.urlsplit(url).hostname or "").lower()
    return any(h == n or h.endswith("." + n) for n in names)


def check(k):
    for f in ("topic", "claim", "url", "method", "direction"):
        if not k.get(f):
            return "missing " + f
    if not isinstance(k["topic"], list) or not all(isinstance(t, str) and re.match(r"^[a-z0-9-]{2,30}$", t) for t in k["topic"]):
        return "topic must be a list of short lower-case words"
    if len(k["claim"]) > 300:
        return "claim is over 300 characters; state one thing in your own words"
    if k["method"] not in GRADE:
        return "method must be one of " + ", ".join(GRADE)
    if k["direction"] not in DIRS:
        return "direction must be one of " + ", ".join(DIRS)
    if not re.match(r"^https?://", k["url"]) and k["method"] != "own-test":
        return "url must be a web address"
    if k["method"] == "official" and not host_ok(k["url"], OFFICIAL):
        return "only the search engine's own site counts as official"
    if k["method"] in ("randomized", "split-test", "quasi-experiment", "observational") and not k.get("sample"):
        return "this method needs a sample; if the source gives none, use case or opinion"
    return None


def key(k):
    return (k["url"].split("#")[0].rstrip("/").lower(), re.sub(r"\W+", " ", k["claim"].lower()).strip())


def line(k):
    s = "[%s] %s" % (k["grade"], k["claim"])
    ex = [x for x in (k.get("effect"), k.get("sample") and "sample: " + str(k["sample"]), k.get("published")) if x]
    if ex:
        s += " (" + "; ".join(ex) + ")"
    if k.get("limits"):
        s += "\n      limits: " + k["limits"]
    if k.get("interest"):
        s += "\n      note: the publisher sells related tools or services"
    return s + "\n      " + k["url"]


def conflicts(know):
    t = collections.defaultdict(lambda: collections.defaultdict(list))
    for k in know:
        if k.get("status", "active") == "active" and k["grade"] in "BC" and k["direction"] in ("positive", "negative", "neutral"):
            for x in k["topic"]:
                t[x][k["direction"]].append(k["id"])
    return {x: {d: v for d, v in ds.items()} for x, ds in t.items() if ds.get("positive") and (ds.get("negative") or ds.get("neutral"))}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("due"); d.add_argument("--n", type=int, default=10)
    a = sub.add_parser("add"); a.add_argument("file")
    c = sub.add_parser("checked"); c.add_argument("id"); c.add_argument("--result", choices=["ok", "nothing-new", "unreachable"], default="ok")
    q = sub.add_parser("ask"); q.add_argument("topic"); q.add_argument("--site-type")
    sub.add_parser("conflicts"); sub.add_parser("stats")
    o = ap.parse_args()
    sp, kp = os.path.join(o.dir, "sources.json"), os.path.join(o.dir, "knowledge.json")
    src, know = load(sp), load(kp)
    if o.cmd == "due":
        for s in due(src, today())[:o.n]:
            print("%s  %-11s %s  %s" % (s["id"], s["tier"], s["name"], s["url"]))
    elif o.cmd == "checked":
        hit = [s for s in src if s["id"] == o.id]
        if not hit:
            die("no source %s" % o.id)
        s = hit[0]
        s["last_result"] = o.result
        s["fails"] = s.get("fails", 0) + 1 if o.result == "unreachable" else 0
        s["last_checked"] = today().isoformat()
        save(sp, src); print("ok", s["name"], "| retired after 3 failures" if s["fails"] >= 3 else "")
    elif o.cmd == "add":
        new = load(o.file)
        seen = {key(k) for k in know}
        n = max([int(k["id"][1:]) for k in know] or [0]); good = bad = dup = 0
        for k in (new if isinstance(new, list) else [new]):
            e = check(k)
            if e:
                bad += 1; print("REJECTED:", e, "|", str(k.get("claim"))[:80]); continue
            if key(k) in seen:
                dup += 1; continue
            seen.add(key(k)); n += 1
            k.update(id="K%05d" % n, grade=GRADE[k["method"]], learned=k.get("learned") or today().isoformat())
            know.append(k); good += 1
        save(kp, know); print("added %d, already known %d, rejected %d, total %d" % (good, dup, bad, len(know)))
        sys.exit(1 if bad else 0)
    elif o.cmd == "ask":
        want = o.topic.lower()
        hits = [k for k in know if k.get("status", "active") == "active" and (want in k["topic"] or re.search(r"\b%s" % re.escape(want), k["claim"].lower()))]
        hits.sort(key=lambda k: (0 if o.site_type and o.site_type in k["topic"] else 1, k["grade"], -int(re.sub(r"\D", "", k.get("published", ""))[:4] or 0)))
        if not hits:
            print("Nothing stored on %r. Say so, then research it." % o.topic); return
        print("%d findings on %s" % (len(hits), want))
        last = None
        for k in hits:
            if k["grade"] != last:
                last = k["grade"]; print("\n%s: %s" % (last, USE[last]))
            print("  " + line(k))
        x = conflicts(hits).get(want)
        if x:
            print("\nResults point different ways (" + ", ".join("%s %d" % (d, len(v)) for d, v in x.items()) + "). They may concern different changes: check whether any truly disagree, and if so present both.")
    elif o.cmd == "conflicts":
        for t, ds in sorted(conflicts(know).items()):
            print(t, "|", "; ".join("%s: %s" % (d, ", ".join(v)) for d, v in ds.items()))
    else:
        g = collections.Counter(k["grade"] for k in know)
        print("sources %d (read at least once: %d, retired: %d)" % (len(src), sum(bool(s["last_checked"]) for s in src), sum(s.get("fails", 0) >= 3 for s in src)))
        print("findings %d |" % len(know), " ".join("%s=%d" % (x, g[x]) for x in "ABCDE"))
        print("due today %d" % len(due(src, today())))


if __name__ == "__main__":
    main()
