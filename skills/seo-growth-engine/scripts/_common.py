"""Shared helpers. Python 3.8+, standard library only."""
import csv, html, io, ipaddress, re, socket, ssl, sys
import urllib.error, urllib.parse, urllib.request
from html.parser import HTMLParser

UA = "Mozilla/5.0 (compatible; SEOGrowthEngine/1.0; site-owner audit)"
MAX_BYTES = 5_000_000


def die(msg):
    sys.stderr.write("error: %s\n" % msg)
    sys.exit(1)


def num(v):
    s = str(v or "").strip().replace("\u00a0", "").replace(",", "")
    pct = s.endswith("%")
    s = s.rstrip("%").strip()
    if s in ("", "-", "--", "N/A", "n/a", "null"):
        return 0.0
    try:
        return float(s) / (100.0 if pct else 1.0)
    except ValueError:
        return 0.0


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        text = f.read()
    if not text.strip():
        die("%s is empty" % path)
    first = text.splitlines()[0]
    delim = max([",", "\t", ";"], key=first.count)
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim) if any(c.strip() for c in r)]
    return rows[0], rows[1:]


def norm_url(u):
    """Join key for URLs: no fragment, lower-case scheme/host. Path and query are kept."""
    p = urllib.parse.urlsplit(u.strip())
    if not p.netloc:
        return u.strip()
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or "/", p.query, ""))


# ---------------------------------------------------------------- fetching
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _check_target(url, allow_private):
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError("only http(s) URLs are allowed: %s" % url)
    if allow_private or urllib.request.getproxies().get(p.scheme):
        return
    for info in socket.getaddrinfo(p.hostname, None):
        if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
            raise ValueError("refusing non-public address for %s" % p.hostname)


def fetch(url, allow_private=False, timeout=25, max_hops=8):
    """Returns dict: status, final_url, hops, headers, body, error. Never raises on network trouble."""
    opener = urllib.request.build_opener(
        _NoRedirect, urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    cur, hops = url, []
    try:
        for _ in range(max_hops + 1):
            _check_target(cur, allow_private)
            req = urllib.request.Request(cur, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
            try:
                r = opener.open(req, timeout=timeout)
            except urllib.error.HTTPError as e:
                r = e
            status = r.getcode()
            loc = r.headers.get("Location")
            if status in (301, 302, 303, 307, 308) and loc:
                hops.append([status, cur])
                cur = urllib.parse.urljoin(cur, loc)
                r.close()
                continue
            raw = r.read(MAX_BYTES)
            cs = r.headers.get_content_charset() or "utf-8"
            try:
                body = raw.decode(cs, "replace")
            except LookupError:
                body = raw.decode("utf-8", "replace")
            return dict(status=status, final_url=cur, hops=hops, body=body, error=None,
                        headers={k.lower(): v for k, v in r.headers.items()})
        err = "redirect loop or more than %d hops" % max_hops
    except Exception as e:  # DNS, TLS, timeout, refused target
        err = "%s: %s" % (type(e).__name__, e)
    return dict(status=0, final_url=cur, hops=hops, body="", error=err, headers={})


# ---------------------------------------------------------------- parsing
class Page(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg"}

    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.title, self.h1, self.links, self.jsonld = None, [], [], []
        self.meta, self.canonical, self.hreflang, self.base = {}, [], [], None
        self.chunks, self._len = [], 0
        self._skip = 0
        self._cap = None
        self._buf = []
        self._a = None
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "script" and "ld+json" in a.get("type", "").lower():
            self._cap, self._buf = "ld", []
        if tag in self.SKIP:
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "title" and self.title is None:
            self._cap, self._buf = "title", []
        elif tag == "h1":
            self._cap, self._buf = "h1", []
        elif tag == "base" and a.get("href"):
            self.base = self.base or a["href"]
        elif tag == "meta":
            n = (a.get("name") or a.get("property") or "").lower()
            if n:
                self.meta.setdefault(n, []).append(a.get("content", ""))
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            if "canonical" in rel:
                self.canonical.append(a.get("href", ""))
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append(a["hreflang"].lower())
        elif tag == "a" and a.get("href"):
            self._a = dict(href=html.unescape(a["href"]).strip(), pos=self._len, text="",
                           rel=sorted(set(a.get("rel", "").lower().split())))
            self.links.append(self._a)

    def handle_endtag(self, tag):
        if self._cap == "ld" and tag == "script":
            self.jsonld.append("".join(self._buf))
            self._cap = None
        if tag in self.SKIP:
            self._skip = max(0, self._skip - 1)
            return
        if self._cap == tag and tag in ("title", "h1"):
            t = " ".join("".join(self._buf).split())
            if tag == "title":
                self.title = t
            else:
                self.h1.append(t)
            self._cap = None
        if tag == "a":
            self._a = None

    def handle_data(self, d):
        if self._cap:
            self._buf.append(d)
        if self._skip or self._cap == "title":
            return
        self.chunks.append(d)
        self._len += len(d)
        if self._a is not None:
            self._a["text"] += d

    @property
    def text(self):
        return "".join(self.chunks)

    def words(self):
        return len(re.findall(r"\w+", self.text))


def abs_link(page, final_url, href):
    base = urllib.parse.urljoin(final_url, page.base) if page.base else final_url
    try:
        return urllib.parse.urljoin(base, href)
    except ValueError:
        return href
