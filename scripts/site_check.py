#!/usr/bin/env python3
"""Check a site's robots.txt, sitemap, pages, structured data, headers and 404s.

    python site_check.py https://example.com [--max-pages 10] [--sitemap URL]

Reads only what the server sends (no JavaScript), as many crawlers do. Works on
localhost too. Python 3.11+, no dependencies. Exit code: 1 if any ERROR, else 0.
"""
import argparse
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
import xml.etree.ElementTree as ET
import zlib
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import quote, urljoin, urlsplit

UA = "Mozilla/5.0 (compatible; site-check/1.0)"
MAX_BYTES = 50 * 1024 * 1024  # sitemaps.org limit, uncompressed
MAX_URLS = 50_000
MAX_SITEMAPS = 20
FETCH_SECONDS = 15    # whole response, so a drip-feeding server cannot hang us
SITEMAP_SECONDS = 20  # whole sitemap walk
ROBOTS_LIMIT = 500 * 1024  # Google ignores anything after this

# token -> what blocking it costs, per each vendor's own docs (references/ai-search.md)
BOTS = {
    "Googlebot": "Google Search, AI Overviews and AI Mode",
    "Bingbot": "Bing Search",
    "OAI-SearchBot": "ChatGPT search answers",
    "Claude-SearchBot": "Claude search results",
    "Claude-User": "pages Claude opens for a user",
    "PerplexityBot": "Perplexity search results",
    "GPTBot": None,  # None = training or non-Search use only: a business choice
    "ClaudeBot": None,
    "Google-Extended": None,
    "Applebot-Extended": None,
}

# Google's required properties. A tuple means any one of them will do.
REQUIRED = {
    "BreadcrumbList": ["itemListElement"],
    "Event": ["name", "startDate", "location"],
    "JobPosting": ["title", "description", "datePosted", "hiringOrganization",
                   ("jobLocation", "applicantLocationRequirements")],
    "LocalBusiness": ["name", "address"],
    "Product": ["name", ("review", "aggregateRating", "offers")],
    "ProfilePage": ["mainEntity"],
    "QAPage": ["mainEntity"],
    "Recipe": ["name", "image"],
    "SoftwareApplication": ["name", "offers", ("aggregateRating", "review")],
    "VideoObject": ["name", "thumbnailUrl", "uploadDate"],
}
RETIRED = {"FAQPage", "HowTo"}

Resp = namedtuple("Resp", "status headers body url")


def encode(url):
    """Percent-encode spaces and non-ASCII characters, leaving the rest alone."""
    url = quote(url, safe="%/:=&?~#+!$,;'@()*[]|")
    return re.sub(r"%[0-9a-fA-F]{2}", lambda m: m.group().upper(), url)


def ascii_host(host):
    try:
        return host.encode("idna").decode() if not host.isascii() else host
    except UnicodeError:
        return host


def ascii_url(url):
    u = urlsplit(url)
    if not u.netloc.isascii():
        user, at, rest = u.netloc.rpartition("@")
        host, colon, port = rest.partition(":")
        url = u._replace(netloc=user + at + ascii_host(host) + colon + port).geturl()
    return encode(url)


def fetch(url):
    """GET a URL. Any failure at all is raised as OSError."""
    if urlsplit(url).scheme not in ("http", "https"):
        raise ValueError(f"only http(s) URLs are supported: {url}")
    # ponytail: the time limit covers the body; a server that drips its headers can take longer.
    stop = time.monotonic() + FETCH_SECONDS
    try:
        req = urllib.request.Request(ascii_url(url), headers={"User-Agent": UA})
        try:
            r = urllib.request.urlopen(req, timeout=FETCH_SECONDS)
        except urllib.error.HTTPError as e:
            r = e  # a 4xx/5xx is still a response worth reading
        body = bytearray()
        with r:
            if r.status is None:
                raise OSError(f"redirects to a non-HTTP URL: {r.url}")
            while len(body) <= MAX_BYTES and (chunk := r.read1(65536)):
                body += chunk
                if time.monotonic() > stop:
                    raise TimeoutError(f"response took over {FETCH_SECONDS} s")
            return Resp(r.status, r.headers, bytes(body), r.url)
    except (http.client.HTTPException, ValueError) as e:
        raise OSError(f"{type(e).__name__}: {e}") from e


# --- robots.txt -------------------------------------------------------------

def robots_groups(text):
    """{lowercase agent: [(allow?, pattern)]}; repeated groups are merged."""
    groups, agents, in_rules = {}, [], False
    for line in text.lstrip("\ufeff").splitlines():
        key, sep, value = line.split("#", 1)[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if not sep:
            continue
        if key == "user-agent":
            if in_rules:
                agents, in_rules = [], False
            token = re.match(r"[a-z_-]*", value.lower()).group() or value  # drops "/2.1"
            agents.append(token)
            groups.setdefault(token, [])
        elif key in ("allow", "disallow"):
            in_rules = True
            if value:
                for a in agents:
                    groups[a].append((key == "allow", value))
    return groups


def rule_matches(pattern, path):
    # Plain searching, not a regex: a rule with many "*" could make a regex hang.
    anchored = pattern.endswith("$")
    first, *rest = pattern[:-1].split("*") if anchored else pattern.split("*")
    if not path.startswith(first):
        return False
    if not rest:
        return not anchored or path == first
    pos = len(first)
    for part in rest[:-1]:
        found = path.find(part, pos)
        if found < 0:
            return False
        pos = found + len(part)
    if anchored:
        return path[pos:].endswith(rest[-1])
    return path.find(rest[-1], pos) >= 0


def robots_allows(groups, agent, path):
    """Longest matching rule wins; Allow wins a tie (RFC 9309)."""
    # ponytail: exact token or "*" only; Applebot's fallback to Googlebot is not modelled.
    best = (-1, True)
    for allow, pattern in groups.get(agent.lower(), groups.get("*", [])):
        if rule_matches(encode(pattern), encode(path)):
            best = max(best, (len(pattern), allow))
    return best[1]


def path_of(url):
    u = urlsplit(url)
    return (u.path or "/") + (f"?{u.query}" if u.query else "")


def check_robots(base):
    out, url = [], base + "/robots.txt"
    r = fetch(url)
    if r.status >= 500 or r.status == 429:
        return {}, [], [("ERROR", url, f"returns {r.status}; Google stops crawling while this lasts")]
    if r.status >= 400:
        return {}, [], [("INFO", url, f"returns {r.status}; crawlers treat that as 'everything allowed'")]
    text = "\n".join(r.body.decode("utf-8-sig", "replace").splitlines())
    if re.match(r"\s*<(!doctype|html)", text, re.I):
        return {}, [], [("ERROR", url, "serves an HTML page, not a robots.txt file")]
    if len(r.body) > ROBOTS_LIMIT:
        out.append(("ERROR", url, "is over 500 KiB; Google ignores the rest"))
    groups = robots_groups(text)
    for bot, use in BOTS.items():
        if robots_allows(groups, bot, "/"):
            continue
        if use:
            out.append(("ERROR" if bot == "Googlebot" else "WARN", url, f"{bot} is blocked from /: affects {use}"))
        else:
            out.append(("INFO", url, f"{bot} is blocked from /: a training or non-Search opt-out, fine if intended"))
    sitemaps = re.findall(r"^[ \t]*sitemap[ \t]*:[ \t]*(\S+)", text, re.I | re.M)
    for s in sitemaps:
        if not is_absolute(s):
            out.append(("ERROR", url, f"Sitemap line must be an absolute URL: {s}"))
    return groups, [s for s in sitemaps if is_absolute(s)], out


# --- sitemap ----------------------------------------------------------------

def is_absolute(url):
    try:
        u = urlsplit(url)
        u.port  # raises ValueError if it is not a number
    except ValueError:
        return False
    return u.scheme in ("http", "https") and bool(u.netloc)


def parse_sitemap(body):
    """(kind, [(loc, lastmod)]). Raises ValueError if it is not a sitemap."""
    if body[:2] == b"\x1f\x8b":
        try:
            body = zlib.decompressobj(31).decompress(body, MAX_BYTES + 1)
        except zlib.error as e:
            raise ValueError(e) from e
    if len(body) > MAX_BYTES:
        raise ValueError("over 50 MB uncompressed")
    if b"<!DOCTYPE" in body[:2000].upper():
        raise ValueError("contains a DOCTYPE (is it an HTML page?)")
    try:
        root = ET.fromstring(body)
    except (ET.ParseError, LookupError, ValueError) as e:
        raise ValueError(e) from e
    kind = root.tag.rpartition("}")[2]
    if kind not in ("urlset", "sitemapindex"):
        raise ValueError(f"root element is <{kind}>")
    if "sitemaps.org/schemas/sitemap/0.9" not in root.tag:
        raise ValueError("the sitemaps.org namespace is missing")
    entries = []
    for node in root:
        child = {c.tag.rpartition("}")[2]: (c.text or "").strip() for c in node}
        entries.append((child.get("loc", ""), child.get("lastmod", "")))
    return kind, entries


W3C_DATE = re.compile(r"\d{4}(-\d\d(-\d\d(T\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:\d\d))?)?)?")


def check_sitemaps(start):
    """Follow sitemap indexes. Returns (page URLs in order, findings)."""
    out, pages, queue, seen = [], {}, list(start), set()
    stop = time.monotonic() + SITEMAP_SECONDS
    while queue:
        url = queue.pop(0)
        if url in seen:
            continue
        if len(seen) == MAX_SITEMAPS or time.monotonic() > stop:
            out.append(("INFO", url, f"stopped after {len(seen)} sitemaps; the rest are unchecked"))
            break
        seen.add(url)
        try:
            r = fetch(url)
        except (OSError, ValueError) as e:
            out.append(("ERROR", url, f"could not fetch sitemap: {e}"))
            continue
        if r.status != 200:
            out.append(("ERROR", url, f"sitemap returns {r.status}"))
            continue
        try:
            kind, entries = parse_sitemap(r.body)
        except ValueError as e:
            out.append(("ERROR", url, f"not valid sitemap XML: {e}"))
            continue
        if not entries:
            out.append(("WARN", url, "sitemap is empty"))
        if len(entries) > MAX_URLS:
            out.append(("ERROR", url, f"{len(entries)} entries; the limit is {MAX_URLS}"))
        relative = [l for l, _ in entries if not is_absolute(l)]
        foreign = [l for l, _ in entries if is_absolute(l) and not same_host(l, url)]
        dates = [d for _, d in entries if d and not W3C_DATE.fullmatch(d)]
        for bad, level, msg in ((relative, "ERROR", "<loc> must be an absolute URL"),
                                (foreign, "WARN", "<loc> is on another host"),
                                (dates, "WARN", "lastmod is not a W3C date (use YYYY-MM-DD)")):
            if bad:
                out.append((level, url, f"{msg}: {len(bad)} found, e.g. {bad[0]!r}"))
        good = [l for l, _ in entries if is_absolute(l)]
        if kind == "sitemapindex":
            queue += good
        else:
            pages.update(dict.fromkeys(good))
    return list(pages), out


# --- structured data --------------------------------------------------------

def check_jsonld(blocks):
    """Top-level and @graph nodes only; the Rich Results Test covers the rest."""
    out = []
    for block in blocks:
        try:
            out += check_block(json.loads(block))
        except (ValueError, RecursionError) as e:
            out.append(("ERROR", f"JSON-LD is not valid JSON: {e}"))
    return out


def check_block(data):
    out = []
    for top in data if isinstance(data, list) else [data]:
        if not isinstance(top, dict):
            out.append(("ERROR", "JSON-LD must be an object or a list of objects"))
            continue
        if "schema.org" not in json.dumps(top.get("@context", "")):
            out.append(("ERROR", "JSON-LD has no schema.org @context"))
        graph = top.get("@graph")
        for node in graph if isinstance(graph, list) else [top]:
            if isinstance(node, dict):
                out += check_node(node)
    return out


def check_node(node):
    types = node.get("@type")
    for t in types if isinstance(types, list) else [types]:
        if not isinstance(t, str):
            continue
        if t in RETIRED:
            yield "INFO", f"{t}: Google no longer shows this rich result; harmless, but do not add it for that"
        for need in REQUIRED.get(t, []):
            options = need if isinstance(need, tuple) else (need,)
            if all(node.get(o) in (None, "", [], {}) for o in options):
                yield "WARN", f"{t} lacks {' or '.join(options)}, which Google requires for the rich result"


# --- pages ------------------------------------------------------------------

UNSPACED = re.compile("[\u0e00-\u0e7f\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.title, self.h1, self.lang, self.scripts = "", 0, "", 0
        self.meta, self.canonicals, self.hreflang, self.jsonld = {}, [], [], []
        self.no_alt, self.words = 0, 0
        self._mute = self._svg = self._template = 0
        self._title = self._ld = False
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "template":
            self._template += 1
        if self._template:
            return  # inert until a script uses it
        a = {k: v or "" for k, v in attrs}
        rel = a.get("rel", "").lower().split()
        if tag == "html":
            self.lang = a.get("lang", "")
        elif tag == "title" and not self._svg:
            self._title = True
        elif tag == "h1":
            self.h1 += 1
        elif tag == "meta" and "name" in a:
            name = a["name"].lower()
            self.meta[name] = f"{self.meta.get(name, '')} {a.get('content', '')}".strip()
        elif tag == "link" and "canonical" in rel:
            self.canonicals.append(a.get("href", ""))
        elif tag == "link" and "alternate" in rel and "hreflang" in a:
            self.hreflang.append((a["hreflang"].lower(), a.get("href", "")))
        elif tag == "img" and "alt" not in a:
            self.no_alt += 1
        elif tag == "svg":
            self._svg += 1
        if tag in ("script", "style", "noscript"):
            self._mute += 1
            if tag == "script":
                self._ld = a.get("type", "").lower() == "application/ld+json"
                if self._ld:
                    self.jsonld.append("")
                else:
                    self.scripts += 1

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag == "svg" or self._svg and tag in ("script", "style", "template"):
            self.handle_endtag(tag)  # "/>" only closes a tag inside SVG

    def handle_endtag(self, tag):
        if self._template:
            self._template -= tag == "template"
        elif tag == "title":
            self._title = False
        elif tag == "svg":
            self._svg = max(0, self._svg - 1)
        elif tag in ("script", "style", "noscript"):
            self._mute = max(0, self._mute - 1)
            self._ld = False

    def handle_data(self, data):
        if self._template:
            return
        if self._title:
            self.title += data
        elif self._ld:
            self.jsonld[-1] += data
        elif not self._mute:
            # Chinese, Japanese, Korean and Thai: about two characters to a word
            self.words += len(data.split()) + len(UNSPACED.findall(data)) // 2


def decode(resp):
    try:
        return resp.body.decode(resp.headers.get_content_charset() or "utf-8", "replace")
    except (LookupError, ValueError):  # unknown or non-text charset
        return resp.body.decode("utf-8", "replace")


def is_noindex(resp, page):
    # ponytail: a bot-specific X-Robots-Tag ("otherbot: noindex") also counts.
    rules = " ".join([page.meta.get("robots", ""), page.meta.get("googlebot", ""),
                      *(resp.headers.get_all("X-Robots-Tag") or [])]).lower()
    rules = re.sub(r"max-[\w-]+\s*:\s*[\w-]+", "", rules)  # max-image-preview:none is fine
    return bool(re.search(r"\b(noindex|none)\b", rules))


def normal(url):
    """Comparable form: host case, default port and percent-encoding do not matter."""
    try:
        u = urlsplit(url)
        port = "" if u.port in (None, {"http": 80, "https": 443}.get(u.scheme)) else u.port
        return u.scheme, ascii_host((u.hostname or "").lower()), port, encode(u.path or "/"), encode(u.query)
    except ValueError:
        return url


def same(a, b):
    return normal(a) == normal(b)


def join(base, href):
    try:
        return urljoin(base, href)
    except ValueError:
        return href


def same_host(a, b):
    return normal(a)[1:3] == normal(b)[1:3]


def check_page(url, resp, page, in_sitemap):
    def add(level, msg):
        out.append((level, url, msg))
    out = []
    if in_sitemap and not same(url, resp.url):
        add("WARN", f"sitemap URL redirects to {resp.url}; list the final URL")
    if is_noindex(resp, page):
        add("ERROR" if in_sitemap else "WARN", "is noindex" + (" but is in the sitemap" if in_sitemap else ""))
    if not page.title.strip():
        add("ERROR", "no <title>")
    if not page.meta.get("description"):
        add("WARN", "no meta description")
    if not page.h1:
        add("WARN", "no <h1>")
    if not page.lang:
        add("WARN", "<html> has no lang attribute")
    if "viewport" not in page.meta:
        add("WARN", "no viewport meta tag")
    if page.no_alt:
        add("WARN", f"{page.no_alt} <img> without an alt attribute (use alt=\"\" if decorative)")
    # ponytail: 50 words is a rough guess at "empty shell"; raise it for text-heavy sites.
    if page.words < 50 and page.scripts:
        add("WARN", f"only {page.words} words before JavaScript runs; bots that cannot run it see little")
    if not page.canonicals:
        add("INFO", "no canonical link")
    elif len(set(page.canonicals)) > 1:
        add("ERROR", "several different canonical links")
    elif not is_absolute(page.canonicals[0]):
        add("WARN", "canonical URL is not absolute")
    elif in_sitemap and not same(page.canonicals[0], resp.url):
        add("WARN", f"canonical points to {page.canonicals[0]}, but this URL is in the sitemap")
    if page.hreflang:
        if any(not is_absolute(h) for _, h in page.hreflang):
            add("WARN", "hreflang URL is not absolute")
        if not any(same(join(resp.url, h), resp.url) for _, h in page.hreflang):
            add("WARN", "hreflang set does not list itself")
    for level, msg in check_jsonld(page.jsonld):
        add(level, msg)
    return out


def check_headers(resp):
    h, out = resp.headers, []
    csp = " ".join(h.get_all("Content-Security-Policy") or [])
    if resp.url.startswith("https:") and not h.get("Strict-Transport-Security"):
        out.append("no Strict-Transport-Security header")
    if h.get("X-Content-Type-Options", "").strip().lower() != "nosniff":
        out.append("no X-Content-Type-Options: nosniff header")
    if not h.get("Referrer-Policy"):
        out.append("no Referrer-Policy header")
    if not csp:
        out.append("no Content-Security-Policy header")
    if "frame-ancestors" not in csp and not h.get("X-Frame-Options"):
        out.append("can be framed: no CSP frame-ancestors or X-Frame-Options")
    return [("WARN", resp.url, m) for m in out]


# --- whole site -------------------------------------------------------------

def audit(url, max_pages=10, sitemap=None):
    try:
        home = fetch(url)
    except OSError as e:
        return [("ERROR", url, f"could not fetch: {e}")]
    if home.status != 200:
        return [("ERROR", url, f"returns {home.status}")]
    base = "{0.scheme}://{0.netloc}".format(urlsplit(home.url))
    out = check_headers(home)

    if base.startswith("https:"):
        try:
            if not fetch("http" + base[5:] + "/").url.startswith("https:"):
                out.append(("ERROR", base, "http:// does not redirect to https://"))
        except OSError:
            pass  # port 80 closed: nothing insecure is served

    try:
        groups, listed, found = check_robots(base)
    except OSError as e:
        groups, listed, found = {}, [], [("ERROR", base + "/robots.txt", f"could not fetch: {e}")]
    out += found
    if not listed and not sitemap:
        out.append(("INFO", base, "robots.txt lists no sitemap; trying /sitemap.xml"))
    pages, found = check_sitemaps([sitemap] if sitemap else listed or [base + "/sitemap.xml"])
    if not listed and not sitemap:  # a sitemap is optional, so a missing one is not an error
        found = [("INFO", w, "no sitemap found") if m == "sitemap returns 404" else (l, w, m) for l, w, m in found]
    out += found

    todo = []
    for p in pages:
        if not same_host(p, base):
            continue
        if not robots_allows(groups, "Googlebot", path_of(p)):
            out.append(("ERROR", p, "is in the sitemap but blocked by robots.txt"))
        elif not same(p, home.url):
            todo.append(p)
    todo = todo[:max(0, max_pages - 1)]

    def get(p):
        try:
            return fetch(p)
        except (OSError, ValueError) as e:
            return e
    with ThreadPoolExecutor(4) as pool:
        got = [(home.url, home)] + list(zip(todo, pool.map(get, todo)))
    in_sitemap = set(todo) | ({home.url} if any(same(p, home.url) for p in pages) else set())
    titles = {}
    for p, r in got:
        if not isinstance(r, Resp):
            out.append(("ERROR", p, f"could not fetch: {r}"))
        elif r.status != 200:
            out.append(("ERROR", p, f"is in the sitemap but returns {r.status}"))
        elif "html" in r.headers.get("Content-Type", "text/html").lower():
            page = Page(decode(r))
            out += check_page(p, r, page, p in in_sitemap)
            title = page.title.strip()
            if title and titles.setdefault(title, p) != p:
                out.append(("WARN", p, f"same <title> as {titles[title]}"))

    missing = f"{base}/site-check-{uuid.uuid4().hex}"
    r = get(missing)
    if isinstance(r, Resp) and r.status not in (404, 410):
        kind = "a soft 404" if r.status == 200 else "not a 404"
        out.append(("ERROR", missing, f"a made-up URL returns {r.status} ({kind})"))
    out.append(("INFO", base, f"checked {len(got)} page(s); the sitemap lists {len(pages)}"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--max-pages", type=int, default=10)
    ap.add_argument("--sitemap", help="sitemap URL, if robots.txt does not list it")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    url = args.url if "://" in args.url else "https://" + args.url
    try:
        found = audit(url, args.max_pages, args.sitemap)
    except ValueError as e:
        ap.error(str(e))
    for level in ("ERROR", "WARN", "INFO"):
        for l, where, msg in found:
            if l == level:
                print(re.sub(r"[\x00-\x1f\x7f-\x9f]", "?", f"{level:5} {where}  {msg}"))
    return int(any(l == "ERROR" for l, _, _ in found))


if __name__ == "__main__":
    sys.exit(main())
