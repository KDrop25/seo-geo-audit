# Structured data

Use JSON-LD to describe what the page visibly shows. It can make a page
[eligible](https://developers.google.com/search/docs/appearance/structured-data/sd-policies) for a
rich result; it does not guarantee one, and Google says AI features need no special markup.

## Rules

- Mark up only content that visitors can see on that page. No invented ratings or reviews.
- Pick a type from Google's
  [current gallery](https://developers.google.com/search/docs/appearance/structured-data/search-gallery).
  If a type is not there, it earns no Google rich result.
- **Do not add `FAQPage` or `HowTo` for Google.** Neither is in the gallery, and FAQ rich results
  [stopped on 7 May 2026](https://developers.google.com/search/updates). Existing markup can stay (our advice).
  FAQ text that helps readers is still fine.
- Generate the JSON-LD from the same data as the page, so that prices and dates cannot drift apart.
  When you insert it into HTML, serialise with a JSON library and escape `<` as `\u003c`.

## Which type

| Page | Type | Google's required properties |
|---|---|---|
| Home or About | [Organization](https://developers.google.com/search/docs/appearance/structured-data/organization) | none; add name, url, logo, sameAs |
| Physical business | [LocalBusiness](https://developers.google.com/search/docs/appearance/structured-data/local-business) (most specific subtype) | name, address |
| Article or post | [Article](https://developers.google.com/search/docs/appearance/structured-data/article) | none; add headline, author, dates, image |
| Any deep page | [BreadcrumbList](https://developers.google.com/search/docs/appearance/structured-data/breadcrumb) | itemListElement, with name, position, and item (optional on the last one) |
| Product review or info | [Product snippet](https://developers.google.com/search/docs/appearance/structured-data/product-snippet) | name, plus one of review, aggregateRating, offers |
| Product you sell | [Merchant listing](https://developers.google.com/search/docs/appearance/structured-data/merchant-listing) | name, image, offers with price and priceCurrency |
| Event | [Event](https://developers.google.com/search/docs/appearance/structured-data/event) | name, startDate, location with address |
| Job | [JobPosting](https://developers.google.com/search/docs/appearance/structured-data/job-posting) | title, description, datePosted, hiringOrganization, jobLocation (not for fully remote jobs that set applicantLocationRequirements) |
| Recipe | [Recipe](https://developers.google.com/search/docs/appearance/structured-data/recipe) | name, image |
| Video | [VideoObject](https://developers.google.com/search/docs/appearance/structured-data/video) | name, thumbnailUrl, uploadDate |
| App | [SoftwareApplication](https://developers.google.com/search/docs/appearance/structured-data/software-app) | name, offers.price, plus one of aggregateRating, review |
| Author profile | [ProfilePage](https://developers.google.com/search/docs/appearance/structured-data/profile-page) | mainEntity with name |
| User questions and answers | [QAPage](https://developers.google.com/search/docs/appearance/structured-data/qapage) | mainEntity: Question with name, answerCount, and an answer with text |

## Example

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "How we cut checkout time by half",
  "image": "https://example.com/img/checkout.jpg",
  "datePublished": "2026-03-04T09:00:00+05:30",
  "author": {"@type": "Person", "name": "Asha Rao", "url": "https://example.com/team/asha"}
}
</script>
```

## Verify

`site_check.py` finds broken JSON, a missing `@context` and missing top-level required properties.
It does not check nested objects or LocalBusiness subtypes. Finish with the
[Rich Results Test](https://search.google.com/test/rich-results), and use the
[Schema Markup Validator](https://validator.schema.org/) for types Google does not use.
