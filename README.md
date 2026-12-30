# SEO GEO Audit

A Claude Code skill that makes websites easy to find and good to use: SEO, AI search (AEO and GEO),
structured data, speed, accessibility, security headers, consent, languages and error pages.
Claims about search and AI engines link to official documentation, checked in December 2026.

## Use

Copy or clone this folder to `~/.claude/skills/seo-geo-audit`, then ask, for example, "audit
example.com for search and AI visibility". The checker also runs alone (Python 3.11+, no packages):

```bash
python scripts/site_check.py https://example.com --max-pages 10
python scripts/test_site_check.py   # its tests
```

It sends ordinary GET requests to the site you name and to the sitemaps that site lists. Exit code
1 means at least one ERROR, so it can gate a deploy.

## Scope

| Included | Where |
|---|---|
| SEO: crawling, indexing, canonicals, titles, content, site moves | `references/seo.md` |
| AEO and GEO: Google AI features, ChatGPT, Claude, Perplexity, Copilot, AI bots, llms.txt | `references/ai-search.md` |
| Structured data | `references/structured-data.md` |
| Core Web Vitals, accessibility, security headers, consent, hreflang, error pages, launch list | `references/site-quality.md` |
| Automated checks | `scripts/site_check.py` |

| Deferred | Why |
|---|---|
| Live Search Console, GA4 and Cloudflare data, AI citation tracking | Needs accounts and keys; SEOMonster already does it |
| PDF reports and full-site crawls | talwar-seo-audit already does it |
| Automated accessibility and speed scoring | Lighthouse and axe already do it |
| Keyword volumes and backlinks | Needs paid data |
| Local listings, shop feeds, app stores | Separate specialities; add when a project needs one |
| Legal advice on consent and privacy | Needs a lawyer; the skill covers only the technical part |
| Visual design | Belongs in a frontend design skill |

## Credits

The text and code here are original. These MIT-licensed projects informed the scope:
- [SEOMonster](https://github.com/avansaber/seo-monster), © 2026 AvanSaber Inc.
- [seo-audit-skill](https://github.com/amantalwar/seo-audit-skill), © 2026 Aman Talwar

Not affiliated with either, or with any search or AI company.
