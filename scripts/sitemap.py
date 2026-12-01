#!/usr/bin/env python3
"""Write sitemap.xml: all site pages, localized homepages, localized blog indexes, and blog posts,
with xhtml:link hreflang alternates for multilingual pages.

scripts/blog.py, scripts/i18n.py and scripts/changelog.py run this.
After changing a page by hand, run it from the site's root: python3 scripts/sitemap.py
"""
import datetime
import re
import subprocess
from pathlib import Path

import locales

ROOT = Path(__file__).resolve().parent.parent
SITE = locales.SITE
STATIC_PAGES = {
    "privacy.html": "privacy.html",
    "terms.html": "terms.html",
    "support.html": "support.html",
    "delete-account.html": "delete-account.html",
    "changelog.html": "changelog.html",
}


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def last_change(path):
    """The day of the page's last commit, or today while it has changes not committed yet."""
    if not (ROOT / path).exists():
        return datetime.date.today().isoformat()
    if git("status", "--porcelain", "--", path):
        return datetime.date.today().isoformat()
    return git("log", "-1", "--format=%cs", "--", path) or datetime.date.today().isoformat()


def post_meta(path):
    head = path.read_text(encoding="utf-8").split("\n---\n", 1)[0]
    meta = dict(re.findall(r"(?m)^(slug|date|updated): *(\S+)$", head))
    for k in list(meta):
        meta[k] = meta[k].strip('"\'')
    return meta


def url_entry(loc, day, rel_path=None, avail_codes=None):
    lines = [
        "  <url>",
        f"    <loc>{loc}</loc>",
        f"    <lastmod>{day}</lastmod>",
    ]
    if rel_path is not None and avail_codes and len(avail_codes) > 1:
        for code in avail_codes:
            hreflang = locales.LOCALE_BY_CODE[code]["hreflang"]
            lines.append(f'    <xhtml:link rel="alternate" hreflang="{hreflang}" href="{locales.page_url(code, rel_path)}"/>')
        lines.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{locales.page_url("en", rel_path)}"/>')
    lines.append("  </url>")
    return "\n".join(lines) + "\n"


def write():
    entries = []

    # 1. Homepages (en + all generated localized homepages)
    home_langs = ["en"] + [
        loc["code"] for loc in locales.TRANSLATED_LOCALES
        if (ROOT / loc["prefix"] / "index.html").exists()
    ]
    for code in home_langs:
        prefix = locales.LOCALE_BY_CODE[code]["prefix"]
        rel_file = f"{prefix}/index.html" if prefix else "index.html"
        entries.append(url_entry(locales.page_url(code, ""), last_change(rel_file), "", home_langs))

    # 2. Root-only English legal/support/changelog pages
    for url_path, file_path in STATIC_PAGES.items():
        entries.append(url_entry(f"{SITE}/{url_path}", last_change(file_path)))

    # 3. Blog indexes (en + all generated localized blog indexes)
    blog_index_langs = ["en"] + [
        loc["code"] for loc in locales.TRANSLATED_LOCALES
        if (ROOT / loc["prefix"] / "blog" / "index.html").exists()
    ]
    for code in blog_index_langs:
        prefix = locales.LOCALE_BY_CODE[code]["prefix"]
        rel_file = f"{prefix}/blog/index.html" if prefix else "blog/index.html"
        entries.append(url_entry(locales.page_url(code, "blog/"), last_change(rel_file), "blog/", blog_index_langs))

    # 4. Blog posts (en + all localized posts)
    posts_by_lang = {}
    slug_langs = {}
    for loc in locales.LOCALES:
        code = loc["code"]
        prefix = loc["prefix"]
        posts_dir = ROOT / "blog" / "posts" if code == "en" else ROOT / "blog" / "posts" / code
        if not posts_dir.exists():
            continue
        items = []
        for md in sorted(posts_dir.glob("*.md"), reverse=True):
            meta = post_meta(md)
            if "slug" not in meta or "date" not in meta:
                continue
            html_file = (ROOT / prefix / "blog" / f"{meta['slug']}.html") if prefix else (ROOT / "blog" / f"{meta['slug']}.html")
            if not html_file.exists():
                continue
            items.append(meta)
            slug_langs.setdefault(meta["slug"], []).append(code)
        if items:
            posts_by_lang[code] = items

    for loc in locales.LOCALES:
        code = loc["code"]
        for meta in posts_by_lang.get(code, []):
            slug = meta["slug"]
            rel_path = f"blog/{slug}.html"
            avail = [l["code"] for l in locales.LOCALES if l["code"] in slug_langs.get(slug, [])]
            entries.append(url_entry(locales.page_url(code, rel_path), meta.get("updated") or meta["date"], rel_path, avail))

    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "".join(entries)
        + "</urlset>\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    write()
