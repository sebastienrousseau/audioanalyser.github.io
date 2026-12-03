"""Check built HTML for the URL defects Ahrefs Site Audit reports.

Usage: python3 scripts/check-seo.py [site_dir] [base_url]

Reads every HTML page under site_dir (default: docs) and its sitemap.xml,
then fails (exit 1) when:

- an internal link points at /x/index.html or /x.html instead of /x/
  (Ahrefs: "Canonical URL has no incoming internal links");
- a sitemap <loc> is not the canonical URL of a built page
  (Ahrefs: "Non-canonical page in sitemap");
- an hreflang alternate is empty or is not the page's own canonical
  (Ahrefs: "Hreflang to non-canonical", "Self-reference hreflang missing");
- og:url differs from the page's canonical
  (Ahrefs: "Open Graph URL not matching canonical");
- a URL points at a development host (127.0.0.1, localhost, 0.0.0.0).
  Only URLs the page publishes count: attribute values (href, src,
  content...) and JSON-LD. Prose and code that name a local server, as
  this site's documentation does for the dashboard and Ollama, are text
  that no crawler follows.

Standard library only.
"""

import argparse
import pathlib
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urlsplit

DEV_HOST_RE = re.compile(r"https?://(127\.0\.0\.1|localhost|0\.0\.0\.0)[:/]")
LOC_RE = re.compile(r"<loc>([^<]+)</loc>")
# Attributes whose value is a URL, or a list or text of them (srcset,
# meta content).
URL_ATTRS = {"href", "src", "srcset", "content", "action", "poster", "data"}


class HeadParser(HTMLParser):
    """Collect canonical, og:url, hreflang alternates and <a href>s."""

    def __init__(self):
        super().__init__()
        self.canonical = None
        self.og_url = None
        self.hreflangs = []
        self.links = []
        self.urls = []
        self._in_jsonld = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.urls.extend(v for k, v in attrs if k in URL_ATTRS and v)
        self._in_jsonld = tag == "script" and a.get("type") == "application/ld+json"
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")
        elif tag == "link" and "hreflang" in a:
            self.hreflangs.append(a.get("href") or "")
        elif tag == "meta" and a.get("property") == "og:url":
            self.og_url = a.get("content")

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_jsonld = False

    def handle_data(self, data):
        if self._in_jsonld:
            self.urls.append(data)


def parse(path):
    parser = HeadParser()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser


def non_canonical_link(href, host):
    """Return True for an internal link written as index.html or x.html."""
    parts = urlsplit(href)
    if parts.scheme not in ("", "http", "https") or parts.netloc not in ("", host):
        return False
    return parts.path.endswith("/index.html") or (
        parts.path.endswith(".html") and parts.path != "/404.html"
    )


def page_errors(rel, page, host):
    errors = []
    bad = sorted({h for h in page.links if non_canonical_link(h, host)})
    if bad:
        errors.append(f"{rel}: non-canonical internal links {bad}")
    for href in page.hreflangs:
        if href != page.canonical:
            errors.append(
                f"{rel}: hreflang href {href!r} is not canonical {page.canonical!r}"
            )
    if page.og_url is not None and page.og_url != page.canonical:
        errors.append(
            f"{rel}: og:url {page.og_url!r} is not canonical {page.canonical!r}"
        )
    return errors


def check(site_dir, base_url):
    host = urlsplit(base_url).netloc
    errors, canonicals = [], set()
    for path in sorted(site_dir.rglob("*.html")):
        rel = path.relative_to(site_dir).as_posix()
        page = parse(path)
        if any(DEV_HOST_RE.search(u) for u in page.urls):
            errors.append(f"{rel}: development host URL in output")
        if page.canonical:
            canonicals.add(page.canonical)
        errors.extend(page_errors(rel, page, host))
    sitemap = site_dir / "sitemap.xml"
    for loc in LOC_RE.findall(sitemap.read_text(encoding="utf-8")):
        if loc not in canonicals:
            errors.append(f"sitemap.xml: {loc} is not the canonical URL of any page")
    return errors


def main(argv):
    cli = argparse.ArgumentParser(
        description="Check built HTML for Ahrefs URL defects."
    )
    cli.add_argument("site_dir", nargs="?", default="docs", type=pathlib.Path)
    cli.add_argument("base_url", nargs="?", default="https://audioanalyser.pro")
    args = cli.parse_args(argv[1:])
    site_dir = args.site_dir
    errors = check(site_dir, args.base_url)
    for e in errors:
        print(e)
    print(f"check-seo: {len(errors)} problem(s) in {site_dir}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
