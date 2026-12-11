#!/usr/bin/env python3
"""Render localized homepages (/<lang>/index.html) from i18n/<lang>.json and inject hreflang tags
and the language switcher into root index.html.

Run from the site's root: python3 scripts/i18n.py
"""
import html
import json
import re
import sys
from pathlib import Path

import locales
import sitemap

ROOT = Path(__file__).resolve().parent.parent
I18N_DIR = ROOT / "i18n"
SITE = locales.SITE
APP_VERSION = "0.11.29"
ANDROID_VERSION = "0.3.15"

STATIC_LINKS = {
    "dl_arm64": "https://dl.yardlet.app/site/arm64",
    "dl_intel": "https://dl.yardlet.app/site/x86_64",
    "privacy": "/privacy.html",
    "terms": "/terms.html",
    "support": "/support.html",
    "changelog": "/changelog.html",
    "github": "https://github.com/zzunkie/yardlet",
    "github_dev": "https://github.com/zzunkie/yardlet#development",
    "github_bug": "https://github.com/zzunkie/yardlet/issues/new?template=bug_report.yml",
    "android_group": "https://groups.google.com/g/yardlet-testers",
    "android_play": "https://play.google.com/apps/testing/com.zzunkie.yardlet.remote",
    "android_apk": f"https://github.com/zzunkie/yardlet/releases/download/android-v{ANDROID_VERSION}/yardlet-remote-{ANDROID_VERSION}.apk",
    "android_foss": f"https://github.com/zzunkie/yardlet/releases/download/android-v{ANDROID_VERSION}/yardlet-remote-{ANDROID_VERSION}-foss.apk",
    "android_release": f"https://github.com/zzunkie/yardlet/releases/tag/android-v{ANDROID_VERSION}",
}


def validate_shape(en_val, loc_val, path="root"):
    """Ensure every translated JSON has the exact same keys and list lengths as i18n/en.json."""
    if type(en_val) is not type(loc_val):
        sys.exit(f"i18n schema mismatch at {path}: expected {type(en_val).__name__}, got {type(loc_val).__name__}")
    if isinstance(en_val, dict):
        en_keys, loc_keys = set(en_val.keys()), set(loc_val.keys())
        if en_keys != loc_keys:
            missing = sorted(en_keys - loc_keys)
            extra = sorted(loc_keys - en_keys)
            sys.exit(f"i18n keys mismatch at {path}: missing={missing}, extra={extra}")
        for k in en_val:
            validate_shape(en_val[k], loc_val[k], f"{path}.{k}")
    elif isinstance(en_val, list):
        if len(en_val) != len(loc_val):
            sys.exit(f"i18n list length mismatch at {path}: expected {len(en_val)}, got {len(loc_val)}")
        for idx, (e, l) in enumerate(zip(en_val, loc_val)):
            validate_shape(e, l, f"{path}[{idx}]")


def load_locale_data(lang, en_schema=None):
    path = I18N_DIR / f"{lang}.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if en_schema is not None and lang != "en":
        validate_shape(en_schema, data, f"{lang}")
    return data


def resolve_link(target, lang):
    if target == "home":
        return locales.page_path(lang, "")
    if target == "blog":
        return locales.page_path(lang, "blog/")
    if target.startswith("blog:"):
        slug = target.split(":", 1)[1]
        return locales.page_path(lang, f"blog/{slug}.html")
    if target in STATIC_LINKS:
        return STATIC_LINKS[target]
    sys.exit(f"unknown i18n link key: {target!r}")


def rich(text, lang, preserve_newlines=False):
    """Render minimal safe inline markup (`code`, **bold**, [label](key)) to HTML."""
    out = []
    for part in re.split(r"(`[^`]+`)", text):
        if len(part) > 1 and part.startswith("`") and part.endswith("`"):
            out.append(f"<code>{html.escape(part[1:-1], quote=False)}</code>")
            continue
        escaped = html.escape(part, quote=False)
        escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
        escaped = re.sub(
            r"\[([^\]]+)\]\(([^)\s]+)\)",
            lambda m: f'<a href="{resolve_link(m.group(2), lang)}">{m.group(1)}</a>',
            escaped,
        )
        if preserve_newlines:
            escaped = escaped.replace("\n", "<br> ")
        out.append(escaped)
    return "".join(out)


def esc(text):
    return html.escape(text, quote=True)


def render_home(lang, d, available_codes):
    ui = d["ui"]
    m = d["meta"]
    ld = d["ld"]
    h = d["home"]

    canonical = locales.page_url(lang, "")
    blog_index = locales.page_path(lang, "blog/")
    hreflang_block = locales.hreflang_links("", available_codes)
    switcher = locales.lang_switcher_html(lang, "", ui["aria_language"], available_codes)

    app_ld = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "Yardlet",
        "inLanguage": lang,
        "url": canonical,
        "description": ld["description"],
        "applicationCategory": "DeveloperApplication",
        "applicationSubCategory": ld["applicationSubCategory"],
        "keywords": ld["keywords"],
        "operatingSystem": ld["operatingSystem"],
        "softwareVersion": APP_VERSION,
        "softwareRequirements": ld["softwareRequirements"],
        "releaseNotes": f"{SITE}/changelog.html",
        "image": f"{SITE}/screens/og.jpg",
        "screenshot": f"{SITE}/screens/hero-split-light.jpg",
        "downloadUrl": STATIC_LINKS["dl_arm64"],
        "featureList": ld["featureList"],
        "license": "https://opensource.org/licenses/MIT",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        "sameAs": [
            "https://github.com/zzunkie/yardlet",
            "https://apps.apple.com/app/id6830269853",
            "https://x.com/zzunkiedev",
            "https://dev.to/zzunkie",
            "https://www.producthunt.com/products/yardlet-2",
        ],
    }
    site_ld = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "Yardlet",
        "inLanguage": lang,
        "url": canonical,
    }
    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "inLanguage": lang,
        "mainEntity": [
            {
                "@type": "Question",
                "name": item["q"],
                "acceptedAnswer": {"@type": "Answer", "text": item["a"]},
            }
            for item in ld["faq"]
        ],
    }

    def dl_rows(pairs, indent="              "):
        return "\n".join(
            f"{indent}<div><dt>{rich(dt, lang)}</dt><dd>{rich(dd, lang)}</dd></div>"
            for dt, dd in pairs
        )

    def tool_rows(pairs, indent="                  "):
        return "\n".join(
            f"{indent}<div><dt><code>{html.escape(name)}</code></dt><dd>{rich(desc, lang)}</dd></div>"
            for name, desc in pairs
        )

    remove_items = []
    for idx, (key, val) in enumerate(h["trust"]["remove_rows"]):
        if idx < 3:
            key_html = f'<code class="key">{html.escape(key)}</code>'
        else:
            key_html = f'<span class="key">{rich(key, lang)}</span>'
        remove_items.append(f'                  <li>{key_html}<span class="val">{rich(val, lang)}</span></li>')
    remove_rows_html = "\n".join(remove_items)

    you = f'<span class="sr-only">{html.escape(ui["you_prefix"])}</span>'
    copy_attrs = (
        f'data-copy="brew install --cask zzunkie/tap/yardlet" '
        f'data-label-copy="{esc(ui["copy"])}" '
        f'data-label-copied="{esc(ui["copied"])}" '
        f'data-label-fallback="{esc(ui["select_copy"])}"'
    )
    pause_attrs = f'data-label-pause="{esc(ui["pause"])}" data-label-play="{esc(ui["play"])}"'
    dock_attrs = (
        f'data-download-label="{esc(ui["download_mac_full"])}" '
        f'data-next-prefix="{esc(ui["next_question_prefix"])}"'
    )

    w = h["what"]
    ag = h["agents"]
    ac = h["accounts"]
    tg = h["together"]
    rv = h["review"]
    br = h["browser"]
    cn = h["connectors"]
    ph = h["phone"]
    tr = h["trust"]
    ins = h["install"]
    ft = h["footer"]

    return f'''<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; connect-src 'self'; img-src 'self'; media-src 'self'; style-src 'self'; base-uri 'none'; form-action 'none'">
<title>{html.escape(m["title"])}</title>
<meta name="description" content="{esc(m["description"])}">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#fcfcfc" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#191a1c" media="(prefers-color-scheme: dark)">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Yardlet">
<meta property="og:url" content="{canonical}">
<meta property="og:title" content="{esc(m["og_title"])}">
<meta property="og:description" content="{esc(m["og_description"])}">
<meta property="og:image" content="{SITE}/screens/og.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(m["og_image_alt"])}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(m["og_title"])}">
<meta name="twitter:description" content="{esc(m["og_description"])}">
<meta name="twitter:image" content="{SITE}/screens/og.jpg">
<link rel="canonical" href="{canonical}">
{hreflang_block}
<script type="application/ld+json">
{json.dumps(app_ld, ensure_ascii=False, indent=2)}
</script>
<script type="application/ld+json">
{json.dumps(site_ld, ensure_ascii=False, indent=2)}
</script>
<script type="application/ld+json">
{json.dumps(faq_ld, ensure_ascii=False, indent=2)}
</script>
<link rel="icon" type="image/svg+xml" href="/assets/favicon.svg">
<link rel="icon" type="image/png" sizes="64x64" href="/assets/favicon.png">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<link rel="stylesheet" href="/style.css">
<link rel="stylesheet" href="/home.css">
<script src="/site.js" defer></script>
<script src="/home.js" defer></script>
</head>
<body class="home">
<a class="skip-link" href="#main">{html.escape(ui["skip_to_content"])}</a>

<div class="desk">
  <div class="win">
    <aside class="side" aria-label="{esc(ui["aria_sections"])}">
      <div class="side-inner">
        <a class="brand" href="./"><img src="/assets/favicon.svg" alt="" width="22" height="22">Yardlet</a>
        <!-- side:start -->
        <nav class="tasks" aria-label="{esc(ui["aria_on_this_page"])}">
          <p class="group">yardlet.app</p>
          <ul>
            <li><a class="task" href="#what"><svg viewBox="0 0 16 16" aria-hidden="true"><rect x="1.75" y="2.75" width="12.5" height="10.5" rx="2.25"/><path d="M5.75 2.75v10.5"/></svg>{html.escape(ui["nav_what"])}</a></li>
            <li><a class="task" href="#agents"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.75 14.25 5 8 8.25 1.75 5zM1.75 8 8 11.25 14.25 8M1.75 11 8 14.25 14.25 11"/></svg>{html.escape(ui["nav_agents"])}</a></li>
            <li><a class="task" href="#accounts"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="5.75" r="2.75"/><path d="M2.75 14c.6-2.6 2.7-4 5.25-4s4.65 1.4 5.25 4"/></svg>{html.escape(ui["nav_accounts"])}</a></li>
            <li><a class="task" href="#together"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.25 5.25h9.5m-2.5-2.5 2.5 2.5-2.5 2.5M13.75 10.75h-9.5m2.5-2.5-2.5 2.5 2.5 2.5"/></svg>{html.escape(ui["nav_together"])}</a></li>
            <li><a class="task" href="#review"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2.25v6M5 5.25h6M5 12.75h6"/></svg>{html.escape(ui["nav_review"])}</a></li>
            <li><a class="task" href="#browser"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.25"/><path d="M1.75 8h12.5M8 1.75c1.75 1.9 2.6 4 2.6 6.25S9.75 12.35 8 14.25C6.25 12.35 5.4 10.25 5.4 8S6.25 3.65 8 1.75z"/></svg>{html.escape(ui["nav_browser"])}</a></li>
            <li><a class="task" href="#connectors"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5.5 1.75v3M10.5 1.75v3M3.75 4.75h8.5v3a4.25 4.25 0 0 1-8.5 0zM8 12v2.25"/></svg>{html.escape(ui["nav_connectors"])}</a></li>
            <li><a class="task" href="#phone"><svg viewBox="0 0 16 16" aria-hidden="true"><rect x="4.25" y="1.75" width="7.5" height="12.5" rx="1.75"/><path d="M7 12h2"/></svg>{html.escape(ui["nav_phone"])}</a></li>
            <li><a class="task" href="#trust"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.75 13.25 3.75v4c0 3.1-2.2 5.5-5.25 6.5-3.05-1-5.25-3.4-5.25-6.5v-4z"/></svg>{html.escape(ui["nav_trust"])}</a></li>
            <li><a class="task" href="#install"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.75v8.5m0 0L4.75 7M8 10.25 11.25 7M2.75 13.75h10.5"/></svg>{html.escape(ui["nav_install"])}</a></li>
          </ul>
        </nav>
        <nav class="tasks" aria-label="{esc(ui["aria_documents"])}">
          <p class="group">{html.escape(ui["group_documents"])}</p>
          <ul>
            <li><a class="task" href="/privacy.html"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 1.75h5.25L12 4.5v9.75H4zM9.25 1.75V4.5H12M6 8h4M6 10.75h4"/></svg>{html.escape(ui["nav_privacy"])}</a></li>
            <li><a class="task" href="/terms.html"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 1.75h5.25L12 4.5v9.75H4zM9.25 1.75V4.5H12M6 8h4M6 10.75h4"/></svg>{html.escape(ui["nav_terms"])}</a></li>
            <li><a class="task" href="/changelog.html"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.25"/><path d="M8 4.75V8l2.25 1.5"/></svg>{html.escape(ui["nav_changelog"])}</a></li>
            <li><a class="task" href="{blog_index}"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 13.75h10M4.25 10.75l6.5-6.5 1.75 1.75-6.5 6.5H4.25z"/></svg>{html.escape(ui["nav_blog"])}</a></li>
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
          <summary><img class="jump-mark" src="/assets/favicon.svg" alt="Yardlet" width="24" height="24"><span class="jump-title">{html.escape(ui["nav_what"])}</span>
            <svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="m4.5 6.25 3.5 3.5 3.5-3.5"/></svg></summary>
          <ul>
            <li><a href="#what">{html.escape(ui["nav_what"])}</a></li>
            <li><a href="#agents">{html.escape(ui["nav_agents"])}</a></li>
            <li><a href="#accounts">{html.escape(ui["nav_accounts"])}</a></li>
            <li><a href="#together">{html.escape(ui["nav_together"])}</a></li>
            <li><a href="#review">{html.escape(ui["nav_review"])}</a></li>
            <li><a href="#browser">{html.escape(ui["nav_browser"])}</a></li>
            <li><a href="#connectors">{html.escape(ui["nav_connectors"])}</a></li>
            <li><a href="#phone">{html.escape(ui["nav_phone"])}</a></li>
            <li><a href="#trust">{html.escape(ui["nav_trust"])}</a></li>
            <li><a href="#install">{html.escape(ui["nav_install"])}</a></li>
            <li class="sep"><a href="/privacy.html">{html.escape(ui["nav_privacy"])}</a></li>
            <li><a href="/terms.html">{html.escape(ui["nav_terms"])}</a></li>
            <li><a href="/changelog.html">{html.escape(ui["nav_changelog"])}</a></li>
            <li><a href="{blog_index}">{html.escape(ui["nav_blog"])}</a></li>
            <li><a href="https://github.com/zzunkie/yardlet">{html.escape(ui["nav_source_github"])}</a></li>
          </ul>
        </details>
        <p class="bar-title" aria-hidden="true"><span class="jump-title">{html.escape(ui["nav_what"])}</span></p>
        <p class="version"><a href="/changelog.html">Yardlet {APP_VERSION}</a></p>
        <nav class="bar-links" aria-label="{esc(ui["aria_site"])}">
          {switcher}
          <a class="btn btn-small btn-github bar-gh" href="https://github.com/zzunkie/yardlet"><svg class="gh-icon" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8Z"/></svg>GitHub</a>
          <a class="btn btn-small bar-get" href="{STATIC_LINKS["dl_arm64"]}">{html.escape(ui["nav_download"])}</a>
          <a class="btn btn-small bar-source" href="https://github.com/zzunkie/yardlet"><svg class="gh-icon" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8Z"/></svg>GitHub</a>
        </nav>
      </header>

      <main id="main" class="views">

        <article class="view first" id="what" aria-labelledby="what-title">
          <div class="talk">
            <p class="ask">{you}{rich(w["ask"], lang, preserve_newlines=True)}</p>
            <div class="reply">
            <h1 id="what-title">{rich(w["h1"], lang, preserve_newlines=True)}</h1>
            <p class="lead">{rich(w["lead"], lang)}</p>
            <div class="approve-box">
            <section class="approve" aria-labelledby="get-title">
              <div class="approve-head">
                <svg class="approve-icon" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.75v8.5m0 0L4.75 7M8 10.25 11.25 7M2.75 13.75h10.5"/></svg>
                <div>
                  <h2 id="get-title">{html.escape(w["approve_title"])}</h2>
                  <p><a class="nw" href="/changelog.html">{html.escape(w["approve_version"])}</a> · <span class="nw">{html.escape(w["approve_macos"])}</span><br><span class="nw">{rich(w["approve_arch"], lang)}</span></p>
                </div>
              </div>
              <p class="approve-cmd"><span class="sr-only">{html.escape(w["approve_homebrew_sr"])}</span><code>brew install --cask zzunkie/tap/yardlet</code><button class="copy" type="button" {copy_attrs} hidden>{html.escape(ui["copy"])}</button></p>
              <div class="approve-actions">
                <a class="btn" href="{STATIC_LINKS["dl_arm64"]}">{html.escape(w["approve_download_btn"])}</a>
              </div>
            </section>
            </div>
            <p class="demo-row">
              <a class="demo-trigger" href="#demo-video" data-demo-open>
                <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5 3.2v9.6L12.5 8z"/></svg>
                <span>{html.escape(w["demo_btn"])}</span>
                <small>{html.escape(w["demo_meta"])}</small>
              </a>
            </p>
            </div>
          </div>
          <section class="beside" aria-label="{esc(w["beside_aria"])}"><div class="beside-in">
            <div class="beside-bar tabs">
              <button class="tab" type="button" aria-pressed="false" data-done="4.4"><img src="/assets/agents/claude-code.png" alt="" width="18" height="18"><span>Claude Code</span><i class="state"></i></button>
              <button class="tab" type="button" aria-pressed="true" data-done="6.45"><img src="/assets/agents/codex.png" alt="" width="18" height="18"><span>Codex</span><i class="state"></i></button>
              <button class="pause" type="button" aria-pressed="false" {pause_attrs} hidden>
                <svg class="icon-pause" viewBox="0 0 16 16" aria-hidden="true"><path d="M5 3h2v10H5zM9 3h2v10H9z"/></svg>
                <svg class="icon-play" viewBox="0 0 16 16" aria-hidden="true"><path d="M5 3.2v9.6L12.5 8z"/></svg>
                <span class="label">{html.escape(ui["pause"])}</span>
              </button>
            </div>
            <div class="shot strip-box">
              <div class="strip" data-show="1" data-again="9.34">
                <picture>
                  <source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="/screens/agents-end-dark.jpg">
                  <source media="(prefers-reduced-motion: reduce)" srcset="/screens/agents-end-light.jpg">
                  <source media="(prefers-color-scheme: dark)" srcset="/screens/agents-dark.jpg">
                  <img src="/screens/agents-light.jpg" width="2236" height="1584" fetchpriority="high" alt="{esc(w["beside_alt"])}">
                </picture>
                <video autoplay muted loop playsinline preload="auto" aria-hidden="true">
                  <source src="/screens/agents-dark.hevc.mp4" type='video/mp4; codecs="hvc1.1.6.L150.90"' media="(prefers-reduced-motion: no-preference) and (prefers-color-scheme: dark)">
                  <source src="/screens/agents-dark.mp4" type='video/mp4; codecs="avc1.640033"' media="(prefers-reduced-motion: no-preference) and (prefers-color-scheme: dark)">
                  <source src="/screens/agents-dark.webm" type='video/webm; codecs="vp8"' media="(prefers-reduced-motion: no-preference) and (prefers-color-scheme: dark)">
                  <source src="/screens/agents-light.hevc.mp4" type='video/mp4; codecs="hvc1.1.6.L150.90"' media="(prefers-reduced-motion: no-preference)">
                  <source src="/screens/agents-light.mp4" type='video/mp4; codecs="avc1.640033"' media="(prefers-reduced-motion: no-preference)">
                  <source src="/screens/agents-light.webm" type='video/webm; codecs="vp8"' media="(prefers-reduced-motion: no-preference)">
                </video>
              </div>
            </div>
          </div></section>
          <div class="more">
            <section class="measured" aria-label="{esc(w["measured_aria"])}">
              <dl>
                <div><dt>53<small>MiB</small></dt><dd>{html.escape(w["measured_1_dd"])}</dd></div>
                <div><dt>214<small>MiB</small></dt><dd>{html.escape(w["measured_2_dd"])}</dd></div>
                <div><dt>{html.escape(w["measured_3_dt"])}</dt><dd>{html.escape(w["measured_3_dd"])}</dd></div>
              </dl>
              <p class="note">{rich(w["measured_note"], lang)}</p>
            </section>
            <p class="about">{rich(w["about"], lang)}</p>
            <figure class="demo-stage" id="demo-video">
              <a class="demo-card" href="/screens/yardlet-demo.mp4" data-demo-open aria-label="{esc(w["demo_btn"])}">
                <img src="/screens/yardlet-demo-poster.jpg" alt="{esc(w["demo_btn"])}" width="1920" height="1080" loading="lazy">
                <span class="demo-card-play" aria-hidden="true"><svg viewBox="0 0 16 16"><path d="M5 3.2v9.6L12.5 8z"/></svg></span>
                <span class="demo-card-badge">{html.escape(w["demo_meta"])}</span>
              </a>
            </figure>
          </div>
        </article>

        <article class="view" id="agents" aria-labelledby="agents-title">
          <div class="talk">
            <p class="ask">{you}{rich(ag["ask"], lang)}</p>
            <div class="reply">
            <h2 id="agents-title">{rich(ag["h2"], lang)}</h2>
            <p>{rich(ag["p"], lang)}</p>
            <dl class="rows apart">
{dl_rows(ag["rows"])}
            </dl>
            </div>
          </div>
          <section class="beside" aria-label="{esc(ag["beside_aria"])}"><div class="beside-in">
            <div class="beside-bar"><p class="pill"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.75 14.25 5 8 8.25 1.75 5zM1.75 8 8 11.25 14.25 8M1.75 11 8 14.25 14.25 11"/></svg>{html.escape(ag["beside_pill"])}</p></div>
            <div class="beside-body">
              <ul class="shelf" aria-label="{esc(ag["beside_aria"])}">
                <li><img src="/assets/agents/codex.png" alt="" width="32" height="32">Codex</li>
                <li><img src="/assets/agents/claude-code.png" alt="" width="32" height="32">Claude Code</li>
                <li><img src="/assets/agents/opencode.png" alt="" width="32" height="32">OpenCode</li>
                <li><img src="/assets/agents/cursor-agent.png" alt="" width="32" height="32">Cursor Agent</li>
                <li><img src="/assets/agents/antigravity-cli.png" alt="" width="32" height="32">Antigravity CLI</li>
                <li><img src="/assets/agents/kimi-code.png" alt="" width="32" height="32">Kimi Code</li>
                <li><img src="/assets/agents/grok-build.png" alt="" width="32" height="32">Grok Build</li>
                <li><img src="/assets/agents/hermes-agent.png" alt="" width="32" height="32">Hermes Agent</li>
                <li><img src="/assets/agents/muse-code.png" alt="" width="32" height="32">Muse Code</li>
                <li><img src="/assets/agents/pi.png" alt="" width="32" height="32">Pi</li>
              </ul>
            </div>
          </div></section>
        </article>

        <article class="view" id="accounts" aria-labelledby="accounts-title">
          <div class="talk">
            <p class="ask">{you}{rich(ac["ask"], lang)}</p>
            <div class="reply">
            <h2 id="accounts-title">{rich(ac["h2"], lang)}</h2>
            <p>{rich(ac["p"], lang)}</p>
            <p class="aside-line">{rich(ac["aside"], lang)}</p>
            </div>
          </div>
          <section class="beside" aria-label="{esc(ac["beside_aria"])}"><div class="beside-in">
            <div class="beside-bar"><p class="pill"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="2.1"/><path d="M8 1.75v1.9M8 12.35v1.9M1.75 8h1.9M12.35 8h1.9M3.58 3.58l1.35 1.35M11.07 11.07l1.35 1.35M12.42 3.58l-1.35 1.35M4.93 11.07l-1.35 1.35"/></svg>{html.escape(ac["beside_pill"])}</p></div>
            <div class="beside-body page">
              <picture>
                <source media="(prefers-color-scheme: dark)" srcset="/screens/panel-accounts-dark.png">
                <img src="/screens/panel-accounts-light.png" width="1192" height="1142" loading="lazy" alt="{esc(ac["beside_alt"])}">
              </picture>
            </div>
          </div></section>
        </article>

        <article class="view" id="together" aria-labelledby="together-title">
          <div class="talk">
            <p class="ask">{you}{rich(tg["ask"], lang)}</p>
            <div class="reply">
            <h2 id="together-title">{rich(tg["h2"], lang)}</h2>
            <p>{rich(tg["p"], lang)}</p>
            <section id="approvals" aria-labelledby="approvals-title">
              <h3 class="sub" id="approvals-title">{rich(tg["approvals_h3"], lang)}</h3>
              <p>{rich(tg["approvals_p"], lang)}</p>
            </section>
            <p class="aside-line">{rich(tg["aside"], lang)}</p>
            </div>
          </div>
          <section class="beside" aria-label="{esc(tg["beside_aria"])}"><div class="beside-in">
            <div class="beside-bar"><p class="pill"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.25 5.25h9.5m-2.5-2.5 2.5 2.5-2.5 2.5M13.75 10.75h-9.5m2.5-2.5-2.5 2.5 2.5 2.5"/></svg>{html.escape(tg["beside_pill"])}</p></div>
            <div class="beside-body rail">
              <div class="step">
                <h3>{html.escape(tg["step1_h3"])}</h3>
                <p class="ask">{html.escape(tg["step1_ask"])}</p>
              </div>
              <div class="step">
                <h3>{html.escape(tg["step2_h3"])}</h3>
                <pre class="paper"><code>{html.escape(tg["step2_msg"])}

<span class="t">{html.escape(tg["step2_meta"])}</span>
<span class="q">{html.escape(tg["step2_quote"])}</span></code></pre>
              </div>
              <div class="step">
                <h3>{html.escape(tg["step3_h3"])}</h3>
                <pre class="paper"><code>{html.escape(tg["step3_paper"])}</code></pre>
              </div>
              <div class="step">
                <h3>{html.escape(tg["step4_h3"])}</h3>
                <dl class="card tools">
{tool_rows(tg["tools"])}
                </dl>
              </div>
            </div>
          </div></section>
        </article>

        <article class="view" id="review" aria-labelledby="review-title">
          <div class="talk">
            <p class="ask">{you}{rich(rv["ask"], lang)}</p>
            <div class="reply">
            <h2 id="review-title">{rich(rv["h2"], lang)}</h2>
            <p>{rich(rv["p"], lang)}</p>
            </div>
          </div>
          <section class="beside" aria-label="{esc(rv["beside_aria"])}"><div class="beside-in">
            <div class="beside-bar"><p class="pill"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2.25v6M5 5.25h6M5 12.75h6"/></svg>{html.escape(rv["beside_pill"])}</p><span class="beside-meta">{html.escape(rv["beside_meta"])}</span></div>
            <div class="beside-body diff">
              <picture>
                <source media="(prefers-color-scheme: dark)" srcset="/screens/panel-review-dark.png">
                <img src="/screens/panel-review-light.png" width="1106" height="936" loading="lazy" alt="{esc(rv["diff_alt"])}">
              </picture>
              <div class="pr"><picture>
                <source media="(prefers-color-scheme: dark)" srcset="/screens/panel-pr-dark.png">
                <img src="/screens/panel-pr-light.png" width="526" height="536" loading="lazy" alt="{esc(rv["pr_alt"])}">
              </picture></div>
            </div>
          </div></section>
        </article>

        <article class="view" id="browser" aria-labelledby="browser-title">
          <div class="talk">
            <p class="ask">{you}{rich(br["ask"], lang)}</p>
            <div class="reply">
            <h2 id="browser-title">{rich(br["h2"], lang)}</h2>
            <p>{rich(br["p"], lang)}</p>
            </div>
          </div>
          <section class="beside" aria-label="{esc(br["beside_aria"])}"><div class="beside-in">
            <div class="beside-bar"><p class="pill"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.25"/><path d="M1.75 8h12.5M8 1.75c1.75 1.9 2.6 4 2.6 6.25S9.75 12.35 8 14.25C6.25 12.35 5.4 10.25 5.4 8S6.25 3.65 8 1.75z"/></svg>{html.escape(br["beside_pill"])}</p></div>
            <div class="beside-body rail">
              <div class="step">
                <h3>{html.escape(br["step1_h3"])}</h3>
                <pre class="paper"><code>{html.escape(br["step1_before"])}<mark>{html.escape(br["step1_mark"])}</mark></code></pre>
              </div>
              <div class="step">
                <h3>{html.escape(br["step2_h3"])}</h3>
                <pre class="paper"><code>{html.escape(br["step2_paper"])}</code></pre>
              </div>
              <dl class="card">
{dl_rows(br["cards"], "                ")}
              </dl>
            </div>
          </div></section>
        </article>

        <article class="view" id="connectors" aria-labelledby="connectors-title">
          <div class="talk">
            <p class="ask">{you}{rich(cn["ask"], lang)}</p>
            <div class="reply">
            <h2 id="connectors-title">{rich(cn["h2"], lang)}</h2>
            <p>{rich(cn["p"], lang)}</p>
            <dl class="rows apart">
              <div id="mail"><dt>{html.escape(cn["mail_dt"])}</dt><dd>{rich(cn["mail_dd"], lang)}</dd></div>
              <div id="personal-agents"><dt>{html.escape(cn["personal_dt"])}</dt><dd>{rich(cn["personal_dd"], lang)}</dd></div>
            </dl>
            <p class="aside-line">{rich(cn["aside"], lang)}</p>
            </div>
          </div>
          <section class="beside" aria-label="{esc(cn["beside_aria"])}"><div class="beside-in">
            <div class="beside-bar"><p class="pill"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="2.1"/><path d="M8 1.75v1.9M8 12.35v1.9M1.75 8h1.9M12.35 8h1.9M3.58 3.58l1.35 1.35M11.07 11.07l1.35 1.35M12.42 3.58l-1.35 1.35M4.93 11.07l-1.35 1.35"/></svg>{html.escape(cn["beside_pill"])}</p></div>
            <div class="beside-body page fades">
              <picture>
                <source media="(prefers-color-scheme: dark)" srcset="/screens/panel-connectors-dark.png">
                <img src="/screens/panel-connectors-light.png" width="1192" height="1142" loading="lazy" alt="{esc(cn["beside_alt"])}">
              </picture>
            </div>
          </div></section>
        </article>

        <article class="view" id="phone" aria-labelledby="phone-title">
          <div class="talk">
            <p class="ask">{you}{rich(ph["ask"], lang)}</p>
            <div class="reply">
            <h2 id="phone-title">{rich(ph["h2"], lang)}</h2>
            <p>{rich(ph["p"], lang)}</p>
            <p>{rich(ph["testing"], lang)}</p>
            <p class="phone-get">
              <a class="btn" href="{STATIC_LINKS["android_group"]}">{html.escape(ph["btn_group"])}</a>
              <a class="btn btn-quiet" href="{STATIC_LINKS["android_play"]}">{html.escape(ph["btn_play"])}</a>
            </p>
            <p class="approve-alt">{rich(ph["apk_alt"], lang)}</p>
            <p>{rich(ph["pair"], lang)}</p>
            </div>
          </div>
          <section class="beside" aria-label="{esc(ph["beside_aria"])}"><div class="beside-in">
            <div class="beside-bar"><p class="pill"><svg viewBox="0 0 16 16" aria-hidden="true"><rect x="4.25" y="1.75" width="7.5" height="12.5" rx="1.75"/><path d="M7 12h2"/></svg>{html.escape(ph["beside_pill"])}</p></div>
            <div class="beside-body routes">
              <div class="route">
                <h3>{html.escape(ph["route1_h3"])}</h3>
                <div class="hops">
                  <span class="node"><svg viewBox="0 0 16 16" aria-hidden="true"><rect x="4.25" y="1.75" width="7.5" height="12.5" rx="1.75"/><path d="M7 12h2"/></svg><b>{html.escape(ph["node_phone"])}</b></span><span class="wire"></span><span class="node"><svg viewBox="0 0 16 16" aria-hidden="true"><rect x="2.25" y="2.75" width="11.5" height="7.75" rx="1.25"/><path d="M1.25 13.25h13.5"/></svg><b>{html.escape(ph["node_mac"])}</b></span>
                </div>
                <p>{html.escape(ph["route1_p"])}</p>
              </div>
              <div class="route">
                <h3>{html.escape(ph["route2_h3"])}</h3>
                <div class="hops">
                  <span class="node"><svg viewBox="0 0 16 16" aria-hidden="true"><rect x="4.25" y="1.75" width="7.5" height="12.5" rx="1.75"/><path d="M7 12h2"/></svg><b>{html.escape(ph["node_phone"])}</b></span><span class="wire"></span><span class="node blind"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4.75 12.25a3 3 0 0 1-.3-5.98 3.75 3.75 0 0 1 7.2.78 2.6 2.6 0 0 1-.15 5.2z"/></svg><b>{html.escape(ph["node_relay"])}</b></span><span class="wire"></span><span class="node"><svg viewBox="0 0 16 16" aria-hidden="true"><rect x="2.25" y="2.75" width="11.5" height="7.75" rx="1.25"/><path d="M1.25 13.25h13.5"/></svg><b>{html.escape(ph["node_mac"])}</b></span>
                </div>
                <p>{html.escape(ph["route2_p"])}</p>
              </div>
            </div>
          </div></section>
        </article>

        <article class="view" id="trust" aria-labelledby="trust-title">
          <div class="talk">
            <p class="ask">{you}{rich(tr["ask"], lang)}</p>
            <div class="reply">
            <h2 id="trust-title">{rich(tr["h2"], lang)}</h2>
            <dl class="rows apart">
              <div id="sessions"><dt>{html.escape(tr["sessions_dt"])}</dt><dd>{rich(tr["sessions_dd"], lang)}</dd></div>
              <div id="stop"><dt>{html.escape(tr["stop_dt"])}</dt><dd>{rich(tr["stop_dd"], lang)}</dd></div>
              <div id="privacy"><dt>{html.escape(tr["privacy_dt"])}</dt><dd>{rich(tr["privacy_dd"], lang)}</dd></div>
            </dl>
            <section class="google" id="google" aria-labelledby="google-title">
              <h3 class="sub" id="google-title">{html.escape(tr["google_h3"])}</h3>
              <p>{rich(tr["google_p"], lang)}</p>
              <details class="work">
              <summary><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5.5 4h8.25M5.5 8h8.25M5.5 12h8.25M2.5 4h.01M2.5 8h.01M2.5 12h.01"/></svg><span>{html.escape(tr["google_summary"])}</span><svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="m6.25 4.5 3.5 3.5-3.5 3.5"/></svg></summary>
              <div class="work-body">
                <dl class="rows">
{dl_rows(tr["google_rows"], "                  ")}
                </dl>
              </div>
            </details>
              <p class="aside-line">{rich(tr["google_aside"], lang)}</p>
            </section>
            </div>
          </div>
          <section class="beside" aria-label="{esc(tr["beside_aria"])}"><div class="beside-in">
            <div class="beside-bar"><p class="pill"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.75 13.25 3.75v4c0 3.1-2.2 5.5-5.25 6.5-3.05-1-5.25-3.4-5.25-6.5v-4z"/></svg>{html.escape(tr["beside_pill"])}</p></div>
            <div class="beside-body rail">
              <dl class="card">
{dl_rows(tr["cards"], "                ")}
              </dl>
              <details class="work">
              <summary><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5.5 4h8.25M5.5 8h8.25M5.5 12h8.25M2.5 4h.01M2.5 8h.01M2.5 12h.01"/></svg><span>{html.escape(tr["remove_summary"])}</span><svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="m6.25 4.5 3.5 3.5-3.5 3.5"/></svg></summary>
              <div class="work-body">
                <ul class="rows">
{remove_rows_html}
                </ul>
                <p class="fold-note">{rich(tr["remove_note"], lang)}</p>
              </div>
            </details>
              <p class="step-note">{rich(tr["step_note"], lang)}</p>
            </div>
          </div></section>
        </article>

        <article class="view" id="install" aria-labelledby="install-title">
          <div class="talk">
            <p class="ask">{you}{rich(ins["ask"], lang)}</p>
            <div class="reply">
            <h2 id="install-title">{rich(ins["h2"], lang)}</h2>
            <div class="approve-box">
            <section class="approve" aria-labelledby="get-again-title">
              <div class="approve-head">
                <svg class="approve-icon" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.75v8.5m0 0L4.75 7M8 10.25 11.25 7M2.75 13.75h10.5"/></svg>
                <div>
                  <h3 id="get-again-title">{html.escape(w["approve_title"])}</h3>
                  <p><a class="nw" href="/changelog.html">{html.escape(w["approve_version"])}</a> · <span class="nw">{html.escape(w["approve_macos"])}</span><br><span class="nw">{rich(w["approve_arch"], lang)}</span></p>
                </div>
              </div>
              <p class="approve-cmd"><span class="sr-only">{html.escape(w["approve_homebrew_sr"])}</span><code>brew install --cask zzunkie/tap/yardlet</code><button class="copy" type="button" {copy_attrs} hidden>{html.escape(ui["copy"])}</button></p>
              <div class="approve-actions">
                <a class="btn" href="{STATIC_LINKS["dl_arm64"]}">{html.escape(w["approve_download_btn"])}</a>
              </div>
            </section>
            </div>
            <p class="aside-line">{rich(ins["aside"], lang)}</p>
            </div>
          </div>
          <section class="beside" aria-label="{esc(ins["beside_aria"])}"><div class="beside-in">
            <div class="beside-bar"><p class="pill"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.75v8.5m0 0L4.75 7M8 10.25 11.25 7M2.75 13.75h10.5"/></svg>{html.escape(ins["beside_pill"])}</p></div>
            <div class="beside-body rail">
              <dl class="card">
{dl_rows(ins["cards"], "                ")}
              </dl>
            </div>
          </div></section>
        </article>

        <footer class="foot">
          <nav class="foot-links" aria-label="{esc(ui["aria_footer"])}">
            <a href="/privacy.html">{html.escape(ui["nav_privacy"])}</a>
            <a href="/terms.html">{html.escape(ui["nav_terms"])}</a>
            <a href="https://github.com/zzunkie/yardlet">{html.escape(ui["nav_source_code"])}</a>
            <a href="/changelog.html">{html.escape(ui["nav_changelog"])}</a>
            <a href="{blog_index}">{html.escape(ui["nav_blog"])}</a>
            <a href="/support.html">{html.escape(ui["nav_support"])}</a>
          </nav>
          <p class="foot-badge"><a href="https://www.opensourcealternatives.to"><img src="/assets/badge-osa.svg" alt="{esc(ft["osa_alt"])}" width="270" height="20"></a></p>
          <p>{rich(ft["p1"], lang)}</p>
          <p>{rich(ft["p2"], lang)}</p>
        </footer>
      </main>

      <div class="dock" {dock_attrs} hidden>
        <a class="composer" href="#agents">
          <span class="draft">{html.escape(ag["ask"])}</span>
          <span class="send" aria-hidden="true"><svg viewBox="0 0 16 16"><path d="M8 13V3.25M8 3.25 3.75 7.5M8 3.25l4.25 4.25"/></svg></span>
        </a>
      </div>
    </div>
  </div>
</div>
<dialog class="demo-modal" aria-label="{esc(w["demo_btn"])}">
  <div class="demo-modal-bar">
    <span>Yardlet · {html.escape(w["demo_meta"])}</span>
    <button class="demo-modal-close" type="button" data-demo-close aria-label="{esc(w["demo_close"])}">
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8"/></svg>
    </button>
  </div>
  <video controls playsinline preload="none" poster="/screens/yardlet-demo-poster.jpg" width="1920" height="1080">
    <source src="/screens/yardlet-demo.mp4" type="video/mp4">
  </video>
</dialog>
</body>
</html>
'''


def patch_root_index(available_codes):
    """Idempotently inject hreflang alternates and the language switcher into root index.html."""
    path = ROOT / "index.html"
    text = path.read_text(encoding="utf-8")

    hreflang_block = (
        "<!-- i18n:hreflang:start -->\n"
        + locales.hreflang_links("", available_codes)
        + "\n<!-- i18n:hreflang:end -->"
    )
    if "<!-- i18n:hreflang:start -->" in text:
        text, n = re.subn(
            r"<!-- i18n:hreflang:start -->.*?<!-- i18n:hreflang:end -->",
            lambda _: hreflang_block,
            text,
            count=1,
            flags=re.S,
        )
        assert n == 1
    else:
        target = '<link rel="canonical" href="https://yardlet.app/">'
        if target not in text:
            sys.exit("index.html missing canonical link for hreflang injection")
        text = text.replace(target, f"{target}\n{hreflang_block}", 1)

    switcher_block = (
        "<!-- i18n:lang:start -->\n"
        "          " + locales.lang_switcher_html("en", "", "Language", available_codes) + "\n"
        "          <!-- i18n:lang:end -->"
    )
    if "<!-- i18n:lang:start -->" in text:
        text, n = re.subn(
            r"<!-- i18n:lang:start -->.*?<!-- i18n:lang:end -->",
            lambda _: switcher_block,
            text,
            count=1,
            flags=re.S,
        )
        assert n == 1
    else:
        target = '<nav class="bar-links" aria-label="Site">\n'
        if target not in text:
            sys.exit("index.html missing bar-links nav for language switcher injection")
        text = text.replace(target, f"{target}          {switcher_block}\n", 1)

    path.write_text(text, encoding="utf-8")


def main():
    en_data = load_locale_data("en")
    if en_data is None:
        sys.exit("i18n/en.json is missing")

    loaded = {}
    for loc in locales.TRANSLATED_LOCALES:
        code = loc["code"]
        data = load_locale_data(code, en_schema=en_data)
        if data is not None:
            loaded[code] = data

    available_codes = ["en"] + [loc["code"] for loc in locales.TRANSLATED_LOCALES if loc["code"] in loaded]
    patch_root_index(available_codes)

    for loc in locales.TRANSLATED_LOCALES:
        code = loc["code"]
        if code not in loaded:
            continue
        out_dir = ROOT / loc["prefix"]
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(render_home(code, loaded[code], available_codes), encoding="utf-8")

    sitemap.write()
    print(f"i18n: rendered {len(loaded)} localized homepages ({', '.join(loaded)}) + patched root index.html")


if __name__ == "__main__":
    main()
