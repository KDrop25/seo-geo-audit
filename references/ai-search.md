# AEO and GEO: being used in AI answers

AEO (answer engine optimization) and GEO (generative engine optimization) are names for the same
aim: being retrieved, quoted and linked by systems that write an answer. Google's position is that
for its own AI features this is
["still SEO"](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide). Do
`seo.md` first.

## What Google says you do not need

From the same guide, for Google Search:
- no special schema.org markup and no AI text files or Markdown copies;
- no llms.txt: Google Search ignores it, so it neither helps nor harms;
- no splitting content into tiny pieces;
- no separate page for each phrasing of a question, which can break the spam policy.

## What to do

1. **Be eligible.** For AI Overviews and AI Mode the page must be indexed, allowed a snippet, and
   the site included under Settings > Search generative AI in Search Console (included is the
   [default](https://support.google.com/webmasters/answer/16908024), but a child property inherits its
   parent's setting, so check it).
2. **Let the right bots in** (table below). A CDN or firewall can block bots that robots.txt
   allows, so check its bot settings and the server logs too.
3. **Serve the content as HTML.** Not all bots run JavaScript.
4. **Give something worth citing:** first-hand results, original data, a clear position, with the
   author, date and sources shown.
5. **Make it easy to follow.** Descriptive headings and paragraphs. Our advice, not a documented
   ranking factor: answer the question in the first sentences under its heading, name things in
   full instead of "it", and state facts with their units and dates.
6. **Keep facts consistent and current** (name, prices, hours, specifications) across the site and
   the profiles you control.

## AI crawlers

| robots.txt token | Used for | If you block it |
|---|---|---|
| `Googlebot` | Google Search and its AI features | Google cannot read your pages, so they drop out of its AI features; bare URLs may [still be listed](https://developers.google.com/search/docs/crawling-indexing/block-indexing) |
| `Google-Extended` | Training of future Google models, and grounding outside Search | [No effect](https://developers.google.com/crawling/docs/google-extended) on Search inclusion or ranking |
| `OAI-SearchBot` | ChatGPT search | [Not shown](https://developers.openai.com/api/docs/bots) in search answers, except as navigational links |
| `GPTBot` | OpenAI training | Opts out of training |
| `ChatGPT-User` | Pages a user asks ChatGPT to open | robots.txt may not apply |
| `Claude-SearchBot` | Claude search quality | [Not indexed](https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler) for search; may reduce visibility |
| `Claude-User` | Pages fetched for a Claude user's question | May reduce visibility in user-directed search |
| `ClaudeBot` | Anthropic training | Opts future material out of training |
| `PerplexityBot` | Perplexity search results; [not training](https://docs.perplexity.ai/docs/resources/perplexity-crawlers) | Site may not be surfaced |
| `Perplexity-User` | Pages fetched for a Perplexity user | Generally ignores robots.txt |
| `Applebot-Extended` | Apple's training opt-out; does not crawl | [Can still appear](https://support.apple.com/en-us/119829) in Apple search |

OpenAI and Perplexity say changes can take about 24 hours. Google plans to support a shared
`__usage_ai-training` token in early 2027; check
[its page](https://developers.google.com/crawling/docs/google-extended) before relying on it.

**Visible in AI search, not used for training** is a common choice. Confirm with the owner first:

```
User-agent: GPTBot
User-agent: ClaudeBot
User-agent: Google-Extended
User-agent: Applebot-Extended
Disallow: /

User-agent: *
Allow: /
```

`Google-Extended` also covers grounding in Google products outside Search, so blocking it has a
visibility cost there. robots.txt is a request, not access control: protect private pages with a
login.

## Limiting what answers show

| Control | Effect |
|---|---|
| Search generative AI setting (Search Console) | Removes links and content from AI Overviews, AI Mode and Discover's AI features. [Not a ranking signal](https://developers.google.com/search/docs/fundamentals/gen-ai-controls) elsewhere in Search, and not a training control |
| `nosnippet`, `max-snippet` | Limits snippets, and can stop the content being a direct input to AI Overviews and AI Mode ([source](https://developers.google.com/search/docs/fundamentals/gen-ai-controls)) |
| `data-nosnippet` on an element | Keeps that text out of previews. Bing also keeps it out of [AI-generated answers](https://blogs.bing.com/webmaster/2025/10/Bing-Introduces-Support-for-the-data-nosnippet-HTML-Attribute/) |
| `noindex` | Removes the page from Search, AI features included |

`nosnippet` shipped by accident is a common reason a page never appears in AI answers. Search for it.

## llms.txt

A [proposal](https://llmstxt.org/), not a standard. Google Search ignores it. Offer it only for
sites that agents read directly, such as developer docs. Format: an H1 with the name (the only
required part), a blockquote summary, then H2 sections holding lists of `[title](url): note`.

## Measure

- **Google:** the [Generative AI performance report](https://support.google.com/webmasters/answer/16984139)
  in Search Console shows clicks, impressions and CTR for AI Overviews and AI Mode. It is missing
  if there were too few impressions. It does not cover the Gemini app.
- **Bing and Copilot:** [AI Performance](https://blogs.bing.com/webmaster/2026/2/Introducing-AI-Performance-in-Bing-Webmaster-Tools-Public-Preview/)
  in Bing Webmaster Tools shows citations, cited pages and a sample of grounding queries.
- **Others:** look for AI referrers in analytics and the bots above in server logs. To test
  prompts by hand, write a fixed list, repeat each prompt several times on different days, and
  report "cited in 3 of 10 runs". Answers vary, so one run proves nothing and there is no "rank".
