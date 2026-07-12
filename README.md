<h1 align="center">bulk-schema-validator</h1>

<p align="center">
  <strong>Validate structured data across your entire sitemap — not one page at a time.</strong>
</p>

<p align="center">
  <img alt="Python 3.8+" src="https://img.shields.io/badge/python-3.8%2B-blue">
  <img alt="Zero dependencies" src="https://img.shields.io/badge/dependencies-0-brightgreen">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-black">
</p>

---

Google's Rich Results Test does one URL. Your template bug is on **four hundred**. This crawls every URL in a sitemap (or list), extracts all JSON-LD, and validates at scale — concurrently, with one summary at the end.

**Checks per page:**
- JSON-LD present at all
- Every block parses as valid JSON (with line numbers when it doesn't)
- `@context` present
- **Required properties** for 17 rich-result types (Article, Product, Offer, FAQPage, HowTo, Recipe, VideoObject, Event, LocalBusiness, JobPosting, Review…) — the ones whose absence makes Google drop the rich result
- Recommended properties (reported as info, not failure)

## Usage

```bash
python3 bulk_schema_validator.py --sitemap https://example.com/sitemap.xml
python3 bulk_schema_validator.py --sitemap https://example.com/sitemap_index.xml --max 500
python3 bulk_schema_validator.py --file urls.txt --errors-only
python3 bulk_schema_validator.py https://example.com/a/ https://example.com/b/ --json
```

```
  ✗ https://example.com/product-x/
      types: Offer, Product
      error: Product: missing REQUIRED property 'name'
      error: Offer: missing REQUIRED property 'price'
      error: block 2: invalid JSON (Expecting property name … @ line 1)
  ✓ https://example.com/article/
      types: Article, Person
------------------------------------------------------------------------
  400 checked · 12 with errors
```

Follows sitemap-index nesting (Yoast/RankMath style), fetches concurrently (`--workers`), caps politely (`--max`, default 100), and exits non-zero when errors exist — drop it in CI so schema regressions never ship.

## License

MIT © [SEO Pro Check](https://seoprocheck.com) · built by [@seoprocheck](https://github.com/seoprocheck).
