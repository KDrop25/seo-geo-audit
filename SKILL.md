---
name: seo-geo-audit
description: Make a website easy to find and good to use. Covers SEO (crawling, indexing, titles, sitemaps, robots.txt, canonicals), AEO and GEO (Google AI Overviews and AI Mode, ChatGPT search, Claude, Perplexity, Copilot, AI crawler rules, llms.txt), structured data, Core Web Vitals, accessibility, security headers, analytics consent, hreflang and error pages. Includes a no-dependency checker script. Use when the user asks to audit, launch, fix or improve a site's search or AI visibility, says "SEO", "AEO", "GEO", "rank", "get cited by ChatGPT", "why is my page not indexed", "robots.txt", "sitemap" or "schema markup", or wants a pre-launch website check.
license: MIT
---

# SEO GEO Audit

Find what stops a site from being found, cited or used. Fix that first, then prove it is fixed.

## Rules

1. **Evidence before advice.** Every finding names a URL and what you observed there. If you did
   not check something, list it as unchecked.
2. **Cite official docs, not folklore.** The references link the source of each claim. Search and
   AI products change often: open the linked page before you make a claim that decides something.
3. **Never promise rankings or citations.** Google says that meeting every requirement
   [does not guarantee](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)
   crawling, indexing or serving.
4. **Never invent** reviews, ratings, authors, statistics or dates, in the page or in its markup.
5. **Ask before changing who may use the content.** Blocking AI training, `nosnippet`, `noindex`
   and robots.txt rules are the owner's decisions. Show the trade-off, then ask.
6. **Stay in scope.** Fix what was asked, and list the rest.

## Workflow

### 1. Scope
Note the site type (content, shop, local business, app, multilingual), the framework, the pages
that matter most, and whether you can edit the code or only report.

### 2. Measure
Run the checker on the live site or on a local server. `<skill>` is this file's folder:

```bash
python <skill>/scripts/site_check.py https://example.com --max-pages 10
```

It needs Python 3.11+ and nothing else. It checks robots.txt (AI bots included), sitemaps, page
tags, JSON-LD, hreflang, security headers, the HTTPS redirect and 404s. `ERROR` means broken,
`WARN` means probably worth fixing, `INFO` is context. It samples pages and does not run
JavaScript, so a clean result is a start, not a pass.

Then add what a script cannot see:
- Core Web Vitals: [PageSpeed Insights](https://pagespeed.web.dev/).
- Indexing, queries and AI feature traffic: Search Console, if the owner gives access.
- Rich results: [Rich Results Test](https://search.google.com/test/rich-results).
- Content quality, keyboard use and layout: open the page and look.

If the `seomonster` MCP tools are connected, use them for Search Console, GA4, PageSpeed and
AI citation data. This skill works without them.

### 3. Read only the reference you need

| Task | Reference |
|---|---|
| Crawling, indexing, titles, canonicals, content, site moves | `references/seo.md` |
| AI Overviews, ChatGPT, Claude, Perplexity, Copilot, AI bots, llms.txt | `references/ai-search.md` |
| JSON-LD and rich results | `references/structured-data.md` |
| Speed, accessibility, headers, consent, languages, error pages | `references/site-quality.md` |

### 4. Fix in this order
1. **Reachable:** server errors, robots.txt blocks, stray `noindex`, broken HTTPS.
2. **Understood:** canonicals, titles, real links, text in the HTML, valid sitemap.
3. **Worth choosing:** original content that answers the visitor's question.
4. **Good to use:** Core Web Vitals, accessibility, security headers, error pages.
5. **Extras:** rich results, IndexNow, llms.txt.

A lower group rarely helps while a higher one is broken.

### 5. Verify
Run the checker again and re-test each fix on the deployed URL. Report search effects as "to be
measured", with a date to look again, because crawling and re-indexing take time.

## Report format

Lead with the one thing to fix first. Then one row per finding, most serious first:

| Severity | URL | What is wrong (evidence) | Fix | How to verify | Source |
|---|---|---|---|---|---|

End with what was not checked and why.
