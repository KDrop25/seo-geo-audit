"""Run: python scripts/test_site_check.py"""
import gzip
import threading
import time
import unittest
from email.message import Message
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import site_check as sc

NS = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
SAFE = {
    "Strict-Transport-Security": "max-age=63072000",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
}
WORDS = "word " * 80


def page(base, path, head="", body="", title=None):
    return (
        f'<!doctype html><html lang="en"><head><title>{title or path}</title>'
        '<meta name="description" content="About it">'
        '<meta name="viewport" content="width=device-width">'
        f'<link rel="canonical" href="{base}{path}">{head}</head>'
        f"<body><h1>Hi</h1><p>{WORDS}</p>{body}</body></html>"
    ).encode()


class Site:
    """A throwaway local site. routes: path -> (status, headers, body)."""

    def __enter__(self):
        self.routes = {}
        site = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                status, headers, body = site.routes.get(
                    self.path, site.routes.get("*", (404, {}, b"nope")))
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self.srv.server_port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.good()
        return self

    def __exit__(self, *a):
        self.srv.shutdown()
        self.srv.server_close()

    def good(self):
        b = self.base
        self.routes.update({
            "/robots.txt": (200, {}, f"User-agent: *\nDisallow: /private\nSitemap: {b}/sitemap.xml\n".encode()),
            "/sitemap.xml": (200, {}, self.sitemap("/", "/a")),
            "/": (200, SAFE, page(b, "/")),
            "/a": (200, SAFE, page(b, "/a")),
        })

    def sitemap(self, *paths):
        urls = "".join(f"<url><loc>{self.base}{p}</loc></url>" for p in paths)
        return f"<urlset {NS}>{urls}</urlset>".encode()

    def run(self, **kw):
        return sc.audit(self.base + "/", **kw)


def has(findings, level, text):
    return any(l == level and text in m for l, _, m in findings)


class Robots(unittest.TestCase):
    def allows(self, text, agent, path="/"):
        return sc.robots_allows(sc.robots_groups(text), agent, path)

    def test_specific_group_replaces_star(self):
        t = "User-agent: *\nDisallow: /\n\nUser-agent: GPTBot\nAllow: /\n"
        self.assertTrue(self.allows(t, "GPTBot"))
        self.assertFalse(self.allows(t, "ClaudeBot"))

    def test_shared_and_repeated_groups(self):
        t = "User-agent: GPTBot\nUser-agent: ClaudeBot\nDisallow: /x\nUser-agent: gptbot\nDisallow: /y"
        self.assertFalse(self.allows(t, "ClaudeBot", "/x"))
        self.assertFalse(self.allows(t, "GPTBot", "/y"))
        self.assertTrue(self.allows(t, "ClaudeBot", "/y"))

    def test_longest_rule_wins_and_allow_wins_ties(self):
        t = "User-agent: *\nDisallow: /a\nAllow: /a/b\nDisallow: /t\nAllow: /t"
        self.assertFalse(self.allows(t, "x", "/a/c"))
        self.assertTrue(self.allows(t, "x", "/a/b/c"))
        self.assertTrue(self.allows(t, "x", "/t"))

    def test_wildcards_empty_disallow_comments(self):
        t = "User-agent: * # all\nDisallow:\nDisallow: /*.pdf$"
        self.assertTrue(self.allows(t, "x", "/"))
        self.assertFalse(self.allows(t, "x", "/d/f.pdf"))
        self.assertTrue(self.allows(t, "x", "/d/f.pdf?x=1"))

    def test_versioned_token_bom_and_encoding(self):
        self.assertFalse(self.allows("\ufeffUser-agent: Googlebot/2.1\rDisallow: /", "Googlebot"))
        self.assertFalse(self.allows("User-agent: *\nDisallow: /café", "x", "/caf%C3%A9"))

    def test_many_wildcards_do_not_hang(self):
        t = "User-agent: *\nDisallow: /" + "*a" * 20 + "*b$"
        start = time.monotonic()
        self.assertTrue(self.allows(t, "x", "/" + "a" * 200))
        self.assertFalse(self.allows(t, "x", "/" + "a" * 200 + "b"))
        self.assertLess(time.monotonic() - start, 1)


class JsonLd(unittest.TestCase):
    def msgs(self, *blocks):
        return " | ".join(m for _, m in sc.check_jsonld(blocks))

    def test_invalid_json(self):
        self.assertIn("not valid JSON", self.msgs('{"@type": "Product",}'))

    def test_required_properties(self):
        c = '"@context":"https://schema.org",'
        self.assertIn("name", self.msgs('{%s"@type":"LocalBusiness","address":"x"}' % c))
        self.assertIn("review or aggregateRating or offers", self.msgs('{%s"@type":"Product","name":"x"}' % c))
        self.assertEqual("", self.msgs('{%s"@type":"Product","name":"x","offers":{"price":0}}' % c))
        self.assertIn("startDate", self.msgs(
            '{%s"@graph":[{"@type":["Event"],"name":"x","location":"y"}]}' % c))

    def test_retired_and_context(self):
        self.assertIn("no longer", self.msgs('{"@context":"https://schema.org","@type":"FAQPage"}'))
        self.assertIn("@context", self.msgs('{"@type":"Organization"}'))

    def test_odd_shapes_do_not_crash(self):
        self.msgs("[]", "3", "null", '["x"]', '{"@graph":null}', '{"@type":5}', "[" * 100_000, '{"@context":' + "[" * 10_000 + "]" * 10_000 + "}")


class Parsing(unittest.TestCase):
    def test_noindex_ignores_preview_limits(self):
        def noindex(content):
            p = sc.Page(f'<meta name="robots" content="{content}">')
            return sc.is_noindex(sc.Resp(200, Message(), b"", ""), p)
        self.assertFalse(noindex("index, max-image-preview:none"))
        self.assertTrue(noindex("max-snippet:-1, none"))

    def test_svg_template_and_cjk(self):
        p = sc.Page("<svg><title>x</title><style/><template/></svg><template><h1>t</h1><img></template>"
                    "<p>one two</p>" + "日本" * 100)
        self.assertEqual(("", 0, 0), (p.title, p.h1, p.no_alt))
        self.assertGreater(p.words, 50)

    def test_same_ignores_case_and_default_port(self):
        self.assertTrue(sc.same("HTTPS://Example.com:443", "https://example.com/"))
        self.assertFalse(sc.same("https://example.com/A", "https://example.com/a"))
        self.assertFalse(sc.same("http://[bad", "https://example.com/"))
        self.assertTrue(sc.same("https://a.com/%c3%a9", "https://a.com/é"))
        self.assertTrue(sc.same_host("http://bücher.de/", "http://xn--bcher-kva.de/x"))

    def test_international_host_keeps_user_and_port(self):
        self.assertEqual("http://u@xn--bcher-kva.de:8080/%C3%A9", sc.ascii_url("http://u@bücher.de:8080/é"))

    def test_odd_charsets_fall_back(self):
        for charset in ("foo", "rot13", "base64", "idna", "undefined"):
            m = Message()
            m["Content-Type"] = f"text/html; charset={charset}"
            self.assertEqual("é", sc.decode(sc.Resp(200, m, "é".encode(), "")))


class Audit(unittest.TestCase):
    def test_good_site_is_clean(self):
        with Site() as s:
            f = s.run()
            self.assertEqual([], [x for x in f if x[0] != "INFO"])

    def test_page_problems(self):
        with Site() as s:
            s.routes["/"] = (200, {}, b"<html><head></head><body><img src=x><script src=app.js></script></body></html>")
            f = s.run()
            for level, text in [("ERROR", "title"), ("WARN", "h1"), ("WARN", "alt"), ("WARN", "lang"),
                                ("WARN", "viewport"), ("WARN", "JavaScript"), ("WARN", "nosniff")]:
                self.assertTrue(has(f, level, text), text)

    def test_noindex_and_robots_conflicts_with_sitemap(self):
        with Site() as s:
            s.routes["/sitemap.xml"] = (200, {}, s.sitemap("/", "/a", "/private", "/gone"))
            s.routes["/a"] = (200, {**SAFE, "X-Robots-Tag": "noindex"}, page(s.base, "/a"))
            f = s.run()
            self.assertTrue(has(f, "ERROR", "noindex"))
            self.assertTrue(has(f, "ERROR", "blocked by robots.txt"))
            self.assertTrue(has(f, "ERROR", "404"))

    def test_soft_404(self):
        with Site() as s:
            s.routes["*"] = (200, SAFE, page(s.base, "/"))
            self.assertTrue(has(s.run(), "ERROR", "soft 404"))

    def test_html_served_as_robots_and_sitemap(self):
        with Site() as s:
            html = (200, {}, page(s.base, "/"))
            s.routes["/robots.txt"] = s.routes["/sitemap.xml"] = html
            f = s.run()
            self.assertTrue(has(f, "ERROR", "HTML"))
            self.assertTrue(has(f, "ERROR", "not valid sitemap XML"))

    def test_index_loop_gzip_and_doctype(self):
        with Site() as s:
            b = s.base
            idx = f"<sitemapindex {NS}><sitemap><loc>{b}/sitemap.xml</loc></sitemap><sitemap><loc>{b}/s.gz</loc></sitemap></sitemapindex>"
            s.routes["/sitemap.xml"] = (200, {}, idx.encode())
            s.routes["/s.gz"] = (200, {}, gzip.compress(s.sitemap("/a")))
            f = s.run()
            self.assertFalse(has(f, "ERROR", ""), f)
            s.routes["/sitemap.xml"] = (200, {}, b'<!DOCTYPE x [<!ENTITY a "b">]><urlset/>')
            self.assertTrue(has(s.run(), "ERROR", "not valid sitemap XML"))

    def test_sitemap_entry_rules(self):
        with Site() as s:
            s.routes["/sitemap.xml"] = (200, {}, (
                f"<urlset {NS}><url><loc>/rel</loc></url><url><loc>https://other.example/</loc></url>"
                f"<url><loc>{s.base}/a</loc><lastmod>12/30/2026</lastmod></url></urlset>").encode())
            f = s.run()
            for text in ("absolute", "another host", "lastmod"):
                self.assertTrue(any(text in m for _, _, m in f), text)

    def test_missing_sitemap_is_an_error_only_if_listed(self):
        with Site() as s:
            del s.routes["/sitemap.xml"]
            self.assertTrue(has(s.run(), "ERROR", "sitemap returns 404"))
            del s.routes["/robots.txt"]
            f = s.run()
            self.assertTrue(has(f, "INFO", "no sitemap found"))
            self.assertFalse(has(f, "ERROR", ""), f)

    def test_ai_bot_blocked_is_reported(self):
        with Site() as s:
            s.routes["/robots.txt"] = (200, {}, b"User-agent: OAI-SearchBot\nDisallow: /\n")
            self.assertTrue(has(s.run(), "WARN", "OAI-SearchBot"))

    def test_hreflang(self):
        with Site() as s:
            s.routes["/a"] = (200, SAFE, page(s.base, "/a", '<link rel="alternate" hreflang="fr" href="/fr">'))
            f = s.run()
            self.assertTrue(has(f, "WARN", "does not list itself"))
            self.assertTrue(has(f, "WARN", "hreflang URL is not absolute"))

    def test_redirecting_start_url_uses_final_host(self):
        with Site() as s, Site() as old:
            old.routes = {"/": (301, {"Location": s.base + "/"}, b"")}
            f = old.run()
            self.assertFalse(has(f, "ERROR", ""), f)

    def test_hostile_input_never_crashes(self):
        with Site() as s:
            b = s.base
            s.routes["/robots.txt"] = (200, {}, f"Sitemap: http://[bad\nSitemap: {b}/sitemap.xml".encode())
            s.routes["/sitemap.xml"] = (200, {}, s.sitemap("/a", "/a b", "/café", "/loc", "/ftp").replace(
                b"</urlset>", b"<url><loc>http://[bad</loc></url><url><loc>http://x:abc/</loc></url></urlset>"))
            s.routes["/a"] = (200, {**SAFE, "Content-Type": "TEXT/HTML; charset=foo"}, (
                '<title>a</title><link rel=canonical href="http://[bad">'
                '<link rel=alternate hreflang=fr href="http://[bad">').encode())
            s.routes["/caf%C3%A9"] = (200, SAFE, page(b, "/caf%C3%A9"))
            s.routes["/loc"] = (302, {"Location": "http://x:abc/"}, b"")
            s.routes["/ftp"] = (302, {"Location": "ftp://127.0.0.1:9/x"}, b"")
            f = s.run()
            self.assertTrue(has(f, "WARN", "canonical URL is not absolute"), f)
            self.assertFalse([x for x in f if "caf" in x[1]], f)

    def test_unknown_xml_encoding(self):
        with self.assertRaises(ValueError):
            sc.parse_sitemap(b'<?xml version="1.0" encoding="foo"?><urlset/>')

    def test_truncated_response(self):
        with Site() as s:
            s.routes["/a"] = (200, {"Transfer-Encoding": "chunked"}, b"zz")
            self.assertTrue(has(s.run(), "ERROR", "could not fetch"))

    def test_unreachable(self):
        self.assertTrue(has(sc.audit("http://127.0.0.1:9/"), "ERROR", "could not fetch"))

    def test_drip_feeding_server_times_out(self):
        class Drip(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                try:
                    while True:
                        self.wfile.write(b"x")
                        time.sleep(0.05)
                except OSError:
                    pass

            def log_message(self, *a):
                pass

        srv, limit = ThreadingHTTPServer(("127.0.0.1", 0), Drip), sc.FETCH_SECONDS
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        sc.FETCH_SECONDS = 0.5
        try:
            f = sc.audit(f"http://127.0.0.1:{srv.server_port}/")
        finally:
            sc.FETCH_SECONDS = limit
            srv.shutdown()
            srv.server_close()
        self.assertTrue(has(f, "ERROR", "could not fetch"))

    def test_only_http(self):
        with self.assertRaises(ValueError):
            sc.audit("file:///etc/passwd")


if __name__ == "__main__":
    unittest.main()
