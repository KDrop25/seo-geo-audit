# Site quality

## Speed: Core Web Vitals

Good at the 75th percentile of real visits: **LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1**
([source](https://web.dev/articles/vitals)). Judge by field data; use lab runs to find causes.

- **LCP:** put the hero image in the HTML with `fetchpriority="high"`, never lazy-load it, serve it
  at the displayed size, and cut server response time. [Guide](https://web.dev/articles/optimize-lcp)
- **INP:** ship less JavaScript, break up long tasks, remove unused third-party scripts.
  [Guide](https://web.dev/articles/optimize-inp)
- **CLS:** set `width` and `height` on images, video and embeds, and reserve space for banners.
  [Guide](https://web.dev/articles/optimize-cls)

Google says good vitals align with what its ranking systems
[seek to reward](https://developers.google.com/search/docs/appearance/core-web-vitals). Fix poor
scores, but do not chase a perfect one for ranking.

## Accessibility: WCAG 2.2 AA

Automated tools find only part of this. Also do a pass by hand with the keyboard.

- Text contrast [4.5:1](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html), or 3:1
  for large text (24 px, or about 18.5 px bold).
- [3:1](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html) for meaningful graphics
  and for whatever shows that something is a control or what state it is in, focus included.
  Disabled controls are exempt.
- Pointer targets at least [24 × 24 CSS px](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html),
  with exceptions such as inline links.
- Everything works by keyboard, in a sensible order, with a visible focus ring and no traps.
- Every input has a label. Errors are written in text, not shown by colour alone.
- Real `<button>`, `<a>`, `<nav>`, `<main>` and headings before any ARIA.
- `alt` says what an image means; decorative images get `alt=""`. Set `<html lang>`.
- Respect `prefers-reduced-motion` (beyond AA, still worth doing), and keep the page usable at 200% zoom.

## Security headers

Starting values, based on the
[OWASP cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html).
The `frame-ancestors` value and leaving out `preload` are our choice:

```
Strict-Transport-Security: max-age=63072000
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: geolocation=(), camera=(), microphone=()
Content-Security-Policy: frame-ancestors 'none'
```

- **HSTS is hard to undo.** Start with a short `max-age` and raise it. Add `includeSubDomains` only
  when every subdomain has HTTPS. OWASP's example also has `preload`, but the preload list's own
  site says [preloading is not recommended](https://hstspreload.org/).
- Use `frame-ancestors 'self'`, or list the partners, if the site must be embedded.
- Grow the CSP from there: send `Content-Security-Policy-Report-Only` first, fix the reports, then
  enforce. A strict CSP added blind breaks analytics, fonts and payments.
- Do not send `X-XSS-Protection`, or set it to `0`.
- Headers do not fix vulnerable code. For that, run a security review.

## Analytics and consent

- Decide what question the data must answer before adding a tool. Fewer tags, faster page.
- Which visitors need a consent banner is a legal question. Ask the owner; do not guess.
- With Google tags, set defaults for `ad_storage`, `analytics_storage`, `ad_user_data` and
  `ad_personalization` [before any tag sends data](https://developers.google.com/tag-platform/security/guides/consent),
  then update them after the visitor chooses. Out of order, the defaults do not work.
- Test it: decline, then confirm in the network panel that nothing is sent that should not be.
- Never put personal data in URLs or event names.

## Languages and regions (only if the site has them)

[hreflang rules](https://developers.google.com/search/docs/specialty/international/localized-versions):
- Each version lists itself and every other version, with absolute URLs.
- Links must be mutual, or Google ignores them.
- Add `x-default` for visitors who match nothing.
- Use one method: `<link>` tags, HTTP headers or the sitemap. They are equivalent.

Give each language its own URL, and translate the title, description and `lang` too.

## Error pages

- A missing page returns **404** (or 410), never 200 and never a redirect to the home page: both are
  [soft 404s](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors).
  Single-page apps get this wrong most often, because the server returns the shell for every URL.
- The 404 page says what happened and links to search or the main sections.
- Planned downtime returns **503**. Keep it short: after more than 2 days
  Google [drops the URLs](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors).
- Error pages show no stack trace, version number or file path.

## Launch checklist

- [ ] Staging `noindex` and robots.txt blocks removed; staging itself is behind a login
- [ ] `site_check.py` shows no ERROR, and each WARN is fixed or explained
- [ ] Old URLs redirect in one hop
- [ ] Search Console and Bing Webmaster Tools verified, sitemap submitted
- [ ] Forms, checkout and consent tested on a real phone
- [ ] Share preview (`og:title`, `og:description`, `og:image`), favicon and 404 page checked
- [ ] Privacy policy and contact details reachable from every page
- [ ] Uptime alert on the home page and the main conversion page
