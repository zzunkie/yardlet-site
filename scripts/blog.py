#!/usr/bin/env python3
"""Write the blog from blog/posts/*.md (English) and blog/posts/<lang>/*.md (localized):
- blog/<slug>.html, blog/index.html, blog/feed.xml, llms.txt (English)
- <lang>/blog/<slug>.html, <lang>/blog/index.html, <lang>/blog/feed.xml (localized)
- sitemap.xml

Run from the site's root after adding or changing a post: python3 scripts/blog.py
Pass --regen-og to regenerate existing English blog/og/<slug>.png images.
"""
import datetime
import html
import json
import math
import re
import sys
from pathlib import Path

import locales
import sitemap

ROOT = Path(__file__).resolve().parent.parent
SITE = locales.SITE
FONTS = ROOT / "scripts" / "fonts"
I18N_DIR = ROOT / "i18n"


# --- Markdown ---------------------------------------------------------------------------------------------

def strip_outer_quotes(val):
    val = val.strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
        quote = val[0]
        val = val[1:-1]
        if quote == '"':
            val = val.replace('\\"', '"')
    return val


def front_matter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        sys.exit("a post must start with a --- front matter block")
    meta = {}
    for line in m.group(1).splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep:
            continue
        meta[key.strip()] = strip_outer_quotes(value)
    for key in ("title", "slug", "date", "description"):
        if not meta.get(key):
            sys.exit(f"front matter needs {key}")
    return meta, text[m.end():]


def inline(text, lang="en", localized_slugs=None):
    out = []
    prefix = locales.LOCALE_BY_CODE[lang]["prefix"]

    def rewrite_href(m):
        label, href = m.group(1), m.group(2)
        if prefix and localized_slugs:
            post_m = re.match(r"^(?:https://yardlet\.app)?/blog/([a-z0-9-]+)\.html$", href)
            if post_m and post_m.group(1) in localized_slugs:
                href = f"/{prefix}/blog/{post_m.group(1)}.html"
        return f'<a href="{href}">{label}</a>'

    for part in re.split(r"(`[^`]+`)", text):
        if len(part) > 1 and part.startswith("`") and part.endswith("`"):
            # Short code stays on one line; a long one may break, or it would push a phone's page wider.
            cls = ' class="long"' if len(part) > 26 else ""
            out.append(f"<code{cls}>{html.escape(part[1:-1], quote=False)}</code>")
            continue
        part = html.escape(part, quote=False)
        part = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", part)
        part = re.sub(r"\[([^\]]+)\]\(((?:https?://|/|\.\./)[^)\s]+)\)", rewrite_href, part)
        part = re.sub(r"\[\^(\w+)\]", r'<sup class="fn"><a href="#note-\1">\1</a></sup>', part)
        out.append(part)
    return "".join(out)


KEYWORDS = {
    "swift": {"static", "let", "var", "func", "guard", "else", "return", "public", "private", "internal", "struct",
              "class", "enum", "extension", "import", "if", "in", "for", "while", "init", "self", "true", "false",
              "nil", "try", "await", "async", "throws", "some", "any"},
    "python": {"import", "from", "def", "return", "for", "in", "if", "elif", "else", "and", "or", "not", "continue",
               "break", "while", "with", "as", "class", "None", "True", "False", "lambda", "try", "except"},
}
TOKEN = {
    "swift": re.compile(r'(?P<c>//[^\n]*)|(?P<s>"(?:\\.|[^"\\\n])*")|(?P<a>@\w+)|(?P<n>\b\d+(?:\.\d+)?\b)|(?P<w>\b[A-Za-z_]\w*\b)'),
    "python": re.compile(r'(?P<c>#[^\n]*)|(?P<s>[rbf]?"(?:\\.|[^"\\\n])*"|[rbf]?\'(?:\\.|[^\'\\\n])*\')|(?P<n>\b\d+(?:\.\d+)?\b)|(?P<w>\b[A-Za-z_]\w*\b)'),
}


def highlight(code, lang):
    """Colors for the languages the posts use; anything else is set as it is."""
    pattern = TOKEN.get(lang)
    if not pattern:
        return html.escape(code, quote=False)
    out, last = [], 0
    for m in pattern.finditer(code):
        out.append(html.escape(code[last:m.start()], quote=False))
        text = html.escape(m.group(0), quote=False)
        kind = m.lastgroup
        if kind == "w":
            word = m.group(0)
            if word in KEYWORDS[lang]:
                out.append(f'<span class="hl-k">{text}</span>')
            elif lang == "swift" and word[0].isupper():
                out.append(f'<span class="hl-t">{text}</span>')
            else:
                out.append(text)
        else:
            out.append(f'<span class="hl-{kind}">{text}</span>')
        last = m.end()
    out.append(html.escape(code[last:], quote=False))
    return "".join(out)


LANGUAGE_NAMES = {"swift": "Swift", "python": "Python", "": "Output", "text": "Output", "sh": "Shell"}


def table_html(rows, lang="en", localized_slugs=None, table_aria="Table"):
    """A | table |: the first row is the head and the second its |---| rule; a wide table scrolls on its own."""
    head, rule, body = rows[0], rows[1], rows[2:]
    right = [cell.endswith(":") for cell in rule]

    wrap = " wrap" if len(head) >= 5 else ""  # too many columns to keep each cell on one line
    labels = [html.escape(re.sub(r"\[\^\w+\]|[`*]", "", c), quote=True) for c in head] if wrap else []

    def cells(row, tag):
        def attrs(j):
            num = ' class="num"' if j < len(right) and right[j] else ""
            label = f' data-label="{labels[j]}"' if tag == "td" and j < len(labels) else ""
            return num + label
        def content(c):
            rendered = inline(c, lang, localized_slugs)
            return f"<span>{rendered}</span>" if wrap and tag == "td" else rendered
        return "".join(f"<{tag}{attrs(j)}>{content(c)}</{tag}>" for j, c in enumerate(row))
    return (f'<div class="table{wrap}" role="region" aria-label="{html.escape(table_aria, quote=True)}" tabindex="0"><table>'
            f"<thead><tr>{cells(head, 'th')}</tr></thead><tbody>"
            + "".join(f"<tr>{cells(r, 'td')}</tr>" for r in body) + "</tbody></table></div>")


def make_anchor(title, seen):
    ascii_slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if ascii_slug:
        base = ascii_slug
    else:
        uni_slug = re.sub(r"[^\w]+", "-", title.lower(), flags=re.U).strip("-")
        base = uni_slug or f"section-{len(seen) + 1}"
    anchor = base
    n = 2
    while anchor in seen:
        anchor = f"{base}-{n}"
        n += 1
    seen.add(anchor)
    return anchor


def body_html(markdown, lang="en", ui=None, blog_ui=None, localized_slugs=None):
    blocks, para, items, ol_items, note, notes = [], [], [], [], [], []
    lines = markdown.split("\n")
    seen_anchors = set()

    copy_label = (ui or {}).get("copy", "Copy")
    copied_label = (ui or {}).get("copied", "Copied")
    fallback_label = (ui or {}).get("select_copy", "Select and copy")
    table_aria = (blog_ui or {}).get("table_aria", "Table")
    output_label = (blog_ui or {}).get("code_output", "Output")
    copy_attrs = (
        f'data-label-copy="{html.escape(copy_label, quote=True)}" '
        f'data-label-copied="{html.escape(copied_label, quote=True)}" '
        f'data-label-fallback="{html.escape(fallback_label, quote=True)}"'
    )

    def note_item(name, text):
        value = f' value="{name}"' if name.isdigit() else ""
        return f'<li id="note-{name}"{value}>{inline(text, lang, localized_slugs)}</li>\n'

    def flush():
        if notes:
            blocks.append('<ol class="notes">\n' + "".join(note_item(*n) for n in notes) + "</ol>")
            notes.clear()
        if para:
            blocks.append(f"<p>{inline(' '.join(para), lang, localized_slugs)}</p>")
            para.clear()
        if items:
            blocks.append("<ul>\n" + "".join(f"<li>{inline(x, lang, localized_slugs)}</li>\n" for x in items) + "</ul>")
            items.clear()
        if ol_items:
            blocks.append("<ol>\n" + "".join(f"<li>{inline(x, lang, localized_slugs)}</li>\n" for x in ol_items) + "</ol>")
            ol_items.clear()
        if note:
            paragraphs = [p for p in "\n".join(note).split("\n\n") if p.strip()]
            blocks.append('<aside class="note">' + "".join(
                f"<p>{inline(' '.join(p.split()), lang, localized_slugs)}</p>" for p in paragraphs
            ) + "</aside>")
            note.clear()

    i = 0
    while i < len(lines):
        line = lines[i]
        ol_match = re.match(r"^\d+\.\s+(.*)", line)
        if line.startswith("```"):
            flush()
            lang_name, _, given = line[3:].strip().partition(" ")
            code = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            default_label = output_label if lang_name in ("", "text") else LANGUAGE_NAMES.get(lang_name, lang_name.capitalize())
            label = given.strip() or default_label
            blocks.append(f'<figure class="code"><figcaption><span>{html.escape(label)}</span>'
                          f'<button class="copy" type="button" {copy_attrs} hidden>{html.escape(copy_label)}</button></figcaption>'
                          f'<pre><code>{highlight(chr(10).join(code), lang_name)}</code></pre></figure>')
        elif line.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            i -= 1
            blocks.append(table_html(rows, lang, localized_slugs, table_aria))
        elif re.match(r"\[\^\w+\]: ", line):
            if para or items or ol_items or note:
                flush()
            name, text = re.match(r"\[\^(\w+)\]: (.*)", line).groups()
            notes.append((name, text.strip()))
        elif line.startswith("  ") and notes and line.strip():
            notes[-1] = (notes[-1][0], notes[-1][1] + " " + line.strip())
        elif line.startswith("> ") or line == ">":
            if para or items or ol_items or notes:
                flush()
            note.append(line[2:] if line.startswith("> ") else "")
        elif line.startswith("### "):
            flush()
            blocks.append(f"<h3>{inline(line[4:].strip(), lang, localized_slugs)}</h3>")
        elif line.startswith("## "):
            flush()
            title = line[3:].strip()
            anchor = make_anchor(title, seen_anchors)
            blocks.append(f'<h2 id="{anchor}"><a class="anchor" href="#{anchor}" aria-hidden="true">#</a>{inline(title, lang, localized_slugs)}</h2>')
        elif line.startswith("- "):
            if para or ol_items or note or notes:
                flush()
            items.append(line[2:].strip())
        elif line.startswith("  ") and items and line.strip():
            items[-1] += " " + line.strip()
        elif ol_match:
            if para or items or note or notes:
                flush()
            ol_items.append(ol_match.group(1).strip())
        elif line.startswith("  ") and ol_items and line.strip():
            ol_items[-1] += " " + line.strip()
        elif not line.strip():
            if not note:
                flush()
            else:
                note.append("")
        else:
            if items or ol_items or note or notes:
                flush()
            para.append(line.strip())
        i += 1
    flush()
    return "\n".join(blocks)


def reading_minutes(markdown):
    prose = re.sub(r"```.*?```", "", markdown, flags=re.S)
    prose = re.sub(r"\]\([^)\s]+\)", "]", prose)
    cjk = len(re.findall(r"[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\uac00-\ud7af]", prose))
    non_cjk = re.sub(r"[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\uac00-\ud7af]", " ", prose)
    words = len(re.findall(r"\w+", non_cjk))
    return max(1, math.ceil(cjk / 500 + words / 230))


# --- Share images -----------------------------------------------------------------------------------------

def share_image(post, path, regen=False):
    """A 1200x630 card for links to the post. Preserves existing English OG PNGs unless regen=True."""
    if path.exists() and not regen:
        return True
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        print("Pillow is not installed: share images left as they are")
        return path.exists()
    w, h = 1200, 630
    img = Image.new("RGB", (w, h), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, h - 10, w, h], fill=(221, 226, 234))
    icon = Image.open(ROOT / "assets" / "icon-256.png").convert("RGBA").resize((64, 64), Image.LANCZOS)
    img.paste(icon, (80, 72), icon)
    label = ImageFont.truetype(str(FONTS / "Inter-SemiBold.ttf"), 30)
    draw.text((164, 87), "Yardlet blog", font=label, fill=(75, 75, 82))
    size = 68
    while True:
        font = ImageFont.truetype(str(FONTS / "InterDisplay-Bold.ttf"), size)
        words, lines, line = post["title"].split(), [], ""
        for word in words:
            test = (line + " " + word).strip()
            if draw.textlength(test, font=font) <= w - 160:
                line = test
            else:
                lines.append(line)
                line = word
        lines.append(line)
        if len(lines) <= 4 or size <= 44:
            break
        size -= 4
    y = 200
    for line in lines:
        draw.text((80, y), line, font=font, fill=(29, 29, 31))
        y += int(size * 1.12)
    small = ImageFont.truetype(str(FONTS / "Inter-Medium.ttf"), 26)
    draw.text((80, h - 84), f"{locales.format_date(post['day'], 'en')} · {post['minutes']} min read", font=small, fill=(107, 107, 115))
    tag = "yardlet.app"
    draw.text((w - 80 - draw.textlength(tag, font=small), h - 84), tag, font=small, fill=(107, 107, 115))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, optimize=True)
    return True


# --- Pages ------------------------------------------------------------------------------------------------

def load_i18n(lang):
    path = I18N_DIR / f"{lang}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return json.loads((I18N_DIR / "en.json").read_text(encoding="utf-8"))


def blog_frame(lang, d, title, description, rel_path, main, extra_head, current_index, available_codes):
    ui = d["ui"]
    blog_ui = d["blog"]
    home_path = locales.page_path(lang, "")
    blog_path = locales.page_path(lang, "blog/")
    canonical = locales.page_url(lang, rel_path)
    feed_url = locales.page_url(lang, "blog/feed.xml")
    hreflang_block = locales.hreflang_links(rel_path, available_codes)
    switcher = locales.lang_switcher_html(lang, rel_path, ui["aria_language"], available_codes)
    current_blog_attr = ' aria-current="page"' if current_index else ""
    esc = lambda s: html.escape(s, quote=True)

    return f'''<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; img-src 'self'; style-src 'self'; base-uri 'none'; form-action 'none'">
<title>{html.escape(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{canonical}">
{hreflang_block}
<link rel="alternate" type="application/atom+xml" title="{esc(blog_ui["title"])}" href="{feed_url}">
{extra_head}
<link rel="icon" type="image/svg+xml" href="/assets/favicon.svg">
<link rel="icon" type="image/png" sizes="64x64" href="/assets/favicon.png">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#161618" media="(prefers-color-scheme: dark)">
<link rel="stylesheet" href="/style.css">
<link rel="stylesheet" href="/blog.css">
<script src="/site.js" defer></script>
</head>
<body>
<a class="skip-link" href="#main">{html.escape(ui["skip_to_content"])}</a>

<div class="desk">
  <div class="win">
    <aside class="side" aria-label="{esc(ui["aria_sections"])}">
      <div class="side-inner">
        <a class="brand" href="{home_path}"><img src="/assets/favicon.svg" alt="" width="22" height="22">Yardlet</a>
        <!-- side:start -->
        <nav class="tasks" aria-label="{esc(ui["aria_home_sections"])}">
          <p class="group">yardlet.app</p>
          <ul>
            <li><a class="task" href="{home_path}#what"><svg viewBox="0 0 16 16" aria-hidden="true"><rect x="1.75" y="2.75" width="12.5" height="10.5" rx="2.25"/><path d="M5.75 2.75v10.5"/></svg>{html.escape(ui["nav_what"])}</a></li>
            <li><a class="task" href="{home_path}#accounts"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="5.75" r="2.75"/><path d="M2.75 14c.6-2.6 2.7-4 5.25-4s4.65 1.4 5.25 4"/></svg>{html.escape(ui["nav_accounts"])}</a></li>
            <li><a class="task" href="{home_path}#together"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.25 5.25h9.5m-2.5-2.5 2.5 2.5-2.5 2.5M13.75 10.75h-9.5m2.5-2.5-2.5 2.5 2.5 2.5"/></svg>{html.escape(ui["nav_together"])}</a></li>
            <li><a class="task" href="{home_path}#agents"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.75 14.25 5 8 8.25 1.75 5zM1.75 8 8 11.25 14.25 8M1.75 11 8 14.25 14.25 11"/></svg>{html.escape(ui["nav_agents"])}</a></li>
            <li><a class="task" href="{home_path}#approvals"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.5 3.25h11v7.5H8l-3.25 2.5v-2.5H2.5z"/><path d="M5.25 6.25h5.5M5.25 8.25h3.5"/></svg>{html.escape(ui["nav_approvals"])}</a></li>
            <li><a class="task" href="{home_path}#review"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2.25v6M5 5.25h6M5 12.75h6"/></svg>{html.escape(ui["nav_review"])}</a></li>
            <li><a class="task" href="{home_path}#browser"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.25"/><path d="M1.75 8h12.5M8 1.75c1.75 1.9 2.6 4 2.6 6.25S9.75 12.35 8 14.25C6.25 12.35 5.4 10.25 5.4 8S6.25 3.65 8 1.75z"/></svg>{html.escape(ui["nav_browser"])}</a></li>
            <li><a class="task" href="{home_path}#connectors"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5.5 1.75v3M10.5 1.75v3M3.75 4.75h8.5v3a4.25 4.25 0 0 1-8.5 0zM8 12v2.25"/></svg>{html.escape(ui["nav_connectors_long"])}</a></li>
            <li><a class="task" href="{home_path}#phone"><svg viewBox="0 0 16 16" aria-hidden="true"><rect x="4.25" y="1.75" width="7.5" height="12.5" rx="1.75"/><path d="M7 12h2"/></svg>{html.escape(ui["nav_phone"])}</a></li>
            <li><a class="task" href="{home_path}#trust"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.75 13.25 3.75v4c0 3.1-2.2 5.5-5.25 6.5-3.05-1-5.25-3.4-5.25-6.5v-4z"/></svg>{html.escape(ui["nav_trust"])}</a></li>
            <li><a class="task" href="{home_path}#install"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.75v8.5m0 0L4.75 7M8 10.25 11.25 7M2.75 13.75h10.5"/></svg>{html.escape(ui["nav_install"])}</a></li>
          </ul>
        </nav>
        <nav class="tasks" aria-label="{esc(ui["aria_documents"])}">
          <p class="group">{html.escape(ui["group_documents"])}</p>
          <ul>
            <li><a class="task" href="/privacy.html"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 1.75h5.25L12 4.5v9.75H4zM9.25 1.75V4.5H12M6 8h4M6 10.75h4"/></svg>{html.escape(ui["nav_privacy"])}</a></li>
            <li><a class="task" href="/terms.html"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 1.75h5.25L12 4.5v9.75H4zM9.25 1.75V4.5H12M6 8h4M6 10.75h4"/></svg>{html.escape(ui["nav_terms"])}</a></li>
            <li><a class="task" href="/changelog.html"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.25"/><path d="M8 4.75V8l2.25 1.5"/></svg>{html.escape(ui["nav_changelog"])}</a></li>
            <li><a class="task" href="{blog_path}"{current_blog_attr}><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 13.75h10M4.25 10.75l6.5-6.5 1.75 1.75-6.5 6.5H4.25z"/></svg>{html.escape(ui["nav_blog"])}</a></li>
          </ul>
        </nav>
        <!-- side:end -->
        <div class="side-foot">
          <p>{html.escape(ui["side_foot_license"])}</p>
          <p><a href="https://github.com/zzunkie/yardlet">github.com/zzunkie/yardlet</a></p>
        </div>
      </div>
    </aside>

    <div class="pane">
      <header class="bar">
        <details class="jump">
          <summary><img class="jump-mark" src="/assets/favicon.svg" alt="Yardlet" width="24" height="24"><span class="jump-title">{html.escape(ui["nav_blog"])}</span>
            <svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="m4.5 6.25 3.5 3.5 3.5-3.5"/></svg></summary>
          <ul>
            <li><a href="{home_path}#what">{html.escape(ui["nav_what"])}</a></li>
            <li><a href="{home_path}#accounts">{html.escape(ui["nav_accounts"])}</a></li>
            <li><a href="{home_path}#together">{html.escape(ui["nav_together"])}</a></li>
            <li><a href="{home_path}#agents">{html.escape(ui["nav_agents"])}</a></li>
            <li><a href="{home_path}#approvals">{html.escape(ui["nav_approvals"])}</a></li>
            <li><a href="{home_path}#review">{html.escape(ui["nav_review"])}</a></li>
            <li><a href="{home_path}#browser">{html.escape(ui["nav_browser"])}</a></li>
            <li><a href="{home_path}#connectors">{html.escape(ui["nav_connectors_long"])}</a></li>
            <li><a href="{home_path}#phone">{html.escape(ui["nav_phone"])}</a></li>
            <li><a href="{home_path}#trust">{html.escape(ui["nav_trust"])}</a></li>
            <li><a href="{home_path}#install">{html.escape(ui["nav_install"])}</a></li>
            <li class="sep"><a href="/privacy.html">{html.escape(ui["nav_privacy"])}</a></li>
            <li><a href="/terms.html">{html.escape(ui["nav_terms"])}</a></li>
            <li><a href="/changelog.html">{html.escape(ui["nav_changelog"])}</a></li>
            <li><a href="{blog_path}">{html.escape(ui["nav_blog"])}</a></li>
            <li><a href="https://github.com/zzunkie/yardlet">{html.escape(ui["nav_source_github"])}</a></li>
          </ul>
        </details>
        <p class="bar-title" aria-hidden="true"><span class="jump-title">{html.escape(ui["nav_blog"])}</span></p>
        <nav class="bar-links" aria-label="{esc(ui["aria_site"])}">
          {switcher}
          <a href="{home_path}">{html.escape(ui["nav_home"])}</a>
          <a href="https://github.com/zzunkie/yardlet">GitHub</a>
          <a class="btn btn-small bar-get" href="https://dl.yardlet.app/site/arm64">{html.escape(ui["nav_download"])}</a>
          <a class="btn btn-small bar-source" href="https://github.com/zzunkie/yardlet">GitHub</a>
        </nav>
      </header>

{main}

      <div class="doc-end">
        <footer class="foot">
          <nav class="foot-links" aria-label="{esc(ui["aria_footer"])}">
            <a href="{home_path}">{html.escape(ui["nav_home"])}</a>
            <a href="/privacy.html">{html.escape(ui["nav_privacy"])}</a>
            <a href="/terms.html">{html.escape(ui["nav_terms"])}</a>
            <a href="/changelog.html">{html.escape(ui["nav_changelog"])}</a>
            <a href="{blog_path}">{html.escape(ui["nav_blog"])}</a>
            <a href="/support.html">{html.escape(ui["nav_support"])}</a>
            <a href="https://github.com/zzunkie/yardlet">GitHub</a>
          </nav>
          <p>{html.escape(d["home"]["footer"]["p1"])}</p>
        </footer>
      </div>
    </div>
  </div>
</div>
</body>
</html>
'''


def meta_line(p, lang, blog_ui, kind=True):
    parts = []
    if kind:
        parts.append(f'<span class="kind">{html.escape(p.get("kind") or blog_ui["kind_default"])}</span>')
    parts.append(f'<span><time datetime="{p["day"].isoformat()}">{html.escape(locales.format_date(p["day"], lang))}</time></span>')
    parts.append(f'<span>{html.escape(blog_ui["min_read"].format(n=p["minutes"]))}</span>')
    return '<p class="post-meta">' + "".join(parts) + "</p>"


def render_about_paragraph(text, home_path):
    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"\[([^\]]+)\]\(home\)", lambda m: f'<a href="{home_path}">{m.group(1)}</a>', escaped)
    return escaped


def post_page(p, others, lang, d, available_codes):
    blog_ui = d["blog"]
    home_path = locales.page_path(lang, "")
    rel_path = f"blog/{p['slug']}.html"
    url = locales.page_url(lang, rel_path)
    # Reuse existing English OG image for all locales (avoids missing CJK glyphs and preserves PNGs).
    image = f"{SITE}/blog/og/{p['slug']}.png" if (ROOT / "blog" / "og" / f"{p['slug']}.png").exists() else f"{SITE}/screens/og.jpg"
    ld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "inLanguage": lang,
        "headline": p["title"],
        "description": p["description"],
        "datePublished": p["day"].isoformat(),
        "url": url,
        "image": image,
        "mainEntityOfPage": url,
        "author": {"@type": "Organization", "name": "Yardlet", "url": SITE + "/"},
        "publisher": {"@type": "Organization", "name": "Yardlet", "url": SITE + "/"},
    }
    if p.get("updated"):
        ld["dateModified"] = p["updated"]
    head = (
        f'<meta property="og:type" content="article">\n<meta property="og:site_name" content="Yardlet">\n'
        f'<meta property="og:url" content="{url}">\n<meta property="og:title" content="{html.escape(p["title"], quote=True)}">\n'
        f'<meta property="og:description" content="{html.escape(p["description"], quote=True)}">\n'
        f'<meta property="og:image" content="{image}">\n<meta property="og:image:width" content="1200">\n'
        f'<meta property="og:image:height" content="630">\n<meta property="article:published_time" content="{p["day"].isoformat()}">\n'
        + (f'<meta property="article:modified_time" content="{p["updated"]}">\n' if p.get("updated") else "")
        + f'<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:title" content="{html.escape(p["title"], quote=True)}">\n'
        f'<meta name="twitter:description" content="{html.escape(p["description"], quote=True)}">\n'
        f'<meta name="twitter:image" content="{image}">\n'
        f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'
    )
    i = others.index(p)
    newer = others[i - 1] if i > 0 else None
    nav_right = (
        f'<a href="{newer["slug"]}.html">{html.escape(newer["title"])} →</a>'
        if newer
        else f'<a href="feed.xml">{html.escape(blog_ui["feed"])}</a>'
    )
    about_p = render_about_paragraph(blog_ui["about"], home_path)
    main = (
        '<main class="doc blog" id="main">\n<article class="post">\n<header class="post-head">\n'
        f'{meta_line(p, lang, blog_ui)}\n<h1>{inline(p["title"], lang)}</h1>\n'
        f'<p class="dek">{inline(p["description"], lang)}</p>\n</header>\n'
        f'<div class="post-body">\n{p["body"]}\n</div>\n</article>\n'
        '<footer class="post-end">\n<div class="about">\n<img src="/assets/icon-256.png" alt="" width="44" height="44">\n'
        f'<div><p>{about_p}</p>\n<p class="links">'
        f'<a class="btn btn-small" href="{home_path}#install">{html.escape(blog_ui["download_btn"])}</a>'
        f'<a class="btn btn-small btn-quiet" href="https://github.com/zzunkie/yardlet">{html.escape(blog_ui["github_btn"])}</a></p></div>\n</div>\n'
        f'<nav class="post-nav" aria-label="{html.escape(blog_ui["posts_nav_aria"], quote=True)}">'
        f'<a href="./">{html.escape(blog_ui["all_posts"])}</a>{nav_right}</nav>\n</footer>\n</main>'
    )
    return blog_frame(lang, d, f'{p["title"]} · {blog_ui["title"]}', p["description"], rel_path, main, head, False, available_codes)


def index_page(posts, lang, d, available_codes):
    blog_ui = d["blog"]
    rel_path = "blog/"
    url = locales.page_url(lang, rel_path)
    items = "\n".join(
        f'<li>{meta_line(p, lang, blog_ui)}\n'
        f'<h2><a href="{p["slug"]}.html">{inline(p["title"], lang)}</a></h2>\n'
        f'<p>{inline(p["description"], lang)}</p></li>'
        for p in posts
    )
    main = (
        f'<main class="doc blog" id="main">\n<header class="blog-head">\n<h1>{html.escape(blog_ui["title"])}</h1>\n'
        f'<p>{html.escape(blog_ui["index_intro"])}</p>\n'
        f'<p class="feed"><a href="feed.xml">{html.escape(blog_ui["subscribe"])}</a></p>\n</header>\n'
        f'<ul class="post-list">\n{items}\n</ul>\n</main>'
    )
    desc = blog_ui["index_description"]
    head = (
        f'<meta property="og:type" content="website">\n<meta property="og:site_name" content="Yardlet">\n'
        f'<meta property="og:title" content="{html.escape(blog_ui["title"], quote=True)}">\n'
        f'<meta property="og:description" content="{html.escape(desc, quote=True)}">\n'
        f'<meta property="og:url" content="{url}">\n<meta property="og:image" content="{SITE}/screens/og.jpg">\n'
        f'<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:title" content="{html.escape(blog_ui["title"], quote=True)}">\n'
        f'<meta name="twitter:description" content="{html.escape(desc, quote=True)}">'
    )
    return blog_frame(lang, d, blog_ui["index_page_title"], desc, rel_path, main, head, True, available_codes)


def feed(posts, lang, blog_ui):
    blog_url = locales.page_url(lang, "blog/")
    feed_url = locales.page_url(lang, "blog/feed.xml")
    updated = (posts[0]["day"] if posts else datetime.date.today()).isoformat() + "T00:00:00Z"
    entries = "".join(
        "  <entry>\n"
        f"    <title>{html.escape(p['title'])}</title>\n"
        f'    <link href="{locales.page_url(lang, f"blog/{p["slug"]}.html")}"/>\n'
        f'    <id>{locales.page_url(lang, f"blog/{p["slug"]}.html")}</id>\n'
        f"    <updated>{p.get('updated') or p['day'].isoformat()}T00:00:00Z</updated>\n"
        f"    <summary>{html.escape(p['description'])}</summary>\n"
        f'    <content type="html">{html.escape(p["body"])}</content>\n'
        "  </entry>\n"
        for p in posts
    )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">\n'
        f"  <title>{html.escape(blog_ui['title'])}</title>\n"
        f'  <link href="{blog_url}"/>\n  <link rel="self" href="{feed_url}"/>\n'
        f"  <id>{blog_url}</id>\n  <updated>{updated}</updated>\n"
        "  <author><name>Yardlet</name></author>\n" + entries + "</feed>\n"
    )


def llms(posts):
    """The list of English posts at the end of llms.txt."""
    path = ROOT / "llms.txt"
    items = "".join(f'- [{p["title"]}]({SITE}/blog/{p["slug"]}.html): {p["description"]}\n' for p in posts)
    text, found = re.subn(r"(?ms)^## Blog posts\n.*\Z", lambda _: f"## Blog posts\n\n{items}", path.read_text(encoding="utf-8"))
    if not found:
        sys.exit("llms.txt no longer ends with its ## Blog posts section")
    path.write_text(text, encoding="utf-8")


def load_locale_posts(lang, d):
    posts_dir = ROOT / "blog" / "posts" if lang == "en" else ROOT / "blog" / "posts" / lang
    if not posts_dir.exists():
        return []
    raw = []
    for path in sorted(posts_dir.glob("*.md"), reverse=True):
        meta, body = front_matter(path.read_text(encoding="utf-8"))
        meta["day"] = datetime.date.fromisoformat(meta["date"])
        meta["minutes"] = reading_minutes(body)
        meta["_raw_body"] = body
        meta["_source"] = path
        raw.append(meta)
    localized_slugs = {p["slug"] for p in raw}
    for p in raw:
        p["body"] = body_html(p["_raw_body"], lang=lang, ui=d["ui"], blog_ui=d["blog"], localized_slugs=localized_slugs)
    raw.sort(key=lambda p: (p["day"], p["slug"]), reverse=True)
    return raw


def main():
    regen_og = "--regen-og" in sys.argv[1:]

    # 1. Load posts for every locale that has markdown sources.
    posts_by_lang = {}
    i18n_by_lang = {}
    for loc in locales.LOCALES:
        code = loc["code"]
        d = load_i18n(code)
        posts = load_locale_posts(code, d)
        if code == "en" or posts:
            posts_by_lang[code] = posts
            i18n_by_lang[code] = d

    index_langs = [loc["code"] for loc in locales.LOCALES if loc["code"] in posts_by_lang]
    slug_langs = {}
    for code, posts in posts_by_lang.items():
        for p in posts:
            slug_langs.setdefault(p["slug"], []).append(code)

    # 2. Ensure English OG images exist (without overwriting existing PNGs unless --regen-og).
    for p in posts_by_lang["en"]:
        p["image"] = share_image(p, ROOT / "blog" / "og" / f"{p['slug']}.png", regen=regen_og)

    # 3. Render every locale's blog pages and Atom feed.
    total_posts = 0
    for code in index_langs:
        posts = posts_by_lang[code]
        d = i18n_by_lang[code]
        prefix = locales.LOCALE_BY_CODE[code]["prefix"]
        out = (ROOT / prefix / "blog") if prefix else (ROOT / "blog")
        out.mkdir(parents=True, exist_ok=True)
        for p in posts:
            avail = [loc["code"] for loc in locales.LOCALES if loc["code"] in slug_langs.get(p["slug"], [])]
            (out / f"{p['slug']}.html").write_text(post_page(p, posts, code, d, avail), encoding="utf-8")
            total_posts += 1
        (out / "index.html").write_text(index_page(posts, code, d, index_langs), encoding="utf-8")
        (out / "feed.xml").write_text(feed(posts, code, d["blog"]), encoding="utf-8")

    llms(posts_by_lang["en"])
    sitemap.write()
    print(f"blog: {len(index_langs)} locales, {total_posts} post pages")


if __name__ == "__main__":
    main()
