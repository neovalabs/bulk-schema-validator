#!/usr/bin/env python3
"""
bulk-schema-validator — validate structured data across your whole sitemap.

Single-page validators are fine until you have 500 pages. This crawls every
URL in a sitemap (or list), extracts all JSON-LD, and validates at scale:
JSON syntax, @context/@type presence, and required/recommended properties
for the schema types Google actually shows rich results for.

Zero dependencies. Standard library only.

Usage:
    python3 bulk_schema_validator.py --sitemap https://example.com/sitemap.xml
    python3 bulk_schema_validator.py --file urls.txt --max 200 --json
    python3 bulk_schema_validator.py https://example.com/page1/ https://example.com/page2/

MIT License. https://github.com/seoprocheck/bulk-schema-validator
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

__version__ = "1.0.0"
UA = ("Mozilla/5.0 (compatible; bulk-schema-validator/" + __version__ +
      "; +https://github.com/seoprocheck/bulk-schema-validator)")

# Google rich-result types: required / recommended properties (practical subset)
RULES = {
    "Article":        {"req": ["headline"], "rec": ["image", "datePublished", "author"]},
    "NewsArticle":    {"req": ["headline"], "rec": ["image", "datePublished", "author"]},
    "BlogPosting":    {"req": ["headline"], "rec": ["image", "datePublished", "author"]},
    "Product":        {"req": ["name"], "rec": ["image", "offers", "aggregateRating", "review"]},
    "Offer":          {"req": ["price", "priceCurrency"], "rec": ["availability"]},
    "FAQPage":        {"req": ["mainEntity"], "rec": []},
    "Question":       {"req": ["name", "acceptedAnswer"], "rec": []},
    "Answer":         {"req": ["text"], "rec": []},
    "HowTo":          {"req": ["name", "step"], "rec": ["image", "totalTime"]},
    "Recipe":         {"req": ["name", "image"], "rec": ["recipeIngredient", "recipeInstructions", "aggregateRating"]},
    "VideoObject":    {"req": ["name", "thumbnailUrl", "uploadDate"], "rec": ["description", "duration", "contentUrl"]},
    "Event":          {"req": ["name", "startDate", "location"], "rec": ["image", "offers", "endDate"]},
    "LocalBusiness":  {"req": ["name", "address"], "rec": ["telephone", "openingHoursSpecification", "geo", "priceRange"]},
    "JobPosting":     {"req": ["title", "datePosted", "description", "hiringOrganization", "jobLocation"], "rec": ["baseSalary", "validThrough"]},
    "BreadcrumbList": {"req": ["itemListElement"], "rec": []},
    "Review":         {"req": ["reviewRating", "author"], "rec": ["itemReviewed"]},
    "AggregateRating": {"req": ["ratingValue"], "rec": ["reviewCount", "ratingCount"]},
}


class LDParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_ld = False
        self.buf = ""
        self.blocks: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and (dict(attrs).get("type") or "").lower().strip() == "application/ld+json":
            self.in_ld, self.buf = True, ""

    def handle_endtag(self, tag):
        if tag == "script" and self.in_ld:
            self.in_ld = False
            if self.buf.strip():
                self.blocks.append(self.buf)

    def handle_data(self, data):
        if self.in_ld:
            self.buf += data


def nodes_of(node):
    """Yield every dict with an @type, recursively."""
    if isinstance(node, list):
        for x in node:
            yield from nodes_of(x)
    elif isinstance(node, dict):
        if node.get("@type"):
            yield node
        for v in node.values():
            yield from nodes_of(v)


def validate_url(url: str, timeout: int) -> dict:
    issues, types_found = [], []
    try:
        req = Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
        with urlopen(req, timeout=timeout) as resp:
            html = resp.read(3_000_000).decode(
                resp.headers.get_content_charset() or "utf-8", errors="replace")
    except (URLError, HTTPError, OSError) as e:
        return {"url": url, "error": str(e)[:120], "types": [], "issues": []}
    p = LDParser()
    try:
        p.feed(html)
    except Exception:
        pass
    if not p.blocks:
        issues.append({"level": "warn", "msg": "no JSON-LD found on page"})
    for i, block in enumerate(p.blocks, 1):
        try:
            data = json.loads(block)
        except json.JSONDecodeError as e:
            issues.append({"level": "error", "msg": f"block {i}: invalid JSON ({e.msg} @ line {e.lineno})"})
            continue
        top_ctx = isinstance(data, dict) and data.get("@context")
        if not top_ctx and isinstance(data, dict):
            issues.append({"level": "warn", "msg": f"block {i}: missing @context"})
        for node in nodes_of(data):
            t = node["@type"]
            tnames = [t] if isinstance(t, str) else [x for x in t if isinstance(x, str)]
            for tn in tnames:
                tn = tn.rsplit("/", 1)[-1]
                types_found.append(tn)
                rule = RULES.get(tn)
                if not rule:
                    continue
                for r in rule["req"]:
                    if r not in node or node[r] in (None, "", []):
                        issues.append({"level": "error",
                                       "msg": f"{tn}: missing REQUIRED property '{r}'"})
                missing_rec = [r for r in rule["rec"] if r not in node]
                if missing_rec:
                    issues.append({"level": "info",
                                   "msg": f"{tn}: missing recommended {', '.join(missing_rec)}"})
    return {"url": url, "types": sorted(set(types_found)), "issues": issues, "error": None}


def read_sitemap(url: str, timeout: int) -> list[str]:
    req = Request(url, headers={"User-Agent": UA})
    with urlopen(req, timeout=timeout) as resp:
        xml = resp.read().decode("utf-8", errors="replace")
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)
    if "<sitemapindex" in xml.lower():
        pages = []
        for child in locs:
            try:
                req2 = Request(child, headers={"User-Agent": UA})
                with urlopen(req2, timeout=timeout) as r2:
                    pages += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>",
                                        r2.read().decode("utf-8", errors="replace"))
            except (URLError, HTTPError, OSError):
                continue
        return pages
    return locs


class C:
    on = sys.stdout.isatty()
    RED = "\033[31m" if on else ""
    YEL = "\033[33m" if on else ""
    GRN = "\033[32m" if on else ""
    DIM = "\033[2m" if on else ""
    BLD = "\033[1m" if on else ""
    RST = "\033[0m" if on else ""


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="bulk-schema-validator",
                                description="Validate JSON-LD structured data across many URLs.")
    p.add_argument("urls", nargs="*")
    p.add_argument("--sitemap", help="validate every URL in this sitemap")
    p.add_argument("--file", help="file with one URL per line")
    p.add_argument("--max", type=int, default=100, help="max URLs (default 100)")
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--timeout", type=int, default=20)
    p.add_argument("--json", action="store_true")
    p.add_argument("--errors-only", action="store_true", help="print only URLs with errors")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args(argv)

    urls = list(args.urls)
    if args.file:
        with open(args.file, encoding="utf-8") as fh:
            urls += [l.strip() for l in fh if l.strip() and not l.startswith("#")]
    if args.sitemap:
        try:
            urls += read_sitemap(args.sitemap, args.timeout)
        except (URLError, HTTPError, OSError) as e:
            print(f"error: could not read sitemap: {e}", file=sys.stderr)
            return 2
    urls = [u if u.startswith(("http://", "https://")) else "https://" + u for u in urls]
    dropped = max(0, len(urls) - args.max)
    urls = urls[:args.max]
    if not urls:
        p.error("no URLs — pass URLs, --file, or --sitemap")

    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(validate_url, u, args.timeout): u for u in urls}
        for fut in as_completed(futs):
            results.append(fut.result())
    results.sort(key=lambda r: urls.index(r["url"]))

    n_err = sum(1 for r in results
                if r["error"] or any(i["level"] == "error" for i in r["issues"]))
    if args.json:
        print(json.dumps({"checked": len(results), "with_errors": n_err,
                          "truncated": dropped, "results": results}, indent=2))
        return 1 if n_err else 0

    print(f"\n{C.BLD}Bulk Schema Validation{C.RST}  {C.DIM}{len(results)} URL(s)"
          + (f" · {dropped} dropped by --max" if dropped else "") + f"{C.RST}")
    print("=" * 72)
    for r in results:
        errs = [i for i in r["issues"] if i["level"] == "error"]
        warns = [i for i in r["issues"] if i["level"] == "warn"]
        infos = [i for i in r["issues"] if i["level"] == "info"]
        bad = bool(r["error"] or errs)
        if args.errors_only and not bad:
            continue
        mark = f"{C.RED}✗{C.RST}" if bad else (f"{C.YEL}!{C.RST}" if warns else f"{C.GRN}✓{C.RST}")
        print(f"  {mark} {r['url']}")
        if r["error"]:
            print(f"      {C.RED}unreachable: {r['error']}{C.RST}")
            continue
        if r["types"]:
            print(f"      {C.DIM}types: {', '.join(r['types'])}{C.RST}")
        for i in errs:
            print(f"      {C.RED}error:{C.RST} {i['msg']}")
        for i in warns:
            print(f"      {C.YEL}warn:{C.RST}  {i['msg']}")
        for i in infos[:3]:
            print(f"      {C.DIM}info:  {i['msg']}{C.RST}")
    print("-" * 72)
    print(f"  {len(results)} checked · {n_err} with errors\n")
    return 1 if n_err else 0


if __name__ == "__main__":
    raise SystemExit(main())
