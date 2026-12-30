# SEO: get crawled, indexed and chosen

## Crawl and index

- **robots.txt controls crawling, not indexing.** A blocked URL can still be indexed without its
  content. To keep a page out, use `noindex` and leave the page crawlable, because a blocked
  crawler never sees the `noindex`. `noindex` inside robots.txt does nothing.
  [Source](https://developers.google.com/search/docs/crawling-indexing/block-indexing)
- **A robots.txt group replaces, it does not add.** A bot obeys the most specific group that names
  it and ignores `*`. Repeat shared rules in each named group.
  (Applebot, if not named, [follows the Googlebot group](https://support.apple.com/en-us/119829).) Google reads the first 500 KiB,
  treats 4xx (except 429) as "no rules", and stops crawling at first on 5xx.
  [Source](https://developers.google.com/crawling/docs/robots-txt/robots-txt-spec)
- **Sitemap:** at most 50,000 URLs or 50 MB uncompressed per file, absolute URLs, only canonical
  pages that return 200. Google ignores `priority` and `changefreq`, and uses `lastmod` only if it
  is consistently accurate, so never stamp every page with the build date.
  [Source](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)
- **Links** must be `<a href="...">`. Click handlers on other elements are mostly not followed.
  [Source](https://developers.google.com/search/docs/crawling-indexing/links-crawlable)
- **JavaScript:** Google can render it, but "not all bots can run JavaScript", so put the main
  content and links in the server's HTML. Use the History API, not `#` fragments, for routes.
  [Source](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics)

## One URL per page

- Pick one form (https, www or not, trailing slash) and redirect the rest to it.
- Redirects and `rel="canonical"` are strong signals; being in the sitemap is a weak one. Make all
  three agree, and use absolute canonical URLs. Do not use robots.txt to handle duplicates.
  [Source](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)

## Titles and descriptions

- Give every page its own accurate `<title>` and meta description.
- There is **no length limit** for either; Google truncates to fit the device. Put the important
  words first instead of counting characters.
  [Titles](https://developers.google.com/search/docs/appearance/title-link),
  [snippets](https://developers.google.com/search/docs/appearance/snippet)

## Content

- Write from first-hand knowledge. Google contrasts "non-commodity" content (a real experience,
  a real decision) with generic tips anyone could write.
  [Source](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)
- Making many pages mainly to manipulate rankings or AI answers is scaled content abuse, whether a
  person or an AI wrote them. This includes a page per query variation.
  [Source](https://developers.google.com/search/docs/essentials/spam-policies)
- Two pages competing for the same query: merge them and redirect the weaker one.
- To pick work, use Search Console: queries with many impressions and few clicks (improve title
  and answer), pages just off the first page (improve content and internal links), and pages
  losing clicks (update them).

## Moving or renaming pages

- Redirect each old URL to its closest new one with a 301 or 308, in one hop, and keep it for at
  least a year. [Source](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes)
- Do not send removed pages to the home page: Google treats that as a soft 404. Return 404 or 410.
  [Source](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors)

## "Why is my page not indexed?"

Check in this order, and stop at the first failure: returns 200 → not blocked in robots.txt → no
`noindex` in the HTML or the `X-Robots-Tag` header → canonical points to itself → linked from
another page and in the sitemap → content is original and useful. Confirm with URL Inspection in
Search Console.

## Telling search engines about changes

- Submit the sitemap in Search Console and Bing Webmaster Tools.
- [IndexNow](https://www.indexnow.org/faq) notifies Amazon, Bing, Naver, Seznam.cz, Yandex and Yep
  in one call: host `{key}.txt` at the site root, then send up to 10,000 URLs per POST. Google is
  not on its list.
