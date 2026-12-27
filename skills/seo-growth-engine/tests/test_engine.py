"""Run: python3 tests/test_engine.py   (no network, no installs)"""
import csv, datetime as dt, http.server, json, os, random, subprocess, sys, tempfile, threading, unittest, warnings
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, S)
import guard  # noqa: E402
from _common import fetch  # noqa: E402


def run(name, *args, ok=(0,)):
    r = subprocess.run([sys.executable, os.path.join(S, name), *map(str, args)], capture_output=True, text=True)
    assert r.returncode in ok, r.stdout + r.stderr
    return r.stdout


def write(path, head, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(head); w.writerows(rows)


class T(unittest.TestCase):
    def setUp(self):
        warnings.simplefilter("ignore", ResourceWarning)
        self.t = tempfile.TemporaryDirectory(); self.d = self.t.name

    def tearDown(self):
        self.t.cleanup()

    def p(self, n):
        return os.path.join(self.d, n)

    def test_find_opportunities(self):
        H, U = ["page", "query", "clicks", "impressions", "ctr", "position"], "https://e.com/%s/"
        now, old = [], []
        for i in range(12):  # healthy pages at position 3, CTR 10%
            for x in (now, old):
                x.append([U % ("ok%d" % i), "ok %d" % i, 100, "1,000", "10%", 3])
        old += [[U % "rank", "rank", 200, 2000, "10%", 3]]; now += [[U % "rank", "rank", 40, 1800, "2.2%", 9]]
        old += [[U % "demand", "demand", 200, 2000, "10%", 3]]; now += [[U % "demand", "demand", 80, 800, "10%", 3]]
        old += [[U % "ctr", "ctr", 200, 2000, "10%", 3]]; now += [[U % "ctr", "ctr", 60, 2000, "3%", 3]]
        old += [[U % "gone", "gone", 90, 900, "10%", 3]]
        for x in (now, old):
            x += [[U % "a", "same", 5, 600, "", 14], [U % "b", "same", 5, 500, "", 16]]
        write(self.p("n.csv"), H, now); write(self.p("o.csv"), H, old)
        run("find_opportunities.py", "--current", self.p("n.csv"), "--previous", self.p("o.csv"), "--out", self.p("f"))
        f = json.load(open(self.p("f/findings.json")))
        got = {x["page"].split("/")[3]: x["diagnosis"] for x in f["declines"]}
        self.assertEqual(got, {"rank": "ranking_loss", "demand": "demand_or_coverage_loss", "ctr": "click_loss", "gone": "gone"})
        self.assertEqual([x["query"] for x in f["overlap"]], ["same"])
        self.assertIn("ctr", [x["query"] for x in f["low_ctr"]])
        self.assertEqual(f["queue"][0]["page"], U % "rank")

    def test_compare_export(self):
        write(self.p("c.csv"), ["Top pages", "12/1/26 - 12/28/26 Clicks", "11/3/26 - 11/30/26 Clicks", "12/1/26 - 12/28/26 Impressions",
              "11/3/26 - 11/30/26 Impressions", "12/1/26 - 12/28/26 CTR", "11/3/26 - 11/30/26 CTR", "12/1/26 - 12/28/26 Position", "11/3/26 - 11/30/26 Position"],
              [["https://e.com/x/", 50, 100, 1000, 1000, "5%", "10%", 6.0, 3.0]])
        run("find_opportunities.py", "--current", self.p("c.csv"), "--out", self.p("f"))
        f = json.load(open(self.p("f/findings.json")))
        self.assertEqual((f["declines"][0]["lost_clicks"], f["declines"][0]["diagnosis"]), (50, "ranking_loss"))

    def test_prove(self):
        random.seed(4)
        start, rows = dt.date(2026, 1, 1), []
        for i in range(41):
            for d in range(100):
                m = 0.6 if d >= 50 else 1  # the whole site falls 40%
                if i == 0 and d >= 50: m = 1.0   # changed page holds: a real win
                if i == 1 and d >= 50: m = 0.6   # changed page follows the site: nothing
                if i == 2 and d >= 50: m = 0.2   # changed page falls further
                rows.append(["https://e.com/%d/" % i, start + dt.timedelta(d), max(0, round(random.gauss(20 * m, 2)))])
        write(self.p("d.csv"), ["page", "date", "clicks"], rows); L = self.p("l.jsonl")
        for i, day in ((0, 50), (1, 50), (2, 50), (3, 95)):
            run("prove.py", "--ledger", L, "log", "--page", "https://e.com/%d/" % i, "--date", start + dt.timedelta(day), "--type", "refresh", "--what", "x")
        run("prove.py", "--ledger", L, "measure", "--data", self.p("d.csv"), "--json", self.p("o.json"))
        self.assertEqual([x["verdict"] for x in json.load(open(self.p("o.json")))], ["likely helped", "no clear effect", "likely hurt", "too early"])

    def test_prove_bounce_back_is_not_a_win(self):
        rnd, d0, rows = random.Random(3), dt.date(2026, 1, 1), []
        for i in range(40):
            for d in range(120):
                m = 20.0
                if i == 0 and 45 <= d < 73: m = 11      # dipped just before the change, then came back
                if i == 1 and d >= 78: m = 32           # really better
                rows.append(["https://e.com/p%d/" % i, (d0 + dt.timedelta(d)).isoformat(), max(0, round(rnd.gauss(m, m ** .5)))])
        write(self.p("d.csv"), ["page", "date", "clicks"], rows)
        with open(self.p("l"), "w") as f:
            for i in (0, 1): f.write(json.dumps(dict(page="https://e.com/p%d/" % i, date=(d0 + dt.timedelta(73)).isoformat(), type="refresh", what="x")) + "\n")
        run("prove.py", "--ledger", self.p("l"), "measure", "--data", self.p("d.csv"), "--json", self.p("o.json"))
        a, b = json.load(open(self.p("o.json")))
        self.assertEqual((a["verdict"], b["verdict"]), ("no clear effect", "likely helped")); self.assertIn("dipped", a["note"])

    def test_guard_end_to_end(self):
        state = {"v": 0}
        good = ('<title>T</title><meta name="description" content="d"><link rel="canonical" href="/p"><h1>H</h1>'
                '<script type="application/ld+json">{"@type":"Article"}</script>' + "word " * 200)
        bad = '<title>T</title><meta name="robots" content="noindex,follow"><link rel="canonical" href="https://staging.e.com/p"><h1>H</h1>' + "word " * 20

        class Hd(http.server.BaseHTTPRequestHandler):
            def do_GET(s):
                if s.path == "/robots.txt":
                    code, body = 200, "User-agent: *\nDisallow: /p\nAllow: /p" if not state["v"] else "User-agent: *\nDisallow: /p"
                elif s.path == "/blocked":
                    code, body = (403 if state["v"] else 200), good
                else:
                    code, body = 200, bad if state["v"] else good
                s.send_response(code); s.send_header("Content-Type", "text/html; charset=utf-8"); s.end_headers(); s.wfile.write(body.encode())
            def log_message(s, *a): pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Hd); threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:%d" % srv.server_port
        old = os.environ.get("no_proxy"); os.environ["no_proxy"] = os.environ["NO_PROXY"] = "127.0.0.1"
        try:
            open(self.p("u.txt"), "w").write("%s/p\n%s/blocked\n" % (base, base))
            for v in (0, 1):
                state["v"] = v
                run("guard.py", "snapshot", "--urls", self.p("u.txt"), "--out", self.p("%d.json" % v), "--delay", 0, "--allow-private")
            run("guard.py", "diff", self.p("0.json"), self.p("1.json"), "--json", self.p("r.json"), ok=(2,))
            run("guard.py", "diff", self.p("0.json"), self.p("0.json"))
        finally:
            srv.shutdown()
            if old is not None: os.environ["no_proxy"] = os.environ["NO_PROXY"] = old
        r = json.load(open(self.p("r.json")))
        crit = {f["change"] for f in r[base + "/p"] if f["severity"] == "CRITICAL"}
        self.assertEqual(crit, {"noindex was added", "robots.txt now blocks Googlebot", "canonical changed"})
        self.assertTrue({"schema removed", "description is now missing"} <= {f["change"] for f in r[base + "/p"]})
        self.assertEqual(r[base + "/blocked"][0]["severity"], "UNVERIFIED")

    def test_robots(self):
        R = guard.robots_rules("User-agent: *\nDisallow: /\n\nUser-agent: Googlebot\nDisallow: /x*.pdf$\nDisallow: /a\nAllow: /a/b")
        self.assertEqual([guard.robots_allowed(R, x) for x in ("/", "/x1.pdf", "/x1.pdf?z", "/a/c", "/a/b/c")], [True, False, True, False, True])

    def test_site_check(self):
        head = '<title>%s</title><meta name="description" content="%s"><h1>x</h1>'
        site = {"/": head % ("Home", "h") + '<a href="/a">good a</a><a href="/old">b page</a><a href="/dead">dead</a>',
                "/a": head % ("Same", "a") + '<a href="/">home</a>', "/b": head % ("Same", "b"),
                "/orphan": head % ("Orphan", "o") + '<meta name="robots" content="noindex">', "/lost": head % ("Lost", "l")}

        class Hd(http.server.BaseHTTPRequestHandler):
            def do_GET(s):
                code, body, ct = 200, site.get(s.path), "text/html; charset=utf-8"
                if s.path == "/robots.txt": body = "User-agent: *\nDisallow: /private"
                elif s.path == "/map.xml":
                    ct, body = "application/xml", "<urlset>" + "".join("<url><loc>%s%s</loc></url>" % (base, x) for x in ("/", "/a", "/b", "/orphan", "/lost", "/private")) + "</urlset>"
                elif s.path == "/old": code, body = 301, ""
                elif body is None: code, body = 404, "no"
                s.send_response(code); s.send_header("Content-Type", ct)
                if code == 301: s.send_header("Location", "/b")
                s.end_headers(); s.wfile.write(body.encode())
            def log_message(s, *a): pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Hd); threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:%d" % srv.server_port
        os.environ["no_proxy"] = os.environ["NO_PROXY"] = "127.0.0.1"
        run("site_check.py", "--sitemap", base + "/map.xml", "--home", base + "/", "--delay", 0, "--allow-private", "--out", self.p("s.json"))
        srv.shutdown()
        r = json.load(open(self.p("s.json"))); I = r["issues"]
        self.assertEqual(I["no_internal_links_found"], [base + "/lost"])
        self.assertEqual(I["listed_but_noindex"], [base + "/orphan"])
        self.assertEqual(I["in_sitemap_but_blocked_by_robots"], [base + "/private"])
        self.assertEqual([x["target"] for x in I["broken_internal_link"]], [base + "/dead"])
        self.assertEqual(I["internal_link_redirects"][0]["ends_at"], base + "/b")
        self.assertEqual(I["duplicate_title"], [[base + "/a", base + "/b"]])
        self.assertEqual(r["pages"][base + "/b"]["inlinks"], 1)

    def test_ingest(self):
        open(self.p("c.txt"), "w").write("/a/|2,504|14784|94642|312788|5.4|6.4\n/b/|0|10|0|500|0|7\n")
        run("ingest.py", self.p("c.txt"), "--out", self.p("n.csv"), "--previous-out", self.p("o.csv"), "--prefix", "https://e.com")
        n = list(csv.DictReader(open(self.p("n.csv"))))
        self.assertEqual([(r["page"], r["clicks"], r["position"]) for r in n], [("https://e.com/a/", "2504", "5.4")])
        self.assertEqual(len(list(csv.DictReader(open(self.p("o.csv"))))), 2)
        open(self.p("q.txt"), "w").write("a|b recipe|5|50|2.0\n")
        run("ingest.py", self.p("q.txt") + "::https://e.com/a/", "--out", self.p("q.csv"))
        self.assertEqual(next(csv.DictReader(open(self.p("q.csv"))))["query"], "a|b recipe")
        open(self.p("x.txt"), "w").write("/a/|500|5|3\n" * 5)  # clicks above impressions: a misread
        run("ingest.py", self.p("x.txt"), "--out", self.p("x.csv"), ok=(1,))

    def test_learn(self):
        import shutil
        for n in ("sources.json", "knowledge.json"):
            shutil.copy(os.path.join(S, "..", "assets", n), self.p(n))
        src = json.load(open(self.p("sources.json"))); before = len(json.load(open(self.p("knowledge.json"))))
        self.assertGreaterEqual(len(src), 100); self.assertEqual(len({x["url"] for x in src}), len(src))
        L = lambda *a, **k: run("learn.py", "--dir", self.d, *a, **k)
        first = L("due", "--n", "8").splitlines()
        self.assertEqual(len(first), 8); self.assertGreaterEqual(len({l.split()[1] for l in first}), 5)
        sid = first[5].split()[0]; L("checked", sid)
        self.assertNotIn(sid, L("due", "--n", "500"))
        ok = dict(topic=["titles"], claim="Shorter titles helped.", url="https://x.com/1", method="split-test", direction="positive", sample="one site")
        json.dump([ok, ok, dict(ok, claim="Official?", method="official"), dict(ok, claim="No sample", sample="")], open(self.p("f.json"), "w"))
        out = L("add", self.p("f.json"), ok=(1,))
        self.assertIn("added 1, already known 1, rejected 2, total %d" % (before + 1), out)
        ask = L("ask", "schema"); self.assertIn("[A]" if "[A]" in ask else "[B]", ask)
        self.assertIn("eeat", L("conflicts"))

    def world(self, ai=True):
        """60 pages. A third are heavily shown in AI answers. Rows are page + query."""
        random.seed(3); now, old, A = [], [], []
        ctr = {1: .28, 2: .15, 3: .10, 4: .07, 5: .055, 6: .045, 7: .035, 8: .03, 9: .025, 10: .02}
        for i in range(60):
            u, share = "https://e.com/p%d/" % i, (0.7 if i < 20 else 0.2 if i < 40 else 0.01)
            for q in range(3):
                p = random.randint(1, 8); im = random.randint(1500, 6000)
                old.append([u, "q%d-%d" % (i, q), round(im * ctr[p]), im, p])
                hit = (1 - 0.6 * share) if ai else 1
                p2 = min(10, p + (4 if i % 10 == 9 else 0))
                now.append([u, "q%d-%d" % (i, q), round(im * ctr[p2] * hit), im, p2])
            A.append([u, 5, int(sum(r[3] for r in now[-3:]) * share)])
        H = ["page", "query", "clicks", "impressions", "position"]
        write(self.p("n.csv"), H, now); write(self.p("o.csv"), H, old); write(self.p("a.csv"), ["page", "clicks", "impressions"], A)
        return now, old

    def test_diagnose(self):
        now, old = self.world()
        by = lambda R: {u: sum(r[2] for r in R if r[0] == u) for u in {r[0] for r in R}}
        n, o = by(now), by(old)
        write(self.p("g.csv"), ["page", "now", "before"], [[u.replace("https://e.com", ""), n[u], o[u]] for u in o])
        write(self.p("b.csv"), ["page", "now", "before"], [["/x", 480, 500]])
        base = ["--now", self.p("n.csv"), "--before", self.p("o.csv"), "--json", self.p("d.json")]
        out = run("diagnose.py", *base, "--ai", self.p("a.csv"), "--ga4", self.p("g.csv"), "--bing", self.p("b.csv"))
        d = json.load(open(self.p("d.json")))
        self.assertAlmostEqual(sum(d["split"].values()), d["clicks_now"] - d["clicks_before"], delta=1)
        self.assertIn("linked to AI answers", d["causes"][0]["cause"]); self.assertIn("GA4 moved with", out); self.assertIn("Bing held up", out)
        lost = {p["page"] for p in d["pages"] if p["main"] == "ranking"}
        self.assertTrue({"https://e.com/p%d/" % i for i in (29, 39, 49, 59)} <= lost)
        # the same site with no AI effect must not blame AI
        self.world(ai=False)
        run("diagnose.py", *base, "--ai", self.p("a.csv"))
        self.assertNotIn("linked to AI", json.dumps(json.load(open(self.p("d.json")))["causes"]))
        # GA4 tag missing on some pages
        # a page whose clicks collapsed in both tools is not a tracking fault
        write(self.p("n1.csv"), ["page", "clicks", "impressions", "position"], [["https://e.com/a/", 100, 1000, 2], ["https://e.com/b/", 1000, 9000, 2]])
        write(self.p("o1.csv"), ["page", "clicks", "impressions", "position"], [["https://e.com/a/", 1000, 9000, 2], ["https://e.com/b/", 1000, 9000, 2]])
        write(self.p("g1.csv"), ["page", "now", "before"], [["/a/", 90, 900], ["/b/", 900, 900]])
        self.assertNotIn("GA4 is losing", run("diagnose.py", "--now", self.p("n1.csv"), "--before", self.p("o1.csv"), "--ga4", self.p("g1.csv")))
        write(self.p("g.csv"), ["page", "now", "before"], [[u, 2 if i % 2 else n[u], o[u]] for i, u in enumerate(sorted(o))])
        self.world(); run("diagnose.py", *base, "--ga4", self.p("g.csv"))
        self.assertIn("GA4 is losing visits it should record", [c["cause"] for c in json.load(open(self.p("d.json")))["causes"]])

    def test_diagnose_sinking_page_is_ranking_not_demand(self):
        H = ["page", "clicks", "impressions", "position"]
        keep = [["https://e.com/k%d/" % i, 100, 2000, 6] for i in range(12)]
        write(self.p("n.csv"), H, keep + [["https://e.com/s/", 20, 1000, 28]])
        write(self.p("o.csv"), H, keep + [["https://e.com/s/", 1000, 11000, 8]])
        write(self.p("a.csv"), ["page", "impressions"], [["https://e.com/s/", 10]])  # no clicks column
        run("diagnose.py", "--now", self.p("n.csv"), "--before", self.p("o.csv"), "--ai", self.p("a.csv"), "--json", self.p("d.json"))
        d = json.load(open(self.p("d.json")))
        self.assertEqual(d["pages"][0]["main"], "ranking"); self.assertAlmostEqual(sum(d["split"].values()), -980, delta=1)

    def test_timeline(self):
        rnd, d0 = random.Random(1), dt.date(2026, 6, 1)
        def series(step):
            return [[(d0 + dt.timedelta(i)).isoformat(), round(rnd.gauss(1000 * (.7 if i % 7 > 4 else 1) * (.4 if step and i >= 165 else 1), 30))] for i in range(200)]
        write(self.p("d.csv"), ["date", "clicks"], series(True))
        out = run("timeline.py", "--daily", self.p("d.csv"), "--json", self.p("t.json"))
        t = json.load(open(self.p("t.json")))
        self.assertEqual(len(t), 1); self.assertLessEqual(abs((dt.date.fromisoformat(t[0]["day"]) - dt.date(2026, 11, 13)).days), 1)
        self.assertIn("November 2026 core update", out)
        write(self.p("d.csv"), ["date", "clicks"], series(False)); self.assertIn("NO CLEAR SUDDEN STEP", run("timeline.py", "--daily", self.p("d.csv")))

    def test_next_action(self):
        site = "https://e.com"
        json.dump(dict(queue=[dict(page=site + "/a/", main_reason="move_up", diagnosis="", max_clicks=90), dict(page=site + "/b/", main_reason="move_up", diagnosis="", max_clicks=50)]), open(self.p("q.json"), "w"))
        open(self.p("l.jsonl"), "w").write(json.dumps(dict(page=site + "/a/", date="2026-03-01", type="refresh", what="x")) + "\n")
        N = lambda day, *x: run("next_action.py", "--site", site, "--state", self.p("s.json"), "--ledger", self.p("l.jsonl"), "--queue", self.p("q.json"), "--today", day, *x)
        self.assertIn("/b/", N("2026-03-10"))  # /a/ is still being measured
        out = N("2026-04-08"); self.assertIn("Measure the refresh", out)
        N("2026-04-08", "--done", out.split("KEY:")[1].split("\n")[0].strip()); self.assertIn("Work on https://e.com/a/", N("2026-04-08"))

    def test_fetch_refuses_private_and_file(self):
        self.assertIn("only http", fetch("file:///etc/passwd")["error"])


if __name__ == "__main__":
    unittest.main()
