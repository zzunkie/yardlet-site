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
    prefix = locales.LOCALE_BY_CODE[lang]["prefix"]

    def rewrite_href(m):
        label, href = m.group(1), m.group(2)
        if prefix and localized_slugs:
            post_m = re.match(r"^(?:https://yardlet\.app)?/blog/([a-z0-9-]+)\.html$", href)
            if post_m and post_m.group(1) in localized_slugs:
                href = f"/{prefix}/blog/{post_m.group(1)}.html"
        return f'<a href="{href}">{label}</a>'

    code_tokens = []

    def stash_code(m):
        raw = m.group(0)
        # Short code stays on one line; a long one may break, or it would push a phone's page wider.
        cls = ' class="long"' if len(raw) > 26 else ""
        code_tokens.append(f"<code{cls}>{html.escape(raw[1:-1], quote=False)}</code>")
        return f"\x00CODE{len(code_tokens) - 1}\x00"

    rendered = re.sub(r"`[^`]+`", stash_code, text)
    rendered = html.escape(rendered, quote=False)
    rendered = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", rendered)
    rendered = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", rendered)
    rendered = re.sub(r"\[([^\]]+)\]\(((?:https?://|/|\.\./)[^)\s]+)\)", rewrite_href, rendered)
    rendered = re.sub(r"\[\^(\w+)\]", r'<sup class="fn"><a href="#note-\1">\1</a></sup>', rendered)
    for idx, snippet in enumerate(code_tokens):
        rendered = rendered.replace(f"\x00CODE{idx}\x00", snippet)
    return rendered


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

OG_LOCALE = {
    "en": "en_US",
    "ko": "ko_KR",
    "ja": "ja_JP",
    "zh-Hans": "zh_CN",
    "zh-Hant": "zh_TW",
    "es": "es_ES",
    "de": "de_DE",
    "fr": "fr_FR",
    "pt-BR": "pt_BR",
}

STACK_4_LAYERS = {
    "en": {
        "aria": "The 4 layers of a coding agent stack",
        "l4_name": "Outer Workspace", "l4_en": "",
        "l4_desc": "PTY multiplexers (tmux, cmux), protocol workbenches (Yardlet, T3 Code), session bridges",
        "acp": "Layer 2 ↔ Layer 4 protocol",
        "l3_name": "Sub-Harness", "l3_en": "",
        "l3_desc": "Version patches, taste rules, workflow plugins, domain context & hooks",
        "files": "Shared file conventions",
        "l2_name": "Core Harness", "l2_en": "",
        "l2_desc": "Provider-shipped runtimes (Claude Code, Codex) & independent runtimes (OpenCode, Pi)",
        "l1_name": "Model", "l1_en": "",
        "l1_desc": "Frontier and open-weight LLMs (Claude, GPT, Gemini)",
        "mcp_sub": "Tool standard",
        "mcp_note": "Connects tools across Layers 2, 3 & 4",
        "l1_note": "Calls tools through Layer 2",
    },
    "ko": {
        "aria": "코딩 에이전트 스택의 4개 계층",
        "l4_name": "바깥 작업 공간", "l4_en": "Outer Workspace",
        "l4_desc": "PTY 멀티플렉서(tmux, cmux) · 프로토콜 워크벤치(Yardlet, T3 Code) · 세션 브리지",
        "acp": "Layer 2 ↔ Layer 4 프로토콜",
        "l3_name": "서브 하네스", "l3_en": "Sub-Harness",
        "l3_desc": "버전 우회책 · 취향 규칙 · 워크플로 플러그인 · 도메인 맥락과 훅",
        "files": "공유 파일 규약",
        "l2_name": "코어 하네스", "l2_en": "Core Harness",
        "l2_desc": "모델사 제공 런타임(Claude Code, Codex) · 독립형 런타임(OpenCode, Pi)",
        "l1_name": "모델", "l1_en": "Model",
        "l1_desc": "프론티어 및 오픈 웨이트 LLM (Claude, GPT, Gemini)",
        "mcp_sub": "공용 도구 표준",
        "mcp_note": "Layer 2·3·4를 가로질러 연결",
        "l1_note": "Layer 2를 거쳐 도구 호출",
    },
    "ja": {
        "aria": "コーディングエージェントスタックの4層",
        "l4_name": "外側のワークスペース", "l4_en": "Outer Workspace",
        "l4_desc": "PTYマルチプレクサ(tmux, cmux) · プロトコルワークベンチ(Yardlet, T3 Code) · セッションブリッジ",
        "acp": "Layer 2 ↔ Layer 4 プロトコル",
        "l3_name": "サブハーネス", "l3_en": "Sub-Harness",
        "l3_desc": "バージョン回避策 · スタイル規約 · ワークフロープラグイン · ドメイン文脈とフック",
        "files": "共通ファイル規約",
        "l2_name": "コアハーネス", "l2_en": "Core Harness",
        "l2_desc": "プロバイダ提供ランタイム(Claude Code, Codex) · 独立系(OpenCode, Pi)",
        "l1_name": "モデル", "l1_en": "Model",
        "l1_desc": "フロンティアおよびオープンウェイトLLM (Claude, GPT, Gemini)",
        "mcp_sub": "ツール標準",
        "mcp_note": "Layer 2・3・4を横断して接続",
        "l1_note": "Layer 2経由でツール実行",
    },
    "zh-Hans": {
        "aria": "编程代理技术栈的四层结构",
        "l4_name": "外层工作空间", "l4_en": "Outer Workspace",
        "l4_desc": "PTY 多路复用器（tmux、cmux）· 协议工作台（Yardlet、T3 Code）· 会话桥接",
        "acp": "Layer 2 ↔ Layer 4 协议",
        "l3_name": "子 Harness", "l3_en": "Sub-Harness",
        "l3_desc": "版本临时补丁 · 风格规则 · 工作流插件 · 领域上下文与 Hook",
        "files": "共享文件约定",
        "l2_name": "核心 Harness", "l2_en": "Core Harness",
        "l2_desc": "厂商自带运行时（Claude Code、Codex）· 独立运行时（OpenCode、Pi）",
        "l1_name": "模型", "l1_en": "Model",
        "l1_desc": "前沿模型与开源权重 LLM（Claude、GPT、Gemini）",
        "mcp_sub": "通用工具标准",
        "mcp_note": "横跨 Layer 2、3、4 连接外部工具",
        "l1_note": "经由 Layer 2 调用工具",
    },
    "zh-Hant": {
        "aria": "程式設計代理技術堆疊的四層架構",
        "l4_name": "外層工作空間", "l4_en": "Outer Workspace",
        "l4_desc": "PTY 多工器（tmux、cmux）· 協定工作台（Yardlet、T3 Code）· 工作階段橋接",
        "acp": "Layer 2 ↔ Layer 4 協定",
        "l3_name": "子 Harness", "l3_en": "Sub-Harness",
        "l3_desc": "版本修補 · 風格規則 · 工作流程外掛 · 領域脈絡與 Hook",
        "files": "共用檔案慣例",
        "l2_name": "核心 Harness", "l2_en": "Core Harness",
        "l2_desc": "原廠執行時期（Claude Code、Codex）· 獨立執行時期（OpenCode、Pi）",
        "l1_name": "模型", "l1_en": "Model",
        "l1_desc": "前沿與開放權重 LLM（Claude、GPT、Gemini）",
        "mcp_sub": "通用工具標準",
        "mcp_note": "橫跨 Layer 2、3、4 連接外部工具",
        "l1_note": "透過 Layer 2 呼叫工具",
    },
    "es": {
        "aria": "Las 4 capas de una pila de agentes de programación",
        "l4_name": "Espacio de trabajo externo", "l4_en": "Outer Workspace",
        "l4_desc": "Multiplexores PTY (tmux, cmux), bancos por protocolo (Yardlet, T3 Code), puentes de sesión",
        "acp": "Protocolo Capa 2 ↔ Capa 4",
        "l3_name": "Sub-harness", "l3_en": "Sub-Harness",
        "l3_desc": "Parches de versión, reglas de estilo, plugins de flujo, contexto de dominio y hooks",
        "files": "Convenciones de archivos",
        "l2_name": "Harness central", "l2_en": "Core Harness",
        "l2_desc": "Runtimes oficiales (Claude Code, Codex) e independientes (OpenCode, Pi)",
        "l1_name": "Modelo", "l1_en": "Model",
        "l1_desc": "LLMs de frontera y pesos abiertos (Claude, GPT, Gemini)",
        "mcp_sub": "Estándar de herramientas",
        "mcp_note": "Conecta herramientas en Capas 2, 3 y 4",
        "l1_note": "Invoca herramientas vía Capa 2",
    },
    "de": {
        "aria": "Die 4 Schichten eines Coding-Agent-Stacks",
        "l4_name": "Äußerer Arbeitsbereich", "l4_en": "Outer Workspace",
        "l4_desc": "PTY-Multiplexer (tmux, cmux), Protokoll-Workbenches (Yardlet, T3 Code), Session-Bridges",
        "acp": "Layer 2 ↔ Layer 4 Protokoll",
        "l3_name": "Sub-Harness", "l3_en": "",
        "l3_desc": "Versions-Workarounds, Stilregeln, Workflow-Plugins, Domänenkontext & Hooks",
        "files": "Gemeinsame Dateikonventionen",
        "l2_name": "Core-Harness", "l2_en": "",
        "l2_desc": "Anbieter-Runtimes (Claude Code, Codex) & unabhängige Runtimes (OpenCode, Pi)",
        "l1_name": "Modell", "l1_en": "Model",
        "l1_desc": "Frontier- und Open-Weight-LLMs (Claude, GPT, Gemini)",
        "mcp_sub": "Tool-Standard",
        "mcp_note": "Verbindet Tools über Layer 2, 3 & 4",
        "l1_note": "Tool-Aufrufe über Layer 2",
    },
    "fr": {
        "aria": "Les 4 couches d'une pile d'agents de programmation",
        "l4_name": "Espace de travail externe", "l4_en": "Outer Workspace",
        "l4_desc": "Multiplexeurs PTY (tmux, cmux), établis par protocole (Yardlet, T3 Code), passerelles de session",
        "acp": "Protocole Couche 2 ↔ Couche 4",
        "l3_name": "Sous-harnais", "l3_en": "Sub-Harness",
        "l3_desc": "Correctifs de version, règles de style, plugins de workflow, contexte métier et hooks",
        "files": "Conventions de fichiers",
        "l2_name": "Harnais principal", "l2_en": "Core Harness",
        "l2_desc": "Runtimes éditeurs (Claude Code, Codex) et indépendants (OpenCode, Pi)",
        "l1_name": "Modèle", "l1_en": "Model",
        "l1_desc": "LLMs de pointe et à poids ouverts (Claude, GPT, Gemini)",
        "mcp_sub": "Standard d'outils",
        "mcp_note": "Relie les outils aux Couches 2, 3 et 4",
        "l1_note": "Appelle les outils via Couche 2",
    },
    "pt-BR": {
        "aria": "As 4 camadas de uma pilha de agentes de programação",
        "l4_name": "Espaço de trabalho externo", "l4_en": "Outer Workspace",
        "l4_desc": "Multiplexadores PTY (tmux, cmux), bancadas por protocolo (Yardlet, T3 Code), pontes de sessão",
        "acp": "Protocolo Camada 2 ↔ Camada 4",
        "l3_name": "Sub-harness", "l3_en": "Sub-Harness",
        "l3_desc": "Ajustes de versão, regras de estilo, plugins de fluxo, contexto de domínio e hooks",
        "files": "Convenções de arquivos",
        "l2_name": "Harness principal", "l2_en": "Core Harness",
        "l2_desc": "Runtimes oficiais (Claude Code, Codex) e independentes (OpenCode, Pi)",
        "l1_name": "Modelo", "l1_en": "Model",
        "l1_desc": "LLMs de fronteira e pesos abertos (Claude, GPT, Gemini)",
        "mcp_sub": "Padrão de ferramentas",
        "mcp_note": "Conecta ferramentas nas Camadas 2, 3 e 4",
        "l1_note": "Chama ferramentas pela Camada 2",
    },
}


def stack_4_layers_html(lang="en"):
    c = STACK_4_LAYERS.get(lang, STACK_4_LAYERS["en"])
    def layer(cls, tag, name, en, desc):
        sub = f'<span class="stack-sub">{html.escape(en)}</span>' if en else ""
        return (
            f'<div class="stack-layer {cls}">'
            f'<div class="stack-layer-head"><div class="stack-layer-title">'
            f'<span class="stack-tag">{tag}</span><span class="stack-name">{html.escape(name)}</span></div>{sub}</div>'
            f'<div class="stack-desc">{html.escape(desc)}</div></div>'
        )
    return (
        f'<figure class="stack-diagram" role="img" aria-label="{html.escape(c["aria"], quote=True)}">'
        f'<div class="stack-upper-grid">'
        f'<div class="stack-col">'
        + layer("l4", "Layer 4", c["l4_name"], c["l4_en"], c["l4_desc"])
        + f'<div class="stack-conn"><span class="stack-conn-label"><span class="stack-conn-code">ACP</span><span>{html.escape(c["acp"])}</span></span></div>'
        + layer("l3", "Layer 3", c["l3_name"], c["l3_en"], c["l3_desc"])
        + f'<div class="stack-conn"><span class="stack-conn-label"><span class="stack-conn-code">AGENTS.md / SKILL.md</span><span>{html.escape(c["files"])}</span></span></div>'
        + layer("l2", "Layer 2", c["l2_name"], c["l2_en"], c["l2_desc"])
        + '</div>'
        + f'<div class="stack-rail"><span class="stack-rail-code">MCP</span>'
        + f'<span class="stack-rail-sub">{html.escape(c["mcp_sub"])}</span>'
        + f'<span class="stack-rail-note">{html.escape(c["mcp_note"])}</span></div>'
        + '</div>'
        + '<div class="stack-lower-grid">'
        + layer("l1", "Layer 1", c["l1_name"], c["l1_en"], c["l1_desc"])
        + f'<div class="stack-l1-note">{html.escape(c["l1_note"])}</div>'
        + '</div></figure>'
    )


TOOL_CALLING_MODES = {
    "en": {
        "aria": "Direct Tool Calling versus Code Mode data flow",
        "d_title": "Direct Tool Calling",
        "d_meta": "1 call / turn · raw output stays in context",
        "d_n1_title": "Model",
        "d_n1_code": "callTool(A)",
        "d_n1_sub": "turn 1",
        "d_n2_title": "LLM Context",
        "d_n2_code": "Full raw text",
        "d_n2_sub": "re-read on every next turn",
        "d_n3_title": "Next turn",
        "d_n3_code": "Model → callTool(B)",
        "d_n3_sub": "raw result → Answer",
        "c_title": "Code Mode",
        "c_meta": "chained in sandbox · distilled JSON enters context",
        "c_n1_title": "Model",
        "c_n1_code": "run_script(JS)",
        "c_n1_sub": "single turn",
        "c_n2_title": "Isolated Sandbox",
        "c_n2_code": "callTool(A) → filter → callTool(B)",
        "c_n2_sub": "intermediate data discarded",
        "c_n3_title": "LLM Context",
        "c_n3_code": "534 B median JSON",
        "c_n3_sub": "2.6x-3.9x smaller text → Answer",
    },
    "ko": {
        "aria": "직접 도구 호출과 코드 모드의 데이터 흐름 비교",
        "d_title": "직접 도구 호출",
        "d_meta": "턴당 1회 호출 · 원본 결과가 컨텍스트에 적재",
        "d_n1_title": "모델",
        "d_n1_code": "callTool(A)",
        "d_n1_sub": "1번째 턴",
        "d_n2_title": "LLM 컨텍스트",
        "d_n2_code": "원본 텍스트 전체",
        "d_n2_sub": "이후 턴마다 반복 읽기",
        "d_n3_title": "다음 턴",
        "d_n3_code": "모델 → callTool(B)",
        "d_n3_sub": "원본 결과 → 답변",
        "c_title": "코드 모드",
        "c_meta": "샌드박스 내 연쇄 호출 · 걸러낸 JSON만 유입",
        "c_n1_title": "모델",
        "c_n1_code": "run_script(JS)",
        "c_n1_sub": "단일 턴",
        "c_n2_title": "격리 샌드박스",
        "c_n2_code": "callTool(A) → 필터 → callTool(B)",
        "c_n2_sub": "중간 데이터는 실행 후 폐기",
        "c_n3_title": "LLM 컨텍스트",
        "c_n3_code": "중앙값 534 B JSON",
        "c_n3_sub": "텍스트 2.6~3.9배 감소 → 답변",
    },
    "ja": {
        "aria": "直接ツール呼び出しとコードモードのデータフロー比較",
        "d_title": "直接ツール呼び出し",
        "d_meta": "1ターン1呼び出し · 生の結果がコンテキストに蓄積",
        "d_n1_title": "モデル",
        "d_n1_code": "callTool(A)",
        "d_n1_sub": "ターン1",
        "d_n2_title": "LLMコンテキスト",
        "d_n2_code": "生テキスト全体",
        "d_n2_sub": "後続ターンで毎回再読込",
        "d_n3_title": "次のターン",
        "d_n3_code": "モデル → callTool(B)",
        "d_n3_sub": "生データ → 回答",
        "c_title": "コードモード",
        "c_meta": "サンドボックス内で連鎖実行 · 絞ったJSONのみ返却",
        "c_n1_title": "モデル",
        "c_n1_code": "run_script(JS)",
        "c_n1_sub": "単一ターン",
        "c_n2_title": "隔離サンドボックス",
        "c_n2_code": "callTool(A) → 抽出 → callTool(B)",
        "c_n2_sub": "中間データは終了時に破棄",
        "c_n3_title": "LLMコンテキスト",
        "c_n3_code": "中央値 534 B JSON",
        "c_n3_sub": "テキスト2.6〜3.9倍削減 → 回答",
    },
    "zh-Hans": {
        "aria": "直接工具调用与代码模式的数据流对比",
        "d_title": "直接工具调用",
        "d_meta": "每轮 1 次调用 · 原始结果留在上下文",
        "d_n1_title": "模型",
        "d_n1_code": "callTool(A)",
        "d_n1_sub": "第 1 轮",
        "d_n2_title": "LLM 上下文",
        "d_n2_code": "完整原始文本",
        "d_n2_sub": "后续每轮重复读取",
        "d_n3_title": "下一轮",
        "d_n3_code": "模型 → callTool(B)",
        "d_n3_sub": "原始结果 → 回答",
        "c_title": "代码模式",
        "c_meta": "沙箱内串联调用 · 仅精简 JSON 进入上下文",
        "c_n1_title": "模型",
        "c_n1_code": "run_script(JS)",
        "c_n1_sub": "单轮完成",
        "c_n2_title": "隔离沙箱",
        "c_n2_code": "callTool(A) → 过滤 → callTool(B)",
        "c_n2_sub": "中间数据随执行丢弃",
        "c_n3_title": "LLM 上下文",
        "c_n3_code": "中位数 534 B JSON",
        "c_n3_sub": "文本缩小 2.6-3.9 倍 → 回答",
    },
    "zh-Hant": {
        "aria": "直接工具呼叫與程式碼模式的資料流比較",
        "d_title": "直接工具呼叫",
        "d_meta": "每輪 1 次呼叫 · 原始結果留在上下文",
        "d_n1_title": "模型",
        "d_n1_code": "callTool(A)",
        "d_n1_sub": "第 1 輪",
        "d_n2_title": "LLM 上下文",
        "d_n2_code": "完整原始文字",
        "d_n2_sub": "後續每輪重複讀取",
        "d_n3_title": "下一輪",
        "d_n3_code": "模型 → callTool(B)",
        "d_n3_sub": "原始結果 → 回答",
        "c_title": "程式碼模式",
        "c_meta": "沙箱內串聯呼叫 · 僅精簡 JSON 進入上下文",
        "c_n1_title": "模型",
        "c_n1_code": "run_script(JS)",
        "c_n1_sub": "單輪完成",
        "c_n2_title": "隔離沙箱",
        "c_n2_code": "callTool(A) → 篩選 → callTool(B)",
        "c_n2_sub": "中間資料執行後丟棄",
        "c_n3_title": "LLM 上下文",
        "c_n3_code": "中位數 534 B JSON",
        "c_n3_sub": "文字縮小 2.6-3.9 倍 → 回答",
    },
    "es": {
        "aria": "Flujo de datos: llamada directa a herramientas frente a modo de código",
        "d_title": "Llamada directa",
        "d_meta": "1 llamada / turno · resultado bruto en contexto",
        "d_n1_title": "Modelo",
        "d_n1_code": "callTool(A)",
        "d_n1_sub": "turno 1",
        "d_n2_title": "Contexto LLM",
        "d_n2_code": "Texto bruto completo",
        "d_n2_sub": "se relee en cada turno",
        "d_n3_title": "Siguiente turno",
        "d_n3_code": "Modelo → callTool(B)",
        "d_n3_sub": "resultado bruto → Respuesta",
        "c_title": "Code Mode",
        "c_meta": "encadenado en sandbox · solo JSON filtrado",
        "c_n1_title": "Modelo",
        "c_n1_code": "run_script(JS)",
        "c_n1_sub": "un solo turno",
        "c_n2_title": "Sandbox aislado",
        "c_n2_code": "callTool(A) → filtrar → callTool(B)",
        "c_n2_sub": "datos intermedios descartados",
        "c_n3_title": "Contexto LLM",
        "c_n3_code": "534 B JSON (med.)",
        "c_n3_sub": "texto 2,6x-3,9x menor → Respuesta",
    },
    "de": {
        "aria": "Datenfluss: Direkter Tool-Aufruf im Vergleich zu Code Mode",
        "d_title": "Direkter Tool-Aufruf",
        "d_meta": "1 Aufruf / Zug · Rohdaten bleiben im Kontext",
        "d_n1_title": "Modell",
        "d_n1_code": "callTool(A)",
        "d_n1_sub": "Zug 1",
        "d_n2_title": "LLM-Kontext",
        "d_n2_code": "Voller Rohtext",
        "d_n2_sub": "in jedem Folgezug erneut gelesen",
        "d_n3_title": "Nächster Zug",
        "d_n3_code": "Modell → callTool(B)",
        "d_n3_sub": "Rohdaten → Antwort",
        "c_title": "Code Mode",
        "c_meta": "verkettet in Sandbox · nur kompaktes JSON",
        "c_n1_title": "Modell",
        "c_n1_code": "run_script(JS)",
        "c_n1_sub": "ein Zug",
        "c_n2_title": "Isolierte Sandbox",
        "c_n2_code": "callTool(A) → filtern → callTool(B)",
        "c_n2_sub": "Zwischendaten werden verworfen",
        "c_n3_title": "LLM-Kontext",
        "c_n3_code": "534 B JSON (Med.)",
        "c_n3_sub": "Text 2,6x-3,9x kleiner → Antwort",
    },
    "fr": {
        "aria": "Flux de données : appel direct d'outils contre Code Mode",
        "d_title": "Appel direct",
        "d_meta": "1 appel / tour · sortie brute dans le contexte",
        "d_n1_title": "Modèle",
        "d_n1_code": "callTool(A)",
        "d_n1_sub": "tour 1",
        "d_n2_title": "Contexte LLM",
        "d_n2_code": "Texte brut complet",
        "d_n2_sub": "relu à chaque tour suivant",
        "d_n3_title": "Tour suivant",
        "d_n3_code": "Modèle → callTool(B)",
        "d_n3_sub": "sortie brute → Réponse",
        "c_title": "Code Mode",
        "c_meta": "chaîné en bac à sable · seul le JSON filtré entre",
        "c_n1_title": "Modèle",
        "c_n1_code": "run_script(JS)",
        "c_n1_sub": "un seul tour",
        "c_n2_title": "Bac à sable isolé",
        "c_n2_code": "callTool(A) → filtrer → callTool(B)",
        "c_n2_sub": "données intermédiaires jetées",
        "c_n3_title": "Contexte LLM",
        "c_n3_code": "534 o JSON (méd.)",
        "c_n3_sub": "texte 2,6x-3,9x plus petit → Réponse",
    },
    "pt-BR": {
        "aria": "Fluxo de dados: chamada direta de ferramentas versus Code Mode",
        "d_title": "Chamada direta",
        "d_meta": "1 chamada / turno · saída bruta fica no contexto",
        "d_n1_title": "Modelo",
        "d_n1_code": "callTool(A)",
        "d_n1_sub": "turno 1",
        "d_n2_title": "Contexto do LLM",
        "d_n2_code": "Texto bruto completo",
        "d_n2_sub": "relido em cada turno seguinte",
        "d_n3_title": "Próximo turno",
        "d_n3_code": "Modelo → callTool(B)",
        "d_n3_sub": "saída bruta → Resposta",
        "c_title": "Code Mode",
        "c_meta": "encadeado em sandbox · só JSON filtrado entra",
        "c_n1_title": "Modelo",
        "c_n1_code": "run_script(JS)",
        "c_n1_sub": "único turno",
        "c_n2_title": "Sandbox isolado",
        "c_n2_code": "callTool(A) → filtrar → callTool(B)",
        "c_n2_sub": "dados intermediários descartados",
        "c_n3_title": "Contexto do LLM",
        "c_n3_code": "534 B JSON (med.)",
        "c_n3_sub": "texto 2,6x-3,9x menor → Resposta",
    },
}


def tool_calling_modes_html(lang="en"):
    c = TOOL_CALLING_MODES.get(lang, TOOL_CALLING_MODES["en"])
    def node(cls, title, code, sub):
        return (
            f'<div class="mode-node {cls}">'
            f'<span class="mode-node-title">{html.escape(title)}</span>'
            f'<span class="mode-node-code">{html.escape(code)}</span>'
            f'<span class="mode-node-sub">{html.escape(sub)}</span>'
            f'</div>'
        )
    arrow = '<span class="mode-arrow" aria-hidden="true">→</span>'
    direct = (
        '<div class="mode-track direct">'
        f'<div class="mode-head"><span class="mode-title">{html.escape(c["d_title"])}</span>'
        f'<span class="mode-meta">{html.escape(c["d_meta"])}</span></div>'
        '<div class="mode-flow">'
        + node("model", c["d_n1_title"], c["d_n1_code"], c["d_n1_sub"])
        + arrow
        + node("heavy", c["d_n2_title"], c["d_n2_code"], c["d_n2_sub"])
        + arrow
        + node("step", c["d_n3_title"], c["d_n3_code"], c["d_n3_sub"])
        + '</div></div>'
    )
    codemode = (
        '<div class="mode-track codemode">'
        f'<div class="mode-head"><span class="mode-title">{html.escape(c["c_title"])}</span>'
        f'<span class="mode-meta">{html.escape(c["c_meta"])}</span></div>'
        '<div class="mode-flow">'
        + node("model", c["c_n1_title"], c["c_n1_code"], c["c_n1_sub"])
        + arrow
        + node("sandbox", c["c_n2_title"], c["c_n2_code"], c["c_n2_sub"])
        + arrow
        + node("light", c["c_n3_title"], c["c_n3_code"], c["c_n3_sub"])
        + '</div></div>'
    )
    return (
        f'<figure class="modes-diagram" role="img" aria-label="{html.escape(c["aria"], quote=True)}">'
        + direct + codemode + '</figure>'
    )


GWS_MCP_TRACKS = {
    "en": {
        "aria": "Google Workspace MCP architecture: Shared Public OAuth App versus Per-Account Personal Mode with Separate Human UI",
        "d_title": "Shared Public OAuth App",
        "d_meta": "Annual CASA + shared global quota",
        "d_n1_title": "Agentic OAuth App",
        "d_n1_code": "is_agentic=true (External)",
        "d_n1_sub": "Annual CASA AL1/AL2 required",
        "d_n2_title": "Standard Tier (Shared)",
        "d_n2_code": "5,000 units/day/product",
        "d_n2_sub": "500 Gmail searches globally",
        "d_n3_title": "Scaled Tier (Apr 2027)",
        "d_n3_code": "0 free MCP units",
        "d_n3_sub": "$5 / 1k searches on dev card",
        "c_title": "Per-Account Personal Mode + Separate Human UI",
        "c_meta": "$0/yr, no CASA, isolated quota per user",
        "c_n1_title": "Human UI (Standard ID)",
        "c_n1_code": "Calendar REST / IMAP",
        "c_n1_sub": "1M REST units/day, no CASA",
        "c_n2_title": "Personal Mode (Per Account)",
        "c_n2_code": "is_agentic=true (1-page setup)",
        "c_n2_sub": "5,000 free units/day per user",
        "c_n3_title": "Stateless /mcp/v1",
        "c_n3_code": "Form Elicitation card",
        "c_n3_sub": "On-demand reads, no warning",
    },
    "ko": {
        "aria": "Google Workspace MCP 구조 비교: 공용 External OAuth 앱과 계정별 Personal Mode·인간 UI 분리",
        "d_title": "공용 External OAuth 앱",
        "d_meta": "매년 CASA 심사 + 전 세계 공용 한도",
        "d_n1_title": "공용 Agentic 앱",
        "d_n1_code": "is_agentic=true (External)",
        "d_n1_sub": "매년 CASA AL1/AL2 필수",
        "d_n2_title": "Standard Tier (공용)",
        "d_n2_code": "제품당 일 5,000단위",
        "d_n2_sub": "전 세계 Gmail 검색 500회 한도",
        "d_n3_title": "Scaled Tier (2027.04)",
        "d_n3_code": "MCP 무료 0건",
        "d_n3_sub": "검색 1천 회당 $5 개발자 과금",
        "c_title": "계정별 Personal Mode + 인간 UI 분리",
        "c_meta": "연 $0 · CASA 면제 · 사용자별 독립 한도",
        "c_n1_title": "인간 UI (Standard ID)",
        "c_n1_code": "Calendar REST / IMAP",
        "c_n1_sub": "REST 일 100만 무료 · 무 CASA",
        "c_n2_title": "계정별 Personal Mode",
        "c_n2_code": "is_agentic=true (1페이지 설정)",
        "c_n2_sub": "계정당 일 5,000단위 독립 무료",
        "c_n3_title": "무상태 /mcp/v1",
        "c_n3_code": "Form Elicitation 카드",
        "c_n3_sub": "실시간 조회 · 경고 화면 없음",
    },
    "ja": {
        "aria": "Google Workspace MCP 構成比較：共有 External OAuth アプリ対アカウント別 Personal Mode と UI 分離",
        "d_title": "共有 External OAuth アプリ",
        "d_meta": "毎年の CASA 審査 + 全ユーザー共有枠",
        "d_n1_title": "共有 Agentic アプリ",
        "d_n1_code": "is_agentic=true (External)",
        "d_n1_sub": "毎年の CASA AL1/AL2 が必須",
        "d_n2_title": "Standard Tier（共有）",
        "d_n2_code": "1日 5,000 単位/製品",
        "d_n2_sub": "全体で Gmail 検索 500回上限",
        "d_n3_title": "Scaled Tier（2027年4月）",
        "d_n3_code": "MCP 無料枠 0",
        "d_n3_sub": "1,000回 $5 を開発者へ課金",
        "c_title": "アカウント別 Personal Mode + UI 分離",
        "c_meta": "年 $0・CASA 免除・ユーザー別独立枠",
        "c_n1_title": "人間用 UI（Standard ID）",
        "c_n1_code": "Calendar REST / IMAP",
        "c_n1_sub": "REST 日 100万無料・CASA 不要",
        "c_n2_title": "アカウント別 Personal Mode",
        "c_n2_code": "is_agentic=true（1ページ設定）",
        "c_n2_sub": "アカウントごとに日 5,000単位無料",
        "c_n3_title": "ステートレス /mcp/v1",
        "c_n3_code": "Form Elicitation カード",
        "c_n3_sub": "都度読み取り・警告画面なし",
    },
    "zh-Hans": {
        "aria": "Google Workspace MCP 架构对比：共享公开 OAuth 应用与按账号 Personal Mode 搭配独立人工 UI",
        "d_title": "共享公开 OAuth 应用",
        "d_meta": "年度 CASA 评估 + 全局共享配额",
        "d_n1_title": "共享 Agentic 应用",
        "d_n1_code": "is_agentic=true (External)",
        "d_n1_sub": "每年须过 CASA AL1/AL2",
        "d_n2_title": "Standard Tier（共享）",
        "d_n2_code": "每产品 5,000 单位/天",
        "d_n2_sub": "全局每天仅 500 次 Gmail 搜索",
        "d_n3_title": "Scaled Tier（2027年4月）",
        "d_n3_code": "MCP 免费额度为 0",
        "d_n3_sub": "每千次搜索 $5 计入开发者账单",
        "c_title": "按账号 Personal Mode + 独立人工 UI",
        "c_meta": "年费 $0 · 免 CASA · 每账号独立免费配额",
        "c_n1_title": "人工 UI（Standard ID）",
        "c_n1_code": "Calendar REST / IMAP",
        "c_n1_sub": "REST 日 100 万免费 · 无 CASA",
        "c_n2_title": "按账号 Personal Mode",
        "c_n2_code": "is_agentic=true（单页配置）",
        "c_n2_sub": "每账号每日独立 5,000 免费单位",
        "c_n3_title": "无状态 /mcp/v1",
        "c_n3_code": "Form Elicitation 审批卡",
        "c_n3_sub": "按需拉取 · 无未验证警告页",
    },
    "zh-Hant": {
        "aria": "Google Workspace MCP 架構對照：共用公開 OAuth 應用與依帳號 Personal Mode 搭配獨立人工 UI",
        "d_title": "共用公開 OAuth 應用",
        "d_meta": "年度 CASA 審查 + 全域共用配額",
        "d_n1_title": "共用 Agentic 應用",
        "d_n1_code": "is_agentic=true (External)",
        "d_n1_sub": "每年須通過 CASA AL1/AL2",
        "d_n2_title": "Standard Tier（共用）",
        "d_n2_code": "每產品每日 5,000 單位",
        "d_n2_sub": "全域每日僅 500 次 Gmail 搜尋",
        "d_n3_title": "Scaled Tier（2027年4月）",
        "d_n3_code": "MCP 免費額度為 0",
        "d_n3_sub": "每千次搜尋 $5 由開發者付費",
        "c_title": "依帳號 Personal Mode + 獨立人工 UI",
        "c_meta": "年費 $0 · 免 CASA · 依帳號獨立額度",
        "c_n1_title": "人工 UI（Standard ID）",
        "c_n1_code": "Calendar REST / IMAP",
        "c_n1_sub": "REST 日 100 萬免費 · 免 CASA",
        "c_n2_title": "依帳號 Personal Mode",
        "c_n2_code": "is_agentic=true（單頁設定）",
        "c_n2_sub": "每帳號每日獨立 5,000 免費單位",
        "c_n3_title": "無狀態 /mcp/v1",
        "c_n3_code": "Form Elicitation 核准卡",
        "c_n3_sub": "即時查詢 · 無未驗證警告頁",
    },
    "es": {
        "aria": "Arquitectura de Google Workspace MCP: app OAuth pública compartida frente a Personal Mode por cuenta con interfaz humana separada",
        "d_title": "App OAuth pública compartida",
        "d_meta": "CASA anual + cuota global compartida",
        "d_n1_title": "App OAuth agéntica",
        "d_n1_code": "is_agentic=true (External)",
        "d_n1_sub": "Exige CASA AL1/AL2 anual",
        "d_n2_title": "Standard Tier (compartido)",
        "d_n2_code": "5.000 unidades/día/producto",
        "d_n2_sub": "500 búsquedas Gmail globales",
        "d_n3_title": "Scaled Tier (abr. 2027)",
        "d_n3_code": "0 unidades MCP gratis",
        "d_n3_sub": "$5 / 1.000 búsquedas al dev",
        "c_title": "Personal Mode por cuenta + interfaz humana aparte",
        "c_meta": "$0/año, sin CASA, cuota aislada por usuario",
        "c_n1_title": "Interfaz humana (Standard ID)",
        "c_n1_code": "Calendar REST / IMAP",
        "c_n1_sub": "1M REST/día, sin CASA",
        "c_n2_title": "Personal Mode por cuenta",
        "c_n2_code": "is_agentic=true (1 página)",
        "c_n2_sub": "5.000 unidades gratis/usuario",
        "c_n3_title": "/mcp/v1 sin estado",
        "c_n3_code": "Tarjeta Form Elicitation",
        "c_n3_sub": "Lectura bajo demanda, sin aviso",
    },
    "de": {
        "aria": "Google Workspace MCP-Architektur: geteilte öffentliche OAuth-App versus Personal Mode pro Konto mit getrennter UI",
        "d_title": "Geteilte öffentliche OAuth-App",
        "d_meta": "Jährliche CASA + globales Kontingent",
        "d_n1_title": "Agentic-OAuth-App",
        "d_n1_code": "is_agentic=true (External)",
        "d_n1_sub": "Jährliche CASA AL1/AL2 Pflicht",
        "d_n2_title": "Standard Tier (geteilt)",
        "d_n2_code": "5.000 Einheiten/Tag/Produkt",
        "d_n2_sub": "500 Gmail-Suchen global",
        "d_n3_title": "Scaled Tier (Apr. 2027)",
        "d_n3_code": "0 freie MCP-Einheiten",
        "d_n3_sub": "$5 / 1k Suchen auf Dev-Karte",
        "c_title": "Personal Mode pro Konto + getrennte UI",
        "c_meta": "$0/Jahr, keine CASA, eigenes Kontingent",
        "c_n1_title": "Nutzer-UI (Standard-ID)",
        "c_n1_code": "Calendar REST / IMAP",
        "c_n1_sub": "1 Mio. REST/Tag, ohne CASA",
        "c_n2_title": "Personal Mode pro Konto",
        "c_n2_code": "is_agentic=true (1-Seiten-Setup)",
        "c_n2_sub": "5.000 freie Einheiten/Konto",
        "c_n3_title": "Zustandsloses /mcp/v1",
        "c_n3_code": "Form-Elicitation-Karte",
        "c_n3_sub": "Abruf bei Bedarf, keine Warnung",
    },
    "fr": {
        "aria": "Architecture Google Workspace MCP : app OAuth publique partagée contre Personal Mode par compte avec interface séparée",
        "d_title": "App OAuth publique partagée",
        "d_meta": "CASA annuelle + quota mondial partagé",
        "d_n1_title": "App OAuth agentique",
        "d_n1_code": "is_agentic=true (External)",
        "d_n1_sub": "CASA AL1/AL2 obligatoire",
        "d_n2_title": "Standard Tier (partagé)",
        "d_n2_code": "5 000 unités/jour/produit",
        "d_n2_sub": "500 recherches Gmail globales",
        "d_n3_title": "Scaled Tier (avril 2027)",
        "d_n3_code": "0 unité MCP gratuite",
        "d_n3_sub": "5 $ / 1 000 recherches au dev",
        "c_title": "Personal Mode par compte + UI humaine séparée",
        "c_meta": "0 $/an, sans CASA, quota isolé par compte",
        "c_n1_title": "UI humaine (Standard ID)",
        "c_n1_code": "Calendar REST / IMAP",
        "c_n1_sub": "1M REST/jour, sans CASA",
        "c_n2_title": "Personal Mode par compte",
        "c_n2_code": "is_agentic=true (1 page)",
        "c_n2_sub": "5 000 unités gratuites/compte",
        "c_n3_title": "/mcp/v1 sans état",
        "c_n3_code": "Carte Form Elicitation",
        "c_n3_sub": "Lecture à la demande, sans alerte",
    },
    "pt-BR": {
        "aria": "Arquitetura do Google Workspace MCP: app OAuth público compartilhado versus Personal Mode por conta com interface separada",
        "d_title": "App OAuth público compartilhado",
        "d_meta": "CASA anual + cota global compartilhada",
        "d_n1_title": "App OAuth agêntico",
        "d_n1_code": "is_agentic=true (External)",
        "d_n1_sub": "Exige CASA AL1/AL2 anual",
        "d_n2_title": "Standard Tier (compartilhado)",
        "d_n2_code": "5.000 unidades/dia/produto",
        "d_n2_sub": "500 buscas Gmail globais",
        "d_n3_title": "Scaled Tier (abr. 2027)",
        "d_n3_code": "0 unidades MCP grátis",
        "d_n3_sub": "$5 / 1k buscas no cartão do dev",
        "c_title": "Personal Mode por conta + UI humana separada",
        "c_meta": "$0/ano, sem CASA, cota isolada por conta",
        "c_n1_title": "UI humana (Standard ID)",
        "c_n1_code": "Calendar REST / IMAP",
        "c_n1_sub": "1M REST/dia, sem CASA",
        "c_n2_title": "Personal Mode por conta",
        "c_n2_code": "is_agentic=true (1 página)",
        "c_n2_sub": "5.000 unidades grátis/conta",
        "c_n3_title": "/mcp/v1 sem estado",
        "c_n3_code": "Cartão Form Elicitation",
        "c_n3_sub": "Leitura sob demanda, sem aviso",
    },
}


def gws_mcp_tracks_html(lang="en"):
    c = GWS_MCP_TRACKS.get(lang, GWS_MCP_TRACKS["en"])
    def node(cls, title, code, sub):
        return (
            f'<div class="mode-node {cls}">'
            f'<span class="mode-node-title">{html.escape(title)}</span>'
            f'<span class="mode-node-code">{html.escape(code)}</span>'
            f'<span class="mode-node-sub">{html.escape(sub)}</span>'
            f'</div>'
        )
    arrow = '<span class="mode-arrow" aria-hidden="true">→</span>'
    shared = (
        '<div class="mode-track direct">'
        f'<div class="mode-head"><span class="mode-title">{html.escape(c["d_title"])}</span>'
        f'<span class="mode-meta">{html.escape(c["d_meta"])}</span></div>'
        '<div class="mode-flow">'
        + node("model", c["d_n1_title"], c["d_n1_code"], c["d_n1_sub"])
        + arrow
        + node("heavy", c["d_n2_title"], c["d_n2_code"], c["d_n2_sub"])
        + arrow
        + node("step", c["d_n3_title"], c["d_n3_code"], c["d_n3_sub"])
        + '</div></div>'
    )
    personal = (
        '<div class="mode-track codemode">'
        f'<div class="mode-head"><span class="mode-title">{html.escape(c["c_title"])}</span>'
        f'<span class="mode-meta">{html.escape(c["c_meta"])}</span></div>'
        '<div class="mode-flow">'
        + node("model", c["c_n1_title"], c["c_n1_code"], c["c_n1_sub"])
        + arrow
        + node("sandbox", c["c_n2_title"], c["c_n2_code"], c["c_n2_sub"])
        + arrow
        + node("light", c["c_n3_title"], c["c_n3_code"], c["c_n3_sub"])
        + '</div></div>'
    )
    return (
        f'<figure class="modes-diagram" role="img" aria-label="{html.escape(c["aria"], quote=True)}">'
        + shared + personal + '</figure>'
    )


PROTOCOL_LAYERS = {
    "en": {
        "aria": "Two protocol boundaries in a coding agent workspace: Host-to-Agent wire protocols across 10 CLIs, and Agent-to-Tool per-session MCP injection",
        "d_title": "Host-to-Agent Layer (4 wire families across 10 CLIs)",
        "d_meta": "JSON-RPC / NDJSON over stdio",
        "d_n1_title": "Editor / Desktop Host",
        "d_n1_code": "UI, approvals, worktrees",
        "d_n1_sub": "One internal contract",
        "d_n2_title": "4 Wire Families",
        "d_n2_code": "ACP (6) · App Server · Stream-JSON (2) · Pi RPC",
        "d_n2_sub": "Typed events, not PTY scraping",
        "d_n3_title": "Native Agent CLI",
        "d_n3_code": "Own sign-in & session store",
        "d_n3_sub": "No config files mutated",
        "c_title": "Agent-to-Tool Layer (Zero-mutation per-session MCP)",
        "c_meta": "No writes to ~/.claude.json or config.toml",
        "c_n1_title": "Per-Session Injection",
        "c_n1_code": "--mcp-config · thread config · mcpServers · -e .cjs",
        "c_n1_sub": "Task-scoped token per run",
        "c_n2_title": "MCP Broker & Approvals",
        "c_n2_code": "5-tool gateway (~1.2k tokens)",
        "c_n2_sub": "Per-inner-call write checks",
        "c_n3_title": "Local & Remote Tools",
        "c_n3_code": "Browser, GitHub, Slack, Workspace",
        "c_n3_sub": "stdio / HTTP / stateless /mcp/v1",
    },
    "ko": {
        "aria": "코딩 에이전트 작업 환경의 두 프로토콜 경계: 10종 CLI의 호스트-에이전트 4개 계열과 설정 수정 없는 세션별 MCP 도구 주입",
        "d_title": "호스트-에이전트 계층 (10종 CLI의 4개 프로토콜 계열)",
        "d_meta": "stdio 기반 JSON-RPC / NDJSON",
        "d_n1_title": "에디터 / 데스크톱 앱",
        "d_n1_code": "UI, 승인 카드, worktree",
        "d_n1_sub": "내부 계약 층으로 통일",
        "d_n2_title": "4개 통신 계열",
        "d_n2_code": "ACP(6) · App Server · Stream-JSON(2) · Pi RPC",
        "d_n2_sub": "PTY 파싱 대신 구조화 이벤트",
        "d_n3_title": "순정 에이전트 CLI",
        "d_n3_code": "자체 로그인·세션 저장소",
        "d_n3_sub": "전역 설정 파일 미수정",
        "c_title": "에이전트-도구 계층 (설정 파일 수정 없는 세션별 MCP)",
        "c_meta": "~/.claude.json·config.toml 미수정",
        "c_n1_title": "세션별 주입 경로",
        "c_n1_code": "--mcp-config · 스레드 config · mcpServers · -e .cjs",
        "c_n1_sub": "작업마다 별도 토큰 발급",
        "c_n2_title": "MCP 브로커·승인 경계",
        "c_n2_code": "5개 관문 표면(약 1.2k 토큰)",
        "c_n2_sub": "내부 호출별 쓰기 승인 검사",
        "c_n3_title": "로컬·원격 도구",
        "c_n3_code": "브라우저, GitHub, Slack, Workspace",
        "c_n3_sub": "stdio / HTTP / 무상태 /mcp/v1",
    },
    "ja": {
        "aria": "コーディングエージェント環境の2つのプロトコル境界: 10種のCLIのホスト-エージェント4系統と設定変更なしのセッション別MCP注入",
        "d_title": "ホスト-エージェント層 (10種のCLI・4つの通信系統)",
        "d_meta": "stdio上のJSON-RPC / NDJSON",
        "d_n1_title": "エディタ / デスクトップアプリ",
        "d_n1_code": "UI、承認カード、worktree",
        "d_n1_sub": "単一の内部コントラクト",
        "d_n2_title": "4つの通信系統",
        "d_n2_code": "ACP(6) · App Server · Stream-JSON(2) · Pi RPC",
        "d_n2_sub": "PTYパース不要の型付きイベント",
        "d_n3_title": "純正エージェントCLI",
        "d_n3_code": "独自のログイン・セッション保存先",
        "d_n3_sub": "設定ファイルを書き換えない",
        "c_title": "エージェント-ツール層 (設定非変更のセッション別MCP)",
        "c_meta": "~/.claude.jsonやconfig.tomlを変更しない",
        "c_n1_title": "セッション別注入ルート",
        "c_n1_code": "--mcp-config · thread config · mcpServers · -e .cjs",
        "c_n1_sub": "タスク単位の専用トークン",
        "c_n2_title": "MCPブローカー・承認境界",
        "c_n2_code": "5ツール構成のゲートウェイ(約1.2kトークン)",
        "c_n2_sub": "内部呼び出しごとに書き込み承認",
        "c_n3_title": "ローカル・リモートツール",
        "c_n3_code": "ブラウザ、GitHub、Slack、Workspace",
        "c_n3_sub": "stdio / HTTP / ステートレス /mcp/v1",
    },
    "zh-Hans": {
        "aria": "编程智能体工作区的两道协议边界: 10款CLI的宿主-智能体4大协议族与不改配置的按会话MCP注入",
        "d_title": "宿主-智能体层 (10款CLI的4大通信协议族)",
        "d_meta": "基于stdio的JSON-RPC / NDJSON",
        "d_n1_title": "编辑器 / 桌面宿主",
        "d_n1_code": "UI、审批卡片、worktree",
        "d_n1_sub": "统一的内部协议契约",
        "d_n2_title": "4大协议族",
        "d_n2_code": "ACP(6) · App Server · Stream-JSON(2) · Pi RPC",
        "d_n2_sub": "结构化事件，取代PTY抓取",
        "d_n3_title": "原生智能体CLI",
        "d_n3_code": "保留原登录与本地会话存储",
        "d_n3_sub": "不修改全局配置文件",
        "c_title": "智能体-工具层 (零配置改动的按会话MCP注入)",
        "c_meta": "不写入~/.claude.json或config.toml",
        "c_n1_title": "按会话注入路径",
        "c_n1_code": "--mcp-config · thread config · mcpServers · -e .cjs",
        "c_n1_sub": "每个任务独立令牌",
        "c_n2_title": "MCP代理与审批边界",
        "c_n2_code": "5工具网关表面(约1.2k令牌)",
        "c_n2_sub": "按内部调用逐次校验写权限",
        "c_n3_title": "本地与远程工具",
        "c_n3_code": "浏览器、GitHub、Slack、Workspace",
        "c_n3_sub": "stdio / HTTP / 无状态 /mcp/v1",
    },
    "zh-Hant": {
        "aria": "程式設計代理工作區的兩道協定邊界: 10款CLI的宿主-代理4大協定族與不改設定的單一工作階段MCP注入",
        "d_title": "宿主-代理層 (10款CLI的4大通訊協定族)",
        "d_meta": "基於stdio的JSON-RPC / NDJSON",
        "d_n1_title": "編輯器 / 桌面宿主",
        "d_n1_code": "UI、核准卡片、worktree",
        "d_n1_sub": "單一內部契約層",
        "d_n2_title": "4大協定族",
        "d_n2_code": "ACP(6) · App Server · Stream-JSON(2) · Pi RPC",
        "d_n2_sub": "結構化事件，取代PTY擷取",
        "d_n3_title": "原生代理CLI",
        "d_n3_code": "沿用原登入與本機工作階段儲存",
        "d_n3_sub": "不改動全域設定檔",
        "c_title": "代理-工具層 (不改設定檔的單一工作階段MCP)",
        "c_meta": "不寫入~/.claude.json或config.toml",
        "c_n1_title": "按工作階段注入路徑",
        "c_n1_code": "--mcp-config · thread config · mcpServers · -e .cjs",
        "c_n1_sub": "每個任務獨立權杖",
        "c_n2_title": "MCP代理與核准邊界",
        "c_n2_code": "5工具閘道表面(約1.2k權杖)",
        "c_n2_sub": "逐一檢查內部寫入呼叫",
        "c_n3_title": "本機與遠端工具",
        "c_n3_code": "瀏覽器、GitHub、Slack、Workspace",
        "c_n3_sub": "stdio / HTTP / 無狀態 /mcp/v1",
    },
    "es": {
        "aria": "Dos fronteras de protocolo en un entorno de agentes de código: 4 familias Host-a-Agente en 10 CLIs e inyección MCP por sesión sin editar configuración",
        "d_title": "Capa Host-a-Agente (4 familias de protocolo en 10 CLIs)",
        "d_meta": "JSON-RPC / NDJSON sobre stdio",
        "d_n1_title": "Editor / App de escritorio",
        "d_n1_code": "UI, aprobaciones, worktrees",
        "d_n1_sub": "Un contrato interno común",
        "d_n2_title": "4 familias de protocolo",
        "d_n2_code": "ACP (6) · App Server · Stream-JSON (2) · Pi RPC",
        "d_n2_sub": "Eventos tipados, sin raspar PTY",
        "d_n3_title": "CLI nativo del agente",
        "d_n3_code": "Sesión e inicio propios",
        "d_n3_sub": "Sin alterar archivos de config",
        "c_title": "Capa Agente-a-Herramientas (MCP por sesión sin editar config)",
        "c_meta": "Sin escribir en ~/.claude.json ni config.toml",
        "c_n1_title": "Inyección por sesión",
        "c_n1_code": "--mcp-config · thread config · mcpServers · -e .cjs",
        "c_n1_sub": "Token aislado por tarea",
        "c_n2_title": "Broker MCP y aprobaciones",
        "c_n2_code": "Pasarela de 5 herramientas (~1.2k tokens)",
        "c_n2_sub": "Revisión de escritura por llamada",
        "c_n3_title": "Herramientas locales y remotas",
        "c_n3_code": "Navegador, GitHub, Slack, Workspace",
        "c_n3_sub": "stdio / HTTP / /mcp/v1 sin estado",
    },
    "de": {
        "aria": "Zwei Protokollgrenzen in einem Coding-Agent-Workspace: 4 Host-zu-Agent-Familien über 10 CLIs und sitzungsbezogene MCP-Injektion ohne Konfigurationsänderung",
        "d_title": "Host-zu-Agent-Schicht (4 Protokollfamilien über 10 CLIs)",
        "d_meta": "JSON-RPC / NDJSON über stdio",
        "d_n1_title": "Editor / Desktop-Host",
        "d_n1_code": "UI, Freigaben, Worktrees",
        "d_n1_sub": "Ein interner Vertrag",
        "d_n2_title": "4 Protokollfamilien",
        "d_n2_code": "ACP (6) · App Server · Stream-JSON (2) · Pi RPC",
        "d_n2_sub": "Typisierte Events statt PTY-Parsing",
        "d_n3_title": "Natives Agent-CLI",
        "d_n3_code": "Eigener Login & Session-Store",
        "d_n3_sub": "Keine Konfigurationsdateien geändert",
        "c_title": "Agent-zu-Tool-Schicht (Sitzungsbezogenes MCP ohne Config-Edits)",
        "c_meta": "Kein Schreiben in ~/.claude.json oder config.toml",
        "c_n1_title": "Injektion pro Sitzung",
        "c_n1_code": "--mcp-config · thread config · mcpServers · -e .cjs",
        "c_n1_sub": "Eigenes Token pro Aufgabe",
        "c_n2_title": "MCP-Broker & Freigaben",
        "c_n2_code": "5-Tool-Gateway (~1,2k Tokens)",
        "c_n2_sub": "Schreibprüfung je innerem Aufruf",
        "c_n3_title": "Lokale & entfernte Tools",
        "c_n3_code": "Browser, GitHub, Slack, Workspace",
        "c_n3_sub": "stdio / HTTP / zustandsloses /mcp/v1",
    },
    "fr": {
        "aria": "Deux frontières de protocole dans un espace d'agents de code : 4 familles Hôte-vers-Agent sur 10 CLI et injection MCP par session sans modifier la configuration",
        "d_title": "Couche Hôte-vers-Agent (4 familles sur 10 CLI)",
        "d_meta": "JSON-RPC / NDJSON sur stdio",
        "d_n1_title": "Éditeur / App desktop",
        "d_n1_code": "UI, validations, worktrees",
        "d_n1_sub": "Un contrat interne unique",
        "d_n2_title": "4 familles de protocoles",
        "d_n2_code": "ACP (6) · App Server · Stream-JSON (2) · Pi RPC",
        "d_n2_sub": "Événements typés, sans parsing PTY",
        "d_n3_title": "CLI natif de l'agent",
        "d_n3_code": "Connexion et sessions propres",
        "d_n3_sub": "Aucune config utilisateur modifiée",
        "c_title": "Couche Agent-vers-Outils (MCP par session sans toucher la config)",
        "c_meta": "Aucune écriture dans ~/.claude.json ou config.toml",
        "c_n1_title": "Injection par session",
        "c_n1_code": "--mcp-config · thread config · mcpServers · -e .cjs",
        "c_n1_sub": "Jeton isolé par tâche",
        "c_n2_title": "Broker MCP et validations",
        "c_n2_code": "Passerelle 5 outils (~1,2k jetons)",
        "c_n2_sub": "Contrôle d'écriture par appel interne",
        "c_n3_title": "Outils locaux et distants",
        "c_n3_code": "Navigateur, GitHub, Slack, Workspace",
        "c_n3_sub": "stdio / HTTP / /mcp/v1 sans état",
    },
    "pt-BR": {
        "aria": "Duas fronteiras de protocolo em um workspace de agentes de código: 4 famílias Host-para-Agente em 10 CLIs e injeção MCP por sessão sem editar configurações",
        "d_title": "Camada Host-para-Agente (4 famílias em 10 CLIs)",
        "d_meta": "JSON-RPC / NDJSON via stdio",
        "d_n1_title": "Editor / App desktop",
        "d_n1_code": "UI, aprovações, worktrees",
        "d_n1_sub": "Um contrato interno único",
        "d_n2_title": "4 famílias de protocolo",
        "d_n2_code": "ACP (6) · App Server · Stream-JSON (2) · Pi RPC",
        "d_n2_sub": "Eventos tipados, sem raspar PTY",
        "d_n3_title": "CLI nativo do agente",
        "d_n3_code": "Login e sessões próprios",
        "d_n3_sub": "Sem alterar arquivos de config",
        "c_title": "Camada Agente-para-Ferramentas (MCP por sessão sem editar config)",
        "c_meta": "Sem gravar em ~/.claude.json ou config.toml",
        "c_n1_title": "Injeção por sessão",
        "c_n1_code": "--mcp-config · thread config · mcpServers · -e .cjs",
        "c_n1_sub": "Token isolado por tarefa",
        "c_n2_title": "Broker MCP e aprovações",
        "c_n2_code": "Gateway de 5 ferramentas (~1,2k tokens)",
        "c_n2_sub": "Validação de escrita por chamada",
        "c_n3_title": "Ferramentas locais e remotas",
        "c_n3_code": "Navegador, GitHub, Slack, Workspace",
        "c_n3_sub": "stdio / HTTP / /mcp/v1 sem estado",
    },
}


BROWSER_AUTH_BOUNDARY = {
    "en": {
        "aria": "Three-way boundary for AI agent browser authentication",
        "t1": "1. Agent & Host Vault", "m1": "Model never sees values or length",
        "a1": ("AI agent", "snapshots (<redacted>)", "Calls vault or handoff"),
        "a2": ("Host OS keychain", "isolated DOM + CDP", "Passwords, TOTP, software passkeys"),
        "a3": ("Target HTTPS site", "eTLD+1 & ancestor frames", "Native setter + single assertion"),
        "t2": "2. Human Handoff", "m2": "Person-only by policy",
        "b1": ("Touch ID / phone keys", "Platform WebAuthn", "Never exposed to agents"),
        "b2": ("Cards & pre-scripted pages", "No agent card tool", "Refuse autofill after JS eval"),
        "b3": ("CAPTCHAs & anti-bot", "Account-ban risk", "Keep behind human handoff"),
    },
    "ko": {
        "aria": "AI 에이전트 브라우저 인증의 3단계 경계",
        "t1": "1. 에이전트 · 호스트 금고", "m1": "모델에 값과 길이 미노출",
        "a1": ("AI 에이전트", "스냅샷 (<redacted>)", "금고 채우기 또는 핸드오프 요청"),
        "a2": ("호스트 OS 키체인", "격리 DOM + CDP", "비밀번호 · TOTP · 소프트웨어 패스키"),
        "a3": ("대상 HTTPS 사이트", "eTLD+1 · 전체 상위 프레임", "네이티브 setter + 1회 서명"),
        "t2": "2. 사람 직접 처리", "m2": "정책상 사람 전용 유지",
        "b1": ("Touch ID · 휴대폰 키", "플랫폼 WebAuthn", "에이전트 접근 불가"),
        "b2": ("결제 카드 · JS 실행 페이지", "카드 도구 없음", "사전 JS 실행 시 자동 채우기 거절"),
        "b3": ("CAPTCHA · 봇 탐지", "계정 제재 위험", "사람 핸드오프로 유지"),
    },
    "ja": {
        "aria": "AIエージェントのブラウザ認証における3段階の境界",
        "t1": "1. エージェントとホスト金庫", "m1": "モデルには値も文字数も渡さない",
        "a1": ("AIエージェント", "スナップショット (<redacted>)", "金庫入力か引き継ぎを要求"),
        "a2": ("ホストOSキーチェーン", "隔離DOM + CDP", "パスワード・TOTP・仮想パスキー"),
        "a3": ("対象HTTPSサイト", "eTLD+1・全祖先フレーム", "ネイティブsetter + 1回署名"),
        "t2": "2. 人への引き継ぎ", "m2": "ポリシー上、人間専用",
        "b1": ("Touch ID / スマホ鍵", "プラットフォームWebAuthn", "エージェントには非公開"),
        "b2": ("カード・JS実行済みページ", "カード入力ツールなし", "JS実行後の自動入力を拒否"),
        "b3": ("CAPTCHA・ボット対策", "アカウント停止リスク", "必ず人手へ引き継ぐ"),
    },
    "zh-Hans": {
        "aria": "AI 代理浏览器认证的三层边界",
        "t1": "1. 代理与宿主保险库", "m1": "模型看不到值与长度",
        "a1": ("AI 代理", "快照 (<redacted>)", "调用保险库或人工接管"),
        "a2": ("宿主系统钥匙串", "隔离 DOM + CDP", "密码、TOTP、软件通行密钥"),
        "a3": ("目标 HTTPS 站点", "eTLD+1 与祖先框架", "原生 setter + 单次签名"),
        "t2": "2. 人工接管", "m2": "策略限定本人操作",
        "b1": ("Touch ID / 手机密钥", "平台 WebAuthn", "绝不暴露给代理"),
        "b2": ("支付卡与已跑 JS 页面", "不提供卡片工具", "跑过 JS 即拒自动填充"),
        "b3": ("CAPTCHA 与反机器人", "账号封禁风险", "留在人工接管范围"),
    },
    "zh-Hant": {
        "aria": "AI 代理瀏覽器驗證的三層邊界",
        "t1": "1. 代理與本機金庫", "m1": "模型看不到值與長度",
        "a1": ("AI 代理", "快照 (<redacted>)", "呼叫金庫或人工接手"),
        "a2": ("本機系統鑰匙圈", "隔離 DOM + CDP", "密碼、TOTP、軟體通行密鑰"),
        "a3": ("目標 HTTPS 網站", "eTLD+1 與祖先框架", "原生 setter + 單次簽章"),
        "t2": "2. 人工接手", "m2": "政策限定本人操作",
        "b1": ("Touch ID / 手機金鑰", "平台 WebAuthn", "絕不開放給代理"),
        "b2": ("付款卡與已跑 JS 頁面", "不提供卡片工具", "跑過 JS 即拒自動填入"),
        "b3": ("CAPTCHA 與反機器人", "帳號停權風險", "保留給人工接手"),
    },
    "de": {
        "aria": "Dreistufige Grenze für Browser-Login durch KI-Agenten",
        "t1": "1. Agent & Host-Tresor", "m1": "Modell sieht weder Wert noch Länge",
        "a1": ("KI-Agent", "Snapshots (<redacted>)", "Ruft Tresor oder Handover"),
        "a2": ("OS-Schlüsselbund", "Isoliertes DOM + CDP", "Passwörter, TOTP, Passkeys"),
        "a3": ("HTTPS-Zielseite", "eTLD+1 & Eltern-Frames", "Nativer Setter + 1 Assertion"),
        "t2": "2. Menschliches Handover", "m2": "Per Richtlinie nur Mensch",
        "b1": ("Touch ID / Handy-Keys", "Plattform-WebAuthn", "Nie für Agenten sichtbar"),
        "b2": ("Karten & JS-Seiten", "Kein Karten-Tool", "Kein Fill nach JS-Eval"),
        "b3": ("CAPTCHAs & Anti-Bot", "Risiko: Kontosperre", "Bleibt beim Menschen"),
    },
    "fr": {
        "aria": "Frontière en trois couches pour la connexion navigateur des agents IA",
        "t1": "1. Agent et coffre-fort hôte", "m1": "Le modèle ne voit ni valeur ni longueur",
        "a1": ("Agent IA", "Snapshots (<redacted>)", "Appelle coffre ou reprise"),
        "a2": ("Trousseau OS hôte", "DOM isolé + CDP", "Mots de passe, TOTP, passkeys"),
        "a3": ("Site HTTPS cible", "eTLD+1 et frames parents", "Setter natif + 1 assertion"),
        "t2": "2. Reprise humaine", "m2": "Réservé à l'humain par règle",
        "b1": ("Touch ID / téléphone", "WebAuthn plateforme", "Jamais exposé aux agents"),
        "b2": ("Cartes et pages JS", "Aucun outil carte", "Refus après eval JS"),
        "b3": ("CAPTCHA et anti-bot", "Risque de bannissement", "Reste en reprise humaine"),
    },
    "es": {
        "aria": "Frontera triple para autenticación de agentes IA en el navegador",
        "t1": "1. Agente y bóveda local", "m1": "El modelo no ve valor ni longitud",
        "a1": ("Agente de IA", "snapshots (<redacted>)", "Pide bóveda o entrega humana"),
        "a2": ("Llavero del SO host", "DOM aislado + CDP", "Claves, TOTP y passkeys software"),
        "a3": ("Sitio HTTPS destino", "eTLD+1 y marcos ancestros", "Setter nativo + una aserción"),
        "t2": "2. Entrega humana", "m2": "Solo persona por política",
        "b1": ("Touch ID / teléfono", "WebAuthn de plataforma", "Nunca expuestas al agente"),
        "b2": ("Tarjetas y JS previo", "Sin herramienta de tarjetas", "Rechaza relleno tras eval JS"),
        "b3": ("CAPTCHA y anti-bot", "Riesgo de bloqueo", "Queda en manos humanas"),
    },
    "pt-BR": {
        "aria": "Fronteira tripla para autenticação de agentes de IA no navegador",
        "t1": "1. Agente e cofre local", "m1": "Modelo nunca vê valor ou tamanho",
        "a1": ("Agente de IA", "snapshots (<redacted>)", "Pede cofre ou entrega humana"),
        "a2": ("Chaveiro do SO host", "DOM isolado + CDP", "Senhas, TOTP e passkeys software"),
        "a3": ("Site HTTPS de destino", "eTLD+1 e frames ancestrais", "Setter nativo + uma asserção"),
        "t2": "2. Entrega humana", "m2": "Só humano por política",
        "b1": ("Touch ID / celular", "WebAuthn de plataforma", "Nunca expostas ao agente"),
        "b2": ("Cartões e JS prévio", "Sem ferramenta de cartão", "Recusa preencher após eval JS"),
        "b3": ("CAPTCHAs e anti-bot", "Risco de banimento", "Fica com entrega humana"),
    },
}

LAZY_PROFILE_SPLIT = {
    "en": {
        "aria": "Lazy browser profile splitting for parallel agent tasks",
        "t1": "Default: Shared Profile", "m1": "0 cookie copies during human browsing",
        "a1": ("Task A / B / C", "Human sign-in", "One shared Chromium profile"),
        "a2": ("No broadcasting", "0 copy storms", "Multi-account jars stay intact"),
        "a3": ("Instant availability", "All open tasks", "Zero extra disk folders"),
        "t2": "On Agent Sign-In: Lazy Split", "m2": "Fork once right before agent auth",
        "b1": ("Agent triggers auth", "Vault fill / password / JS", "Only that task forks once"),
        "b2": ("Exact cookie clone", 'domain == "" (host-only)', "Drop CHIPS, no shape clash"),
        "b3": ("Isolated task profile", "Reopen tab in place", "Other tasks untouched"),
    },
    "ko": {
        "aria": "병렬 에이전트 작업을 위한 브라우저 프로필 지연 분리",
        "t1": "기본 상태: 공유 프로필", "m1": "사람 브라우징 중 쿠키 복사 0회",
        "a1": ("작업 A / B / C", "사람 로그인", "공유 Chromium 프로필 1개"),
        "a2": ("브로드캐스팅 없음", "복사 폭풍 0회", "Google 다중 계정 묶음 유지"),
        "a3": ("모든 탭 즉시 반영", "열린 작업 전체", "추가 디스크 폴더 0개"),
        "t2": "에이전트 로그인 시: 지연 분리", "m2": "인증 직전에 1회만 분기",
        "b1": ("에이전트 인증 시작", "금고 · 비밀번호 · JS", "해당 작업만 최초 1회 분기"),
        "b2": ("쿠키 모양 정확 복제", 'domain == "" (호스트 전용)', "CHIPS 제외 · 충돌 선제 삭제"),
        "b3": ("작업 전용 디스크 프로필", "탭 제자리 1회 재오픈", "다른 작업 로그인 영향 없음"),
    },
    "ja": {
        "aria": "並列エージェントタスクのブラウザプロフィール遅延分離",
        "t1": "デフォルト：共有プロフィール", "m1": "人のブラウジング中はCookieコピー0回",
        "a1": ("タスク A / B / C", "人間のログイン", "共有Chromiumプロフィール1つ"),
        "a2": ("ブロードキャストなし", "コピー嵐 0回", "複数アカウントJarを保持"),
        "a3": ("即時反映", "開いている全タスク", "余計なディスクフォルダ 0個"),
        "t2": "エージェント認証時：遅延分離", "m2": "認証直前に1回だけ分岐",
        "b1": ("エージェントが認証開始", "金庫入力 / パスワード / JS", "そのタスクだけ1回分岐"),
        "b2": ("形状を保ったCookie複製", 'domain == "" (ホスト専用)', "CHIPS除外・形状衝突なし"),
        "b3": ("独立タスクプロフィール", "タブをその場で開き直す", "他タスクには影響なし"),
    },
    "zh-Hans": {
        "aria": "并发代理任务的浏览器配置目录延迟拆分",
        "t1": "默认：共享配置目录", "m1": "人工浏览期间 0 次 Cookie 复制",
        "a1": ("任务 A / B / C", "人工登录", "共用一个 Chromium 目录"),
        "a2": ("不做广播", "0 复制风暴", "多账号 Cookie 完整保留"),
        "a3": ("立即可用", "全部打开的任务", "0 额外磁盘目录"),
        "t2": "代理登录时：延迟拆分", "m2": "代理认证前仅分叉一次",
        "b1": ("代理触发认证", "保险库填充 / 密码 / JS", "仅该任务分叉一次"),
        "b2": ("精确克隆 Cookie", 'domain == "" (仅限主机)', "跳过 CHIPS、无形态冲突"),
        "b3": ("独立任务配置目录", "就地重开标签页", "不影响其他任务"),
    },
    "zh-Hant": {
        "aria": "並行代理任務的瀏覽器設定檔延遲拆分",
        "t1": "預設：共用設定檔", "m1": "人工瀏覽期間 0 次 Cookie 複製",
        "a1": ("任務 A / B / C", "人工登入", "共用一份 Chromium 設定檔"),
        "a2": ("不做廣播", "0 複製風暴", "多帳號 Cookie 完整保留"),
        "a3": ("立即可用", "全部開啟的任務", "0 額外磁碟資料夾"),
        "t2": "代理登入時：延遲拆分", "m2": "代理驗證前只分支一次",
        "b1": ("代理觸發驗證", "金庫填入 / 密碼 / JS", "僅該任務分支一次"),
        "b2": ("精確複製 Cookie", 'domain == "" (僅限主機)', "略過 CHIPS、無形狀衝突"),
        "b3": ("獨立任務設定檔", "原地重開分頁", "不影響其他任務"),
    },
    "de": {
        "aria": "Verzögertes Aufteilen von Browserprofilen für parallele Agenten-Tasks",
        "t1": "Standard: Gemeinsames Profil", "m1": "0 Cookie-Kopien beim Surfen",
        "a1": ("Task A / B / C", "Menschlicher Login", "Ein Chromium-Profil"),
        "a2": ("Kein Broadcast", "0 Kopierstürme", "Multi-Account bleibt intakt"),
        "a3": ("Sofort verfügbar", "Alle offenen Tasks", "Keine extra Ordner"),
        "t2": "Bei Agenten-Login: Lazy Split", "m2": "Einmal abzweigen vor Auth",
        "b1": ("Agent startet Auth", "Vault / Passwort / JS", "Nur dieser Task zweigt ab"),
        "b2": ("Exakter Cookie-Klon", 'domain == "" (host-only)', "Ohne CHIPS, kein Konflikt"),
        "b3": ("Isoliertes Task-Profil", "Tab vor Ort neu laden", "Andere Tasks unberührt"),
    },
    "fr": {
        "aria": "Séparation à la demande des profils navigateur pour les tâches parallèles",
        "t1": "Défaut : profil partagé", "m1": "0 copie de cookie en navigation humaine",
        "a1": ("Tâche A / B / C", "Connexion humaine", "Un seul profil Chromium"),
        "a2": ("Aucune diffusion", "0 tempête de copies", "Multi-comptes préservés"),
        "a3": ("Dispo immédiate", "Toutes tâches ouvertes", "0 dossier disque en plus"),
        "t2": "Connexion agent : séparation", "m2": "Fork unique avant auth agent",
        "b1": ("L'agent lance l'auth", "Coffre / mot de passe / JS", "Seule cette tâche bifurque"),
        "b2": ("Clone exact des cookies", 'domain == "" (host-only)', "Sans CHIPS, zéro conflit"),
        "b3": ("Profil de tâche isolé", "Onglet rouvert sur place", "Autres tâches intactes"),
    },
    "es": {
        "aria": "Separación diferida de perfiles de navegador para tareas paralelas de agentes",
        "t1": "Por defecto: perfil común", "m1": "0 copias al navegar en modo humano",
        "a1": ("Tarea A / B / C", "Acceso humano", "Un perfil Chromium común"),
        "a2": ("Sin difusión", "0 tormentas de copias", "Multicuenta sigue intacta"),
        "a3": ("Disponible al instante", "Todas las tareas abiertas", "Cero carpetas extra en disco"),
        "t2": "Login del agente: split diferido", "m2": "Bifurca una vez antes del login",
        "b1": ("Agente inicia acceso", "Bóveda / contraseña / JS", "Solo esa tarea se bifurca"),
        "b2": ("Clon exacto de cookies", 'domain == "" (host-only)', "Omite CHIPS, sin choque"),
        "b3": ("Perfil aislado de tarea", "Reabre pestaña en su sitio", "Otras tareas sin cambios"),
    },
    "pt-BR": {
        "aria": "Separação sob demanda de perfis de navegador para tarefas paralelas de agentes",
        "t1": "Padrão: perfil compartilhado", "m1": "0 cópias na navegação humana",
        "a1": ("Tarefa A / B / C", "Login humano", "Um perfil Chromium comum"),
        "a2": ("Sem propagação", "0 tempestades de cópia", "Multiconta segue intacta"),
        "a3": ("Disponível na hora", "Todas as tarefas abertas", "Zero pastas extras no disco"),
        "t2": "Login do agente: split sob demanda", "m2": "Bifurca uma vez antes do login",
        "b1": ("Agente inicia login", "Cofre / senha / JS", "Só essa tarefa bifurca"),
        "b2": ("Clone exato de cookies", 'domain == "" (host-only)', "Pula CHIPS, sem conflito"),
        "b3": ("Perfil isolado da tarefa", "Reabre aba no mesmo lugar", "Outras tarefas intactas"),
    },
}


def two_track_matte_diagram_html(table, lang="en", arrows=(True, True)):
    c = table.get(lang, table["en"])
    def node(cls, item):
        title, code, sub = item
        return (
            f'<div class="mode-node {cls}">'
            f'<span class="mode-node-title">{html.escape(title)}</span>'
            f'<span class="mode-node-code">{html.escape(code)}</span>'
            f'<span class="mode-node-sub">{html.escape(sub)}</span>'
            f'</div>'
        )
    sep1 = '<span class="mode-arrow" aria-hidden="true">→</span>' if arrows[0] else '<span class="mode-arrow" aria-hidden="true">·</span>'
    sep2 = '<span class="mode-arrow" aria-hidden="true">→</span>' if arrows[1] else '<span class="mode-arrow" aria-hidden="true">·</span>'
    track1 = (
        '<div class="mode-track direct">'
        f'<div class="mode-head"><span class="mode-title">{html.escape(c["t1"])}</span>'
        f'<span class="mode-meta">{html.escape(c["m1"])}</span></div>'
        '<div class="mode-flow">'
        + node("model", c["a1"]) + sep1
        + node("step", c["a2"]) + sep1
        + node("light", c["a3"])
        + '</div></div>'
    )
    track2 = (
        '<div class="mode-track codemode">'
        f'<div class="mode-head"><span class="mode-title">{html.escape(c["t2"])}</span>'
        f'<span class="mode-meta">{html.escape(c["m2"])}</span></div>'
        '<div class="mode-flow">'
        + node("model", c["b1"]) + sep2
        + node("sandbox", c["b2"]) + sep2
        + node("light", c["b3"])
        + '</div></div>'
    )
    # Optional third track for results that follow from both tracks.
    track3 = (
        '<div class="mode-track direct">'
        f'<div class="mode-head"><span class="mode-title">{html.escape(c["t3"])}</span>'
        f'<span class="mode-meta">{html.escape(c["m3"])}</span></div>'
        '<div class="mode-flow">'
        + node("step", c["c1"]) + sep2
        + node("step", c["c2"]) + sep2
        + node("light", c["c3"])
        + '</div></div>'
    ) if "t3" in c else ""
    return (
        f'<figure class="modes-diagram" role="img" aria-label="{html.escape(c["aria"], quote=True)}">'
        + track1 + track2 + track3 + '</figure>'
    )


CLAUDE_LIMIT_WEIGHTS = {
    "en": {
        "aria": "Measured Claude Code weekly quota weights by token type and model",
        "t1": "Opus 5.6: Quota Weight vs API Price", "m1": "Normalized to fresh input = 1.00x",
        "a1": ("Fresh & Output", "1.00x · ~4.6x", "Tracks 1:5 API (~$3 / 0.1%)"),
        "a2": ("1h Cache Write ($8/M API)", "1.16x measured (not 2.0x)", "Matches ~5m rate (~$5.2 / 0.1%)"),
        "a3": ("Cache Read ($0.20/M)", "0.027x (not 0.05x)", "~45% extra off (~$5.6 / 0.1%)"),
        "t2": "Sonnet 5.6 vs Opus 5.6 (~$26 API Spend)", "m2": "Half API price, ~30% less quota per token",
        "b1": ("Fresh ($27.2)", "Opus +0.9% · Sonnet +1.2%", "0.67x quota / tok"),
        "b2": ("1h Cache Write ($25.7)", "Opus +0.5% · Sonnet +0.7%", "0.70–0.74x / tok (~1.49x $/1%)"),
        "b3": ("Cache Read (141M vs 177M)", "Opus +0.5% · Sonnet +0.5%", "~0.68x quota / tok"),
    },
    "ko": {
        "aria": "토큰 종류 및 모델별 Claude Code 주간 한도 실측 가중치",
        "t1": "Opus 5.6: 실측 가중치 대 API 정가", "m1": "비캐시 입력 = 1.00배 기준",
        "a1": ("비캐시 입력·출력", "1.00배 · ~4.6배", "API 1:5 근접 (~$3 / 0.1%)"),
        "a2": ("1h 캐시 쓰기 ($8/M 정가)", "실측 1.16배 (2.0배 미만)", "5분 캐시 수준 (~$5.2 / 0.1%)"),
        "a3": ("캐시 읽기 ($0.20/M)", "0.027배 (0.05배 미만)", "정가 대비 ~45% 할인 (~$5.6)"),
        "t2": "Sonnet 5.6 대 Opus 5.6 (정가 ~$26 기준)", "m2": "정가는 절반, 토큰당 한도는 약 30% 절감",
        "b1": ("비캐시 ($27.2)", "Opus +0.9% · Sonnet +1.2%", "토큰당 0.67배"),
        "b2": ("1h 캐시 쓰기 ($25.7)", "Opus +0.5% · Sonnet +0.7%", "토큰당 0.70~0.74배 (1%당 1.49배)"),
        "b3": ("캐시 읽기 (141M 대 177M)", "Opus +0.5% · Sonnet +0.5%", "토큰당 ~0.68배"),
    },
    "ja": {
        "aria": "トークン種別・モデル別のClaude Code週間制限の実測重み",
        "t1": "Opus 5.6：実測重みとAPI定価", "m1": "通常入力 = 1.00倍を基準",
        "a1": ("通常入力・出力", "1.00倍 · ~4.6倍", "API 1:5に連動 (~$3 / 0.1%)"),
        "a2": ("1時間キャッシュ書込 ($8/M)", "実測1.16倍 (2.0倍未満)", "5分キャッシュ水準 (~$5.2 / 0.1%)"),
        "a3": ("キャッシュ読込 ($0.20/M)", "0.027倍 (0.05倍未満)", "定価比さらに約45%減 (~$5.6)"),
        "t2": "Sonnet 5.6 対 Opus 5.6 (定価約$26)", "m2": "定価は半額、消費枠は約30%減",
        "b1": ("通常入力 ($27.2)", "Opus +0.9% · Sonnet +1.2%", "トークンあたり0.67倍"),
        "b2": ("1時間書込 ($25.7)", "Opus +0.5% · Sonnet +0.7%", "0.70〜0.74倍 (1%あたり1.49倍)"),
        "b3": ("読込 (141M 対 177M)", "Opus +0.5% · Sonnet +0.5%", "トークンあたり~0.68倍"),
    },
    "zh-Hans": {
        "aria": "按 Token 类型与模型实测的 Claude Code 每周配额权重",
        "t1": "Opus 5.6：实测权重对比 API 标价", "m1": "以常规输入 = 1.00x 为基准",
        "a1": ("常规输入与输出", "1.00x · ~4.6x", "贴近 API 1:5 (~$3 / 0.1%)"),
        "a2": ("1小时缓存写入 ($8/M)", "实测 1.16x (低于 2.0x)", "接近 5 分钟费率 (~$5.2 / 0.1%)"),
        "a3": ("缓存读取 ($0.20/M)", "0.027x (低于 0.05x)", "较标价再降约 45% (~$5.6)"),
        "t2": "Sonnet 5.6 对比 Opus 5.6 (标价约 $26)", "m2": "API 标价减半，单 Token 配额约省 30%",
        "b1": ("常规输入 ($27.2)", "Opus +0.9% · Sonnet +1.2%", "单 Token 0.67x"),
        "b2": ("1小时写入 ($25.7)", "Opus +0.5% · Sonnet +0.7%", "0.70–0.74x (每 1% 约 1.49x)"),
        "b3": ("缓存读取 (141M vs 177M)", "Opus +0.5% · Sonnet +0.5%", "单 Token ~0.68x"),
    },
    "zh-Hant": {
        "aria": "依 Token 類型與模型實測的 Claude Code 每週額度權重",
        "t1": "Opus 5.6：實測權重對比 API 定價", "m1": "以一般輸入 = 1.00x 為基準",
        "a1": ("一般輸入與輸出", "1.00x · ~4.6x", "貼近 API 1:5 (~$3 / 0.1%)"),
        "a2": ("1小時快取寫入 ($8/M)", "實測 1.16x (低於 2.0x)", "接近 5 分鐘費率 (~$5.2 / 0.1%)"),
        "a3": ("快取讀取 ($0.20/M)", "0.027x (低於 0.05x)", "較定價再折約 45% (~$5.6)"),
        "t2": "Sonnet 5.6 對比 Opus 5.6 (定價約 $26)", "m2": "API 定價減半，單 Token 額度約省 30%",
        "b1": ("一般輸入 ($27.2)", "Opus +0.9% · Sonnet +1.2%", "單 Token 0.67x"),
        "b2": ("1小時寫入 ($25.7)", "Opus +0.5% · Sonnet +0.7%", "0.70–0.74x (每 1% 約 1.49x)"),
        "b3": ("快取讀取 (141M vs 177M)", "Opus +0.5% · Sonnet +0.5%", "單 Token ~0.68x"),
    },
    "de": {
        "aria": "Gemessene Claude-Code-Wochenlimit-Gewichte nach Token-Typ und Modell",
        "t1": "Opus 5.6: Limit-Gewicht vs. API-Preis", "m1": "Normiert auf Fresh Input = 1.00x",
        "a1": ("Fresh & Output", "1.00x · ~4.6x", "Folgt 1:5-API (~$3 / 0.1%)"),
        "a2": ("1h-Cache-Write ($8/M API)", "1.16x gemessen (statt 2.0x)", "Nahe 5m-Rate (~$5.2 / 0.1%)"),
        "a3": ("Cache-Read ($0.20/M)", "0.027x (statt 0.05x)", "~45% extra Rabatt (~$5.6)"),
        "t2": "Sonnet 5.6 vs. Opus 5.6 (~$26 API-Wert)", "m2": "Halber API-Preis, ~30% weniger Limit pro Token",
        "b1": ("Fresh ($27.2)", "Opus +0.9% · Sonnet +1.2%", "0.67x Limit / Tok"),
        "b2": ("1h-Cache-Write ($25.7)", "Opus +0.5% · Sonnet +0.7%", "0.70–0.74x / Tok (~1.49x $/1%)"),
        "b3": ("Cache-Read (141M vs 177M)", "Opus +0.5% · Sonnet +0.5%", "~0.68x Limit / Tok"),
    },
    "fr": {
        "aria": "Poids mesurés du quota hebdomadaire Claude Code par type de jeton et modèle",
        "t1": "Opus 5.6 : poids mesuré vs tarif API", "m1": "Normalisé sur entrée brute = 1.00x",
        "a1": ("Entrée et sortie", "1.00x · ~4.6x", "Suit le ratio 1:5 (~$3 / 0.1%)"),
        "a2": ("Écriture cache 1h ($8/M)", "1.16x mesuré (pas 2.0x)", "Proche du tarif 5m (~$5.2 / 0.1%)"),
        "a3": ("Lecture cache ($0.20/M)", "0.027x (pas 0.05x)", "~45% en moins (~$5.6 / 0.1%)"),
        "t2": "Sonnet 5.6 vs Opus 5.6 (~$26 tarif API)", "m2": "Moitié prix API, ~30% de quota en moins par jeton",
        "b1": ("Entrée ($27.2)", "Opus +0.9% · Sonnet +1.2%", "0.67x quota / jeton"),
        "b2": ("Écriture 1h ($25.7)", "Opus +0.5% · Sonnet +0.7%", "0.70–0.74x (~1.49x $/1%)"),
        "b3": ("Lecture (141M vs 177M)", "Opus +0.5% · Sonnet +0.5%", "~0.68x quota / jeton"),
    },
    "es": {
        "aria": "Pesos medidos del límite semanal de Claude Code por tipo de token y modelo",
        "t1": "Opus 5.6: peso medido vs. precio API", "m1": "Normalizado a entrada directa = 1.00x",
        "a1": ("Entrada y salida", "1.00x · ~4.6x", "Sigue el 1:5 API (~$3 / 0.1%)"),
        "a2": ("Escritura caché 1h ($8/M)", "1.16x medido (no 2.0x)", "Cerca de tarifa 5m (~$5.2 / 0.1%)"),
        "a3": ("Lectura caché ($0.20/M)", "0.027x (no 0.05x)", "~45% menos extra (~$5.6 / 0.1%)"),
        "t2": "Sonnet 5.6 vs. Opus 5.6 (~$26 en API)", "m2": "Mitad de precio API, ~30% menos cuota por token",
        "b1": ("Entrada ($27.2)", "Opus +0.9% · Sonnet +1.2%", "0.67x cuota / tok"),
        "b2": ("Escritura 1h ($25.7)", "Opus +0.5% · Sonnet +0.7%", "0.70–0.74x (~1.49x $/1%)"),
        "b3": ("Lectura (141M vs 177M)", "Opus +0.5% · Sonnet +0.5%", "~0.68x cuota / tok"),
    },
    "pt-BR": {
        "aria": "Pesos medidos do limite semanal do Claude Code por tipo de token e modelo",
        "t1": "Opus 5.6: peso medido vs. preço API", "m1": "Normalizado em entrada nova = 1.00x",
        "a1": ("Entrada e saída", "1.00x · ~4.6x", "Segue o 1:5 API (~$3 / 0.1%)"),
        "a2": ("Escrita cache 1h ($8/M)", "1.16x medido (não 2.0x)", "Perto da taxa 5m (~$5.2 / 0.1%)"),
        "a3": ("Leitura cache ($0.20/M)", "0.027x (não 0.05x)", "~45% a menos extra (~$5.6)"),
        "t2": "Sonnet 5.6 vs. Opus 5.6 (~$26 em API)", "m2": "Metade do preço API, ~30% menos cota por token",
        "b1": ("Entrada ($27.2)", "Opus +0.9% · Sonnet +1.2%", "0.67x cota / tok"),
        "b2": ("Escrita 1h ($25.7)", "Opus +0.5% · Sonnet +0.7%", "0.70–0.74x (~1.49x $/1%)"),
        "b3": ("Leitura (141M vs 177M)", "Opus +0.5% · Sonnet +0.5%", "~0.68x cota / tok"),
    },
}


COMPACT_MEMORY_ARCHITECTURE = {
    "en": {
        "aria": "How Claude Code and Codex compact a conversation, and recall on 156 questions from real conversations",
        "t1": "Claude Code /compact", "m1": "Median summary: ~16,000 characters",
        "a1": ("Earlier user turns", "Removed", "Not kept word for word"),
        "a2": ("One plaintext summary", "<summary>", "14,626 chars at 1st, 16,813 at 20th"),
        "a3": ("Long sessions", "Details compete for space", "Older decisions can drop out"),
        "t2": "Codex /compact (OpenAI)", "m2": "Verbatim budget: 64,000 tokens",
        "b1": ("Recent user turns", "Kept verbatim", "Newest first"),
        "b2": ("Replies and tool output", "encrypted_content", "Unreadable on your machine"),
        "b3": ("Past 64,000 tokens", "Oldest user turns go first", "Pasted logs use the same budget"),
        "t3": "Recall in real conversations", "m3": "156 questions, 3 to 51 days in",
        "c1": ("Summary only", "62%", "Early period: 22%"),
        "c2": ("+ curated notes", "75%", "Early period: 43%"),
        "c3": ("+ local transcript search", "89%", "Early period: 76%"),
    },
    "ko": {
        "aria": "Claude Code와 Codex의 대화 압축 방식과 실제 대화 156문항 정답률",
        "t1": "Claude Code /compact", "m1": "요약 길이 중앙값 약 16,000자",
        "a1": ("이전 사용자 메시지", "제거", "원문으로 남지 않음"),
        "a2": ("평문 요약 1개", "<summary>", "1회 14,626자, 20회 16,813자"),
        "a3": ("긴 세션", "한정된 분량에 함께 요약", "오래된 결정이 빠질 수 있음"),
        "t2": "Codex /compact (OpenAI)", "m2": "원문 보관 한도 64,000토큰",
        "b1": ("최근 사용자 메시지", "원문 유지", "최신 메시지부터 보관"),
        "b2": ("답변·도구 출력", "encrypted_content", "로컬에서 읽을 수 없음"),
        "b3": ("64,000토큰 초과", "오래된 메시지부터 제외", "복사한 로그도 한도에 포함"),
        "t3": "실제 대화 정답률", "m3": "156문항, 대화 시작 3~51일 후",
        "c1": ("요약만", "62%", "초반 내용 22%"),
        "c2": ("+ 정리한 메모", "75%", "초반 내용 43%"),
        "c3": ("+ 로컬 대화 검색", "89%", "초반 내용 76%"),
    },
    "ja": {
        "aria": "Claude CodeとCodexの会話圧縮の仕組みと、実際の会話156問の正答率",
        "t1": "Claude Code /compact", "m1": "要約の中央値 約16,000文字",
        "a1": ("以前のユーザー発言", "削除", "原文では残らない"),
        "a2": ("平文の要約1つ", "<summary>", "1回目 14,626文字、20回目 16,813文字"),
        "a3": ("長いセッション", "限られた分量に要約", "古い決定が抜けることがある"),
        "t2": "Codex /compact (OpenAI)", "m2": "原文の保持上限 64,000トークン",
        "b1": ("最近のユーザー発言", "原文のまま保持", "新しい順に保持"),
        "b2": ("回答とツール出力", "encrypted_content", "手元では読めない"),
        "b3": ("64,000トークン超過", "古い発言から除外", "貼り付けたログも上限に含む"),
        "t3": "実際の会話での正答率", "m3": "156問、開始から3〜51日後",
        "c1": ("要約のみ", "62%", "序盤の内容 22%"),
        "c2": ("+ 整理したメモ", "75%", "序盤の内容 43%"),
        "c3": ("+ ローカル会話検索", "89%", "序盤の内容 76%"),
    },
    "zh-Hans": {
        "aria": "Claude Code 与 Codex 的对话压缩方式，以及真实对话 156 题的正确率",
        "t1": "Claude Code /compact", "m1": "摘要长度中位数约 16,000 字符",
        "a1": ("较早的用户消息", "移除", "不保留原文"),
        "a2": ("一份明文摘要", "<summary>", "第 1 次 14,626，第 20 次 16,813 字符"),
        "a3": ("长会话", "细节共用有限篇幅", "较早的决定可能丢失"),
        "t2": "Codex /compact (OpenAI)", "m2": "原文保留上限 64,000 token",
        "b1": ("最近的用户消息", "保留原文", "从最新的开始"),
        "b2": ("回复与工具输出", "encrypted_content", "本地无法读取"),
        "b3": ("超过 64,000 token", "最早的消息先移除", "粘贴的日志也计入上限"),
        "t3": "真实对话正确率", "m3": "156 题，对话开始后 3 至 51 天",
        "c1": ("仅摘要", "62%", "早期内容 22%"),
        "c2": ("+ 整理的笔记", "75%", "早期内容 43%"),
        "c3": ("+ 本地对话搜索", "89%", "早期内容 76%"),
    },
    "zh-Hant": {
        "aria": "Claude Code 與 Codex 的對話壓縮方式，以及真實對話 156 題的正確率",
        "t1": "Claude Code /compact", "m1": "摘要長度中位數約 16,000 字元",
        "a1": ("較早的使用者訊息", "移除", "不保留原文"),
        "a2": ("一份純文字摘要", "<summary>", "第 1 次 14,626，第 20 次 16,813 字元"),
        "a3": ("長對話", "細節共用有限篇幅", "較早的決定可能遺失"),
        "t2": "Codex /compact (OpenAI)", "m2": "原文保留上限 64,000 token",
        "b1": ("最近的使用者訊息", "保留原文", "從最新的開始"),
        "b2": ("回覆與工具輸出", "encrypted_content", "本機無法讀取"),
        "b3": ("超過 64,000 token", "最早的訊息先移除", "貼上的記錄檔也計入上限"),
        "t3": "真實對話正確率", "m3": "156 題，對話開始後 3 至 51 天",
        "c1": ("僅摘要", "62%", "早期內容 22%"),
        "c2": ("+ 整理的筆記", "75%", "早期內容 43%"),
        "c3": ("+ 本機對話搜尋", "89%", "早期內容 76%"),
    },
    "de": {
        "aria": "Wie Claude Code und Codex Gespräche komprimieren, und Trefferquote bei 156 Fragen aus echten Gesprächen",
        "t1": "Claude Code /compact", "m1": "Median: ca. 16.000 Zeichen",
        "a1": ("Ältere Nutzernachrichten", "Entfernt", "Nicht im Wortlaut erhalten"),
        "a2": ("Eine Klartext-Zusammenfassung", "<summary>", "1.: 14.626, 20.: 16.813 Zeichen"),
        "a3": ("Lange Sitzungen", "Details teilen sich den Platz", "Alte Entscheidungen können fehlen"),
        "t2": "Codex /compact (OpenAI)", "m2": "Wortlaut-Budget: 64.000 Token",
        "b1": ("Neuere Nutzernachrichten", "Im Wortlaut erhalten", "Neueste zuerst"),
        "b2": ("Antworten und Tool-Ausgaben", "encrypted_content", "Lokal nicht lesbar"),
        "b3": ("Über 64.000 Token", "Älteste Nachrichten fallen weg", "Eingefügte Logs zählen mit"),
        "t3": "Trefferquote in echten Gesprächen", "m3": "156 Fragen, nach 3 bis 51 Tagen",
        "c1": ("Nur Zusammenfassung", "62%", "Frühe Phase: 22%"),
        "c2": ("+ gepflegte Notizen", "75%", "Frühe Phase: 43%"),
        "c3": ("+ lokale Verlaufssuche", "89%", "Frühe Phase: 76%"),
    },
    "fr": {
        "aria": "Comment Claude Code et Codex compactent une conversation, et taux de rappel sur 156 questions réelles",
        "t1": "Claude Code /compact", "m1": "Médiane : env. 16 000 caractères",
        "a1": ("Anciens messages utilisateur", "Supprimés", "Texte exact non conservé"),
        "a2": ("Un résumé en clair", "<summary>", "1er : 14 626, 20e : 16 813 caractères"),
        "a3": ("Longues sessions", "Les détails partagent la place", "D'anciennes décisions peuvent manquer"),
        "t2": "Codex /compact (OpenAI)", "m2": "Budget mot pour mot : 64 000 jetons",
        "b1": ("Messages récents", "Conservés mot pour mot", "Du plus récent au plus ancien"),
        "b2": ("Réponses et sorties d'outils", "encrypted_content", "Illisible en local"),
        "b3": ("Au-delà de 64 000 jetons", "Les plus anciens partent d'abord", "Les logs collés comptent aussi"),
        "t3": "Rappel en conversation réelle", "m3": "156 questions, après 3 à 51 jours",
        "c1": ("Résumé seul", "62%", "Début : 22%"),
        "c2": ("+ notes triées", "75%", "Début : 43%"),
        "c3": ("+ recherche locale", "89%", "Début : 76%"),
    },
    "es": {
        "aria": "Cómo compactan una conversación Claude Code y Codex, y aciertos en 156 preguntas reales",
        "t1": "Claude Code /compact", "m1": "Mediana: unos 16.000 caracteres",
        "a1": ("Mensajes anteriores", "Eliminados", "No se guarda el texto literal"),
        "a2": ("Un resumen en texto plano", "<summary>", "1.º: 14.626, 20.º: 16.813 caracteres"),
        "a3": ("Sesiones largas", "Los detalles comparten espacio", "Pueden faltar decisiones antiguas"),
        "t2": "Codex /compact (OpenAI)", "m2": "Límite literal: 64.000 tokens",
        "b1": ("Mensajes recientes", "Texto literal", "Primero los más nuevos"),
        "b2": ("Respuestas y herramientas", "encrypted_content", "No se puede leer en local"),
        "b3": ("Más de 64.000 tokens", "Salen antes los más antiguos", "Los logs pegados también cuentan"),
        "t3": "Aciertos en conversaciones reales", "m3": "156 preguntas, tras 3 a 51 días",
        "c1": ("Solo resumen", "62%", "Etapa inicial: 22%"),
        "c2": ("+ notas revisadas", "75%", "Etapa inicial: 43%"),
        "c3": ("+ búsqueda local", "89%", "Etapa inicial: 76%"),
    },
    "pt-BR": {
        "aria": "Como Claude Code e Codex compactam uma conversa, e acertos em 156 perguntas reais",
        "t1": "Claude Code /compact", "m1": "Mediana: cerca de 16.000 caracteres",
        "a1": ("Mensagens anteriores", "Removidas", "Texto literal não é mantido"),
        "a2": ("Um resumo em texto puro", "<summary>", "1º: 14.626, 20º: 16.813 caracteres"),
        "a3": ("Sessões longas", "Detalhes dividem o espaço", "Decisões antigas podem sumir"),
        "t2": "Codex /compact (OpenAI)", "m2": "Limite literal: 64.000 tokens",
        "b1": ("Mensagens recentes", "Texto literal", "Primeiro as mais novas"),
        "b2": ("Respostas e ferramentas", "encrypted_content", "Não dá para ler localmente"),
        "b3": ("Acima de 64.000 tokens", "As mais antigas saem primeiro", "Logs colados também contam"),
        "t3": "Acertos em conversas reais", "m3": "156 perguntas, após 3 a 51 dias",
        "c1": ("Só o resumo", "62%", "Fase inicial: 22%"),
        "c2": ("+ notas organizadas", "75%", "Fase inicial: 43%"),
        "c3": ("+ busca local", "89%", "Fase inicial: 76%"),
    },
}


def browser_auth_boundary_html(lang="en"):
    return two_track_matte_diagram_html(BROWSER_AUTH_BOUNDARY, lang, arrows=(True, False))


def lazy_profile_split_html(lang="en"):
    return two_track_matte_diagram_html(LAZY_PROFILE_SPLIT, lang, arrows=(True, True))


def claude_limit_weights_html(lang="en"):
    return two_track_matte_diagram_html(CLAUDE_LIMIT_WEIGHTS, lang, arrows=(False, False))


def compact_memory_architecture_html(lang="en"):
    return two_track_matte_diagram_html(COMPACT_MEMORY_ARCHITECTURE, lang, arrows=(True, True))


def protocol_layers_html(lang="en"):
    c = PROTOCOL_LAYERS.get(lang, PROTOCOL_LAYERS["en"])
    def node(cls, title, code, sub):
        return (
            f'<div class="mode-node {cls}">'
            f'<span class="mode-node-title">{html.escape(title)}</span>'
            f'<span class="mode-node-code">{html.escape(code)}</span>'
            f'<span class="mode-node-sub">{html.escape(sub)}</span>'
            f'</div>'
        )
    arrow = '<span class="mode-arrow" aria-hidden="true">→</span>'
    host_layer = (
        '<div class="mode-track direct">'
        f'<div class="mode-head"><span class="mode-title">{html.escape(c["d_title"])}</span>'
        f'<span class="mode-meta">{html.escape(c["d_meta"])}</span></div>'
        '<div class="mode-flow">'
        + node("model", c["d_n1_title"], c["d_n1_code"], c["d_n1_sub"])
        + arrow
        + node("step", c["d_n2_title"], c["d_n2_code"], c["d_n2_sub"])
        + arrow
        + node("light", c["d_n3_title"], c["d_n3_code"], c["d_n3_sub"])
        + '</div></div>'
    )
    tool_layer = (
        '<div class="mode-track codemode">'
        f'<div class="mode-head"><span class="mode-title">{html.escape(c["c_title"])}</span>'
        f'<span class="mode-meta">{html.escape(c["c_meta"])}</span></div>'
        '<div class="mode-flow">'
        + node("model", c["c_n1_title"], c["c_n1_code"], c["c_n1_sub"])
        + arrow
        + node("sandbox", c["c_n2_title"], c["c_n2_code"], c["c_n2_sub"])
        + arrow
        + node("light", c["c_n3_title"], c["c_n3_code"], c["c_n3_sub"])
        + '</div></div>'
    )
    return (
        f'<figure class="modes-diagram" role="img" aria-label="{html.escape(c["aria"], quote=True)}">'
        + host_layer + tool_layer + '</figure>'
    )


def media_html(alt, src, caption=""):
    dims = ""
    if src.startswith("/"):
        local = ROOT / src.lstrip("/")
        if local.is_file():
            try:
                from PIL import Image
                with Image.open(local) as im:
                    dims = f' width="{im.width}" height="{im.height}"'
            except Exception:
                pass
    cap = f"<figcaption>{html.escape(caption)}</figcaption>" if caption else ""
    return (
        f'<figure class="media"><div class="media-frame">'
        f'<img src="{html.escape(src, quote=True)}" alt="{html.escape(alt, quote=True)}"{dims} loading="lazy" decoding="async">'
        f'</div>{cap}</figure>'
    )


def table_html(rows, lang="en", localized_slugs=None, table_aria="Table"):
    """A | table |: the first row is the head and the second its |---| rule; a wide or prose table wraps."""
    head, rule, body = rows[0], rows[1], rows[2:]
    right = [cell.endswith(":") for cell in rule]

    is_prose = any(len(c) > 45 for r in body for c in r)
    wrap = " wrap" if len(head) >= 5 or is_prose else ""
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
            if lang_name == "diagram" and given.strip() == "4-layers":
                blocks.append(stack_4_layers_html(lang))
            elif lang_name == "diagram" and given.strip() == "tool-calling-modes":
                blocks.append(tool_calling_modes_html(lang))
            elif lang_name == "diagram" and given.strip() == "gws-mcp-tracks":
                blocks.append(gws_mcp_tracks_html(lang))
            elif lang_name == "diagram" and given.strip() == "protocol-layers":
                blocks.append(protocol_layers_html(lang))
            elif lang_name == "diagram" and given.strip() == "browser-auth-boundary":
                blocks.append(browser_auth_boundary_html(lang))
            elif lang_name == "diagram" and given.strip() == "lazy-profile-split":
                blocks.append(lazy_profile_split_html(lang))
            elif lang_name == "diagram" and given.strip() == "claude-limit-weights":
                blocks.append(claude_limit_weights_html(lang))
            elif lang_name == "diagram" and given.strip() == "compact-memory-architecture":
                blocks.append(compact_memory_architecture_html(lang))
            else:
                default_label = output_label if lang_name in ("", "text") else LANGUAGE_NAMES.get(lang_name, lang_name.capitalize())
                label = given.strip() or default_label
                blocks.append(f'<figure class="code"><figcaption><span>{html.escape(label)}</span>'
                              f'<button class="copy" type="button" {copy_attrs} hidden>{html.escape(copy_label)}</button></figcaption>'
                              f'<pre><code>{highlight(chr(10).join(code), lang_name)}</code></pre></figure>')
        elif re.match(r'^!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)\s*$', line):
            flush()
            m_img = re.match(r'^!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)\s*$', line)
            blocks.append(media_html(m_img.group(1), m_img.group(2), m_img.group(3) or ""))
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
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; connect-src 'self'; img-src 'self'; style-src 'self'; base-uri 'none'; form-action 'none'">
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
          <a class="btn btn-small btn-github bar-gh" href="https://github.com/zzunkie/yardlet"><svg class="gh-icon" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8Z"/></svg>GitHub</a>
          <a class="btn btn-small bar-get" href="https://dl.yardlet.app/site/arm64">{html.escape(ui["nav_download"])}</a>
          <a class="btn btn-small bar-source" href="https://github.com/zzunkie/yardlet"><svg class="gh-icon" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8Z"/></svg>GitHub</a>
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
    plain_words = len(re.findall(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]|[A-Za-z0-9_'-]+", p.get("_raw_body", "")))
    ld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "inLanguage": lang,
        "headline": p["title"],
        "description": p["description"],
        "datePublished": p["day"].isoformat(),
        "dateModified": p.get("updated") or p["day"].isoformat(),
        "wordCount": plain_words,
        "url": url,
        "image": image,
        "mainEntityOfPage": url,
        "author": {"@type": "Organization", "name": "Yardlet", "url": SITE + "/"},
        "publisher": {
            "@type": "Organization",
            "name": "Yardlet",
            "url": SITE + "/",
            "logo": {"@type": "ImageObject", "url": f"{SITE}/assets/icon-256.png"},
        },
    }
    if p.get("keywords"):
        ld["keywords"] = p["keywords"]
    og_loc = OG_LOCALE.get(lang, "en_US")
    og_alt_locales = "".join(
        f'<meta property="og:locale:alternate" content="{OG_LOCALE[c]}">\n'
        for c in available_codes if c != lang and c in OG_LOCALE
    )
    img_alt = html.escape(p["title"], quote=True)
    head = (
        f'<meta property="og:type" content="article">\n<meta property="og:site_name" content="Yardlet">\n'
        f'<meta property="og:locale" content="{og_loc}">\n{og_alt_locales}'
        f'<meta property="og:url" content="{url}">\n<meta property="og:title" content="{html.escape(p["title"], quote=True)}">\n'
        f'<meta property="og:description" content="{html.escape(p["description"], quote=True)}">\n'
        f'<meta property="og:image" content="{image}">\n<meta property="og:image:width" content="1200">\n'
        f'<meta property="og:image:height" content="630">\n<meta property="og:image:alt" content="{img_alt}">\n'
        f'<meta property="article:published_time" content="{p["day"].isoformat()}">\n'
        + (f'<meta property="article:modified_time" content="{p["updated"]}">\n' if p.get("updated") else "")
        + f'<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:title" content="{html.escape(p["title"], quote=True)}">\n'
        f'<meta name="twitter:description" content="{html.escape(p["description"], quote=True)}">\n'
        f'<meta name="twitter:image" content="{image}">\n<meta name="twitter:image:alt" content="{img_alt}">\n'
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
        f'<a class="btn btn-small btn-github" href="https://github.com/zzunkie/yardlet"><svg class="gh-icon" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8Z"/></svg>{html.escape(blog_ui["github_btn"])}</a></p></div>\n</div>\n'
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
