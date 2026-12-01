"""Shared locale metadata, hreflang tags, date formatting, and language switcher HTML for yardlet.app."""
import html

SITE = "https://yardlet.app"

# Ordered list of all 9 locales. Default root locale is "en" (prefix "").
LOCALES = [
    {"code": "en", "prefix": "", "label": "English", "short": "EN", "hreflang": "en"},
    {"code": "ko", "prefix": "ko", "label": "한국어", "short": "한국어", "hreflang": "ko"},
    {"code": "ja", "prefix": "ja", "label": "日本語", "short": "日本語", "hreflang": "ja"},
    {"code": "zh-Hans", "prefix": "zh-Hans", "label": "简体中文", "short": "简体", "hreflang": "zh-Hans"},
    {"code": "zh-Hant", "prefix": "zh-Hant", "label": "繁體中文", "short": "繁體", "hreflang": "zh-Hant"},
    {"code": "es", "prefix": "es", "label": "Español", "short": "ES", "hreflang": "es"},
    {"code": "de", "prefix": "de", "label": "Deutsch", "short": "DE", "hreflang": "de"},
    {"code": "fr", "prefix": "fr", "label": "Français", "short": "FR", "hreflang": "fr"},
    {"code": "pt-BR", "prefix": "pt-BR", "label": "Português", "short": "PT", "hreflang": "pt-BR"},
]

LOCALE_BY_CODE = {loc["code"]: loc for loc in LOCALES}
TRANSLATED_LOCALES = [loc for loc in LOCALES if loc["code"] != "en"]

MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June",
           "July", "August", "September", "October", "November", "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio",
           "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni",
           "Juli", "August", "September", "Oktober", "November", "Dezember"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin",
           "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
    "pt-BR": ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
              "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"],
}


def format_date(day, lang):
    if lang == "ko":
        return f"{day.year}년 {day.month}월 {day.day}일"
    if lang in ("ja", "zh-Hans", "zh-Hant"):
        return f"{day.year}年{day.month}月{day.day}日"
    if lang == "es":
        return f"{day.day} de {MONTHS['es'][day.month - 1]} de {day.year}"
    if lang == "de":
        return f"{day.day}. {MONTHS['de'][day.month - 1]} {day.year}"
    if lang == "fr":
        d = "1er" if day.day == 1 else str(day.day)
        return f"{d} {MONTHS['fr'][day.month - 1]} {day.year}"
    if lang == "pt-BR":
        return f"{day.day} de {MONTHS['pt-BR'][day.month - 1]} de {day.year}"
    return f"{MONTHS['en'][day.month - 1]} {day.day}, {day.year}"


def page_path(lang, rel_path):
    """Return the root-absolute path for a localized page.

    rel_path is "" for home, "blog/" for blog index, or "blog/<slug>.html" for a post.
    """
    prefix = LOCALE_BY_CODE[lang]["prefix"]
    if not prefix:
        return "/" + rel_path
    return f"/{prefix}/{rel_path}"


def page_url(lang, rel_path):
    return SITE + page_path(lang, rel_path)


def hreflang_links(rel_path, available_codes=None):
    """Return <link rel="alternate" hreflang="..."> lines for all available locales plus x-default."""
    locs = [loc for loc in LOCALES if available_codes is None or loc["code"] in available_codes]
    lines = [
        f'<link rel="alternate" hreflang="{loc["hreflang"]}" href="{page_url(loc["code"], rel_path)}">'
        for loc in locs
    ]
    lines.append(f'<link rel="alternate" hreflang="x-default" href="{page_url("en", rel_path)}">')
    return "\n".join(lines)


def lang_switcher_html(current_lang, rel_path, aria_label="Language", available_codes=None):
    """Pure-HTML <details> language switcher linking directly to the equivalent page in each locale."""
    cur = LOCALE_BY_CODE[current_lang]
    locs = [loc for loc in LOCALES if available_codes is None or loc["code"] in available_codes]
    items = []
    for loc in locs:
        href = page_path(loc["code"], rel_path)
        current_attr = ' aria-current="page"' if loc["code"] == current_lang else ""
        items.append(
            f'<li><a href="{href}" hreflang="{loc["hreflang"]}" lang="{loc["code"]}"{current_attr}>'
            f'{html.escape(loc["label"])}</a></li>'
        )
    globe = (
        '<svg class="lang-icon" viewBox="0 0 16 16" aria-hidden="true">'
        '<circle cx="8" cy="8" r="6.25"/>'
        '<path d="M1.75 8h12.5M8 1.75c1.75 1.9 2.6 4 2.6 6.25S9.75 12.35 8 14.25C6.25 12.35 5.4 10.25 5.4 8S6.25 3.65 8 1.75z"/>'
        '</svg>'
    )
    chev = '<svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="m4.5 6.25 3.5 3.5 3.5-3.5"/></svg>'
    return (
        f'<details class="lang-switch">\n'
        f'            <summary aria-label="{html.escape(aria_label)}: {html.escape(cur["label"])}" title="{html.escape(aria_label)}">'
        f'{globe}<span class="lang-code">{html.escape(cur["short"])}</span>{chev}</summary>\n'
        f'            <ul role="list">\n'
        + "\n".join(f"              {item}" for item in items)
        + "\n            </ul>\n"
        f'          </details>'
    )
