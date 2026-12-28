<h1 align="center">bulk-schema-validator</h1>

<p align="center">
  <strong>Check the JSON-LD on many URLs in one run.</strong>
</p>

<p align="center">
  <img alt="Python 3.8+" src="https://img.shields.io/badge/python-3.8%2B-blue">
  <img alt="Zero dependencies" src="https://img.shields.io/badge/dependencies-0-brightgreen">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-black">
</p>

---

Give it a sitemap, a file of URLs or the URLs themselves. It fetches each page, reads the JSON-LD and prints the problems per page with a total at the end. Use it to find template errors that repeat across a site.

It checks that:
- JSON-LD is present
- every block parses as JSON (with the line number in the block if it doesn't)
- `@context` is there on top-level objects
- **required properties** are present for 17 types (Article, Product, Offer, FAQPage, HowTo, Recipe, VideoObject, Event, LocalBusiness, JobPosting, Review and others)
- recommended properties are present (reported as info, not as an error)

## Usage

```bash
python3 bulk_schema_validator.py --sitemap https://example.com/sitemap.xml
python3 bulk_schema_validator.py --sitemap https://example.com/sitemap_index.xml --max 500
python3 bulk_schema_validator.py --file urls.txt --errors-only
python3 bulk_schema_validator.py https://example.com/a/ https://example.com/b/ --json
```

| Flag | Default | What it does |
|---|---|---|
| `--sitemap URL` | | Checks the URLs in a sitemap, including one level of sitemap index |
| `--file FILE` | | File with one URL per line |
| `--max` | 100 | Most URLs checked |
| `--workers` | 8 | Parallel fetches |
| `--timeout` | 20 | Seconds per request |
| `--errors-only` | off | Prints only URLs with errors |
| `--json` | off | JSON output |
| `--version` | | Prints the version |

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

The exit code is 1 if any URL has errors or can't be fetched, and 2 if the sitemap can't be read or no URLs are given, so it can run in CI.

## Limits

- The required and recommended lists are a shortened set built into the script and don't match Google's rich result documentation exactly (Google lists no required properties for Article, for example). Passing doesn't mean a page is eligible; confirm with the Rich Results Test.
- Google no longer shows HowTo or FAQ rich results. The script still checks both types.
- Only exact type names are checked, so subtypes like `Restaurant` aren't held to the `LocalBusiness` rules.
- JSON-LD only. No microdata or RDFa, and nothing added by JavaScript.
- Gzipped sitemaps aren't supported.

## License

MIT license. Made by [Neova Labs](https://neovalabs.net), first published by [SEO ProCheck](https://seoprocheck.com).
