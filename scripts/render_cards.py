#!/usr/bin/env python3
"""Render mechanism cards from a structured cards.json spec into:
  1. Standalone HTML cards (学习卡片-HTML/)
  2. 1440px @2x Retina PNG cards via headless Chrome/Chromium (学习卡片-PNG/)
  3. Unified interactive Hub HTML with PNG/HTML/Grid modes, Part filters & search
  4. Optional multi-card topbar link sync into an accompanying HTML book reader (book/)

Usage:
  python3 render_cards.py <cards.json> --out <output_dir> [--book-dir <book_dir>] [--skip-png]
"""
import argparse, json, os, re, shutil, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CSS = SKILL_DIR / "assets" / "card-style.css"
CIRCLED = ["①", "②", "③", "④", "⑤", "⑥", "⑦", "⑧"]

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]


def strip_tags(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def find_chrome() -> str | None:
    for p in CHROME_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def lint_card_spec(card: dict, idx: int) -> list[str]:
    issues = []
    cid = card.get("id", f"card#{idx}")
    for req in ("id", "code", "chapter_label", "title", "thesis", "hero_lead", "core_label", "core_box", "steps", "golden_quote"):
        if not card.get(req):
            issues.append(f"[{cid}] Missing required field: {req}")

    # Collect HTML fragments for syntax checks
    fragments = [
        card.get("hero_lead", ""),
        card.get("core_box", ""),
        card.get("example_bar", ""),
        card.get("pitfalls", ""),
        card.get("golden_quote", ""),
    ] + [s.get("body", "") + " " + s.get("point", "") for s in card.get("steps", [])]

    joined = "\n".join(fragments)
    # 1. Invalid HTML tags inside <svg>
    for m in re.finditer(r"<svg[\s\S]*?</svg>", joined):
        bad = re.findall(r"<(strong|em|code|br|span|div|b|i)\b", m.group(0))
        if bad:
            issues.append(f"[{cid}] Invalid HTML tag(s) inside <svg>: {bad} (use <tspan font-weight='700'> instead)")
    # 2. Literal markdown backticks outside <code>/<pre>
    no_svg = re.sub(r"<svg[\s\S]*?</svg>", "", joined)
    backticks = re.findall(r"`[^`\n]{1,60}`", no_svg)
    if backticks:
        issues.append(f"[{cid}] Literal markdown backticks found: {backticks[:4]} (convert to <code>...</code>)")
    # 3. Control characters (e.g. accidental \b backspace from unescaped regex)
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", joined):
        issues.append(f"[{cid}] ASCII control char detected (check for unescaped \\b or \\f in regex strings)")
    # 4. Step count hygiene
    n_steps = len(card.get("steps", []))
    if n_steps < 2 or n_steps > 7:
        issues.append(f"[{cid}] Unusual step count ({n_steps}); aim for 4–6 steps per card")
    return issues


def default_hub_filename(book: dict, cards: list[dict]) -> str:
    title_cn = book.get("title_cn") or book["title"]
    has_book = any(c.get("book_href") for c in cards)
    fallback = f"《{title_cn}》学习卡片与阅读版.html" if has_book else f"《{title_cn}》学习卡片馆.html"
    return book.get("hub_filename") or fallback


def render_single_html(book: dict, cards: list[dict], idx: int) -> str:
    c = cards[idx]
    has_overview = cards[0].get("is_overview", False)
    total_mech = len(cards) - 1 if has_overview else len(cards)
    hub_filename = default_hub_filename(book, cards)

    prev_link = f'<a href="{cards[idx-1]["id"]}.html">← 上一张</a>' if idx > 0 else ""
    next_link = f'<a href="{cards[idx+1]["id"]}.html">下一张 →</a>' if idx + 1 < len(cards) else ""
    book_href = c.get("book_href")
    source_url = c.get("source_url")
    video_url = c.get("video_url")
    source_btns = []
    if source_url:
        src_btn_label = c.get("source_btn_label") or book.get("source_btn_label") or "📖 原课堂笔记"
        source_btns.append(f'<a href="{source_url}" target="_blank" rel="noopener">{src_btn_label} ↗</a>')
    elif book_href:
        if book_href.startswith(("http://", "https://")):
            source_btns.append(f'<a href="{book_href}" target="_blank" rel="noopener">📖 原课堂笔记 ↗</a>')
        else:
            source_btns.append(f'<a href="../book/{book_href}">📖 阅读原书对应章节</a>')
    if video_url:
        source_btns.append(f'<a href="{video_url}" target="_blank" rel="noopener">▶ 原视频 ↗</a>')
    book_btn = "\n      ".join(source_btns)

    steps_html = []
    for s_idx, step in enumerate(c["steps"]):
        strip_cls = f"strip-{(s_idx % 4) + 1}"
        cnum = CIRCLED[s_idx] if s_idx < len(CIRCLED) else str(s_idx + 1)
        p_label = step.get("point_label", f"要点 {s_idx + 1}")
        steps_html.append(f"""
      <section class="step-row">
        <div class="step-strip {strip_cls}">
          <div class="step-num">{cnum}</div>
          <div class="step-name">{step['name']}</div>
          <div class="step-sub">{step.get('sub', '')}</div>
        </div>
        <div class="step-body">
          {step['body']}
        </div>
        <aside class="step-point">
          <div class="point-label">{p_label}</div>
          <div class="point-text">{step['point']}</div>
        </aside>
      </section>""")

    pitfall_html = ""
    if c.get("pitfalls"):
        pf_title = c.get("pitfalls_label", "避坑清单｜")
        pitfall_html = f"""
    <div class="pitfall-box">
      <span class="pf-title">{pf_title}</span>{c['pitfalls']}
    </div>"""

    example_html = f'<p class="example-bar">{c["example_bar"]}</p>' if c.get("example_bar") else ""
    en_span = f'<span class="en-sub">{c["subtitle_en"]}</span>' if c.get("subtitle_en") else ""
    part_pill = f'<span class="part-pill">{c["part"]}</span>' if c.get("part") else ""

    eyebrow = book.get("eyebrow", f"{book['title']} · 机制卡")
    badge = book.get("badge_char", "卡")
    footer_left = book.get("footer_left", f"{book['title']} · 机制卡")
    author_short = book.get("author_short") or book.get("author") or ""
    src_prefix = f"{author_short}《{book['title']}》" if author_short else f"《{book['title']}》"
    src_loc = c.get("source_label", c["chapter_label"])

    if c.get("is_overview"):
        card_tag = f"总览卡 00/{total_mech:02d}"
    else:
        mech_idx = idx if has_overview else idx + 1
        card_tag = f"机制卡 {mech_idx:02d}/{total_mech:02d}（{c['code']}）"

    title_display = f"{c['chapter_label']}　{c['title']}"

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{c['chapter_label']} {c['title']} · {book['title']} 机制卡</title>
<link rel="stylesheet" href="card-style.css">
</head>
<body class="standalone">
  <nav class="standalone-nav">
    <div class="nav-group">
      <a href="../{hub_filename}">✦ 返回卡片总览馆</a>
      {book_btn}
    </div>
    <div class="nav-group">
      {prev_link}
      {next_link}
    </div>
  </nav>

  <main class="card-canvas" id="card-root">
    <header class="card-header">
      <div class="eyebrow-row">
        <span class="eyebrow">{eyebrow}</span>
        {part_pill}
      </div>
      <h1 class="chapter-title">{title_display}{en_span}</h1>
      <p class="chapter-thesis">{c['thesis']}</p>
    </header>

    <section class="hero-box">
      <div class="hero-lead">{c['hero_lead']}</div>
      <div class="hero-core">
        <div class="hero-core-label">{c['core_label']}</div>
        <div class="hero-core-box">{c['core_box']}</div>
      </div>
    </section>

    {example_html}

    <div class="steps">
      {''.join(steps_html)}
    </div>
    {pitfall_html}

    <p class="golden-quote">{c['golden_quote']}</p>

    <footer class="card-footer">
      <div class="footer-left">
        <span class="footer-badge">{badge}</span>
        <span>{footer_left}</span>
      </div>
      <div class="footer-right">{card_tag} ｜ 来源：{src_prefix}{src_loc}</div>
    </footer>
  </main>
</body>
</html>
"""


def build_hub(book: dict, cards: list[dict], out_root: Path):
    items = []
    parts_ordered = ["全部"]
    for idx, c in enumerate(cards):
        part = c.get("part", "")
        if part and part not in parts_ordered:
            parts_ordered.append(part)
        step_names = [s["name"] for s in c["steps"]]
        search_blob = " ".join([
            c["code"], c["chapter_label"], c["title"], c.get("subtitle_en", ""), part, c.get("source_label", ""),
            strip_tags(c["thesis"]), strip_tags(c["hero_lead"]), strip_tags(c["core_box"]),
            strip_tags(c.get("example_bar", "")), strip_tags(c.get("pitfalls", "")), strip_tags(c["golden_quote"]),
            " ".join(s["name"] + " " + s.get("sub", "") + " " + strip_tags(s["body"]) + " " + strip_tags(s["point"]) for s in c["steps"]),
        ])
        raw_book_href = c.get("book_href", "")
        source_url = c.get("source_url", "")
        if not source_url and raw_book_href.startswith(("http://", "https://")):
            source_url = raw_book_href
            raw_book_href = ""
        items.append({
            "idx": idx,
            "id": c["id"],
            "num": c["code"],
            "chCn": c["chapter_label"],
            "titleCn": c["title"],
            "titleEn": c.get("subtitle_en", ""),
            "part": part,
            "srcCh": c.get("source_label", c["chapter_label"]),
            "thesis": strip_tags(c["thesis"]),
            "steps": step_names,
            "htmlPath": f"学习卡片-HTML/{c['id']}.html",
            "pngPath": f"学习卡片-PNG/{c['png_name']}",
            "bookPath": f"book/{raw_book_href}" if raw_book_href else "",
            "sourceUrl": source_url,
            "videoUrl": c.get("video_url", ""),
            "search": search_blob.lower(),
        })

    data_json = json.dumps(items, ensure_ascii=False)
    parts_json = json.dumps(parts_ordered, ensure_ascii=False)
    n_total = len(cards)
    has_book = any(c.get("book_href") for c in cards)
    title_cn = book.get("title_cn") or book["title"]
    subtitle = book.get("subtitle") or f"{book['title']} · {book.get('author', '')}".strip(" ·")
    hub_page_title = f"《{title_cn}》{n_total} 张机制学习卡与阅读版" if has_book else f"《{title_cn}》机制学习卡馆（{n_total} 张）"
    grid_btn_label = f"全书 {n_total} 卡网格" if n_total >= 4 else "卡片总览网格"
    source_index_url = book.get("source_index_url", "")
    source_index_html = (
        f'<div class="brand-links"><a href="{source_index_url}" target="_blank" rel="noopener">🔗 原课堂笔记总目录 ↗</a></div>'
        if source_index_url else ""
    )
    source_btn_label = book.get("source_btn_label", "📖 原课堂笔记")

    hub_html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{hub_page_title}</title>
<style>
:root {{
  --bg: #faf6ec; --surface: #fffdf7; --surface-alt: #f3ede0;
  --ink: #292621; --ink-soft: #5c564c; --ink-muted: #8a8175;
  --accent: #b6533f; --accent-soft: #f6eae4; --border: #e3dcd0;
  --font-serif: "Songti SC", "STSong", "Noto Serif CJK SC", Georgia, serif;
  --font-sans: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif;
  --font-mono: "SF Mono", Menlo, monospace;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ height: 100%; background: var(--bg); color: var(--ink); font-family: var(--font-sans); }}
.app {{ display: grid; grid-template-columns: 300px 1fr; min-height: 100vh; }}
.sidebar {{ position: sticky; top: 0; height: 100vh; overflow-y: auto; background: var(--surface); border-right: 1px solid var(--border); padding: 16px 13px 28px; display: flex; flex-direction: column; gap: 9px; }}
.brand {{ padding: 4px 8px 11px; border-bottom: 1px solid var(--border); }}
.brand-eyebrow {{ font-size: 11px; letter-spacing: .14em; color: var(--ink-muted); }}
.brand-title {{ font-family: var(--font-serif); font-size: 19px; font-weight: 700; margin: 4px 0 3px; line-height: 1.25; }}
.brand-sub {{ font-size: 11.5px; color: var(--ink-muted); line-height: 1.4; }}
.brand-links {{ margin-top: 7px; }}
.brand-links a {{ display: inline-flex; align-items: center; gap: 4px; font-size: 11.5px; color: var(--accent); text-decoration: none; padding: 3px 8px; border-radius: 6px; background: var(--accent-soft); border: 1px solid rgba(182,83,63,.22); }}
.brand-links a:hover {{ background: var(--accent); color: #fff; }}
.search-wrap input {{ width: 100%; padding: 7.5px 10px; border-radius: 8px; border: 1px solid var(--border); background: var(--bg); color: var(--ink); font-size: 12.2px; outline: none; }}
.search-wrap input:focus {{ border-color: var(--accent); }}
.part-tabs {{ display: flex; flex-wrap: wrap; gap: 4.5px; }}
.part-tab {{ font-size: 10.8px; padding: 3px 7.5px; border-radius: 999px; border: 1px solid var(--border); background: var(--surface); color: var(--ink-soft); cursor: pointer; }}
.part-tab.active {{ background: var(--accent); color: #fff; border-color: var(--accent); }}
.nav-list {{ display: flex; flex-direction: column; gap: 2px; flex: 1; }}
.nav-btn {{ width: 100%; text-align: left; border: 1px solid transparent; background: transparent; padding: 6.5px 8px; border-radius: 7px; cursor: pointer; transition: all .12s; }}
.nav-btn:hover {{ background: var(--surface-alt); }}
.nav-btn.active {{ background: var(--accent-soft); border-color: rgba(182,83,63,.28); }}
.nav-top {{ display: flex; align-items: baseline; gap: 6px; }}
.nav-num {{ font-family: var(--font-mono); font-size: 10.8px; color: var(--ink-muted); width: 28px; flex-shrink: 0; }}
.nav-btn.active .nav-num {{ color: var(--accent); font-weight: 700; }}
.nav-title {{ font-family: var(--font-serif); font-size: 13.5px; font-weight: 600; color: var(--ink); }}
.nav-btn.active .nav-title {{ color: var(--accent); }}
.nav-sub {{ font-size: 10.6px; color: var(--ink-muted); margin-left: 34px; margin-top: 1px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.main {{ display: flex; flex-direction: column; min-width: 0; }}
.toolbar {{ position: sticky; top: 0; z-index: 20; background: rgba(250, 246, 236, .94); backdrop-filter: blur(8px); border-bottom: 1px solid var(--border); padding: 10px 22px; display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }}
.toolbar-left, .toolbar-right {{ display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }}
.mode-group {{ display: inline-flex; background: var(--surface-alt); border: 1px solid var(--border); border-radius: 8px; padding: 2px; }}
.mode-btn {{ border: none; background: transparent; padding: 5px 10px; border-radius: 6px; font-size: 12.2px; color: var(--ink-soft); cursor: pointer; }}
.mode-btn.active {{ background: var(--surface); color: var(--accent); font-weight: 600; box-shadow: 0 1px 3px rgba(0,0,0,.07); }}
.action-btn {{ display: inline-flex; align-items: center; gap: 5px; padding: 5.5px 10px; border-radius: 7px; border: 1px solid var(--border); background: var(--surface); color: var(--ink-soft); text-decoration: none; font-size: 12.2px; cursor: pointer; }}
.action-btn:hover {{ border-color: var(--accent); color: var(--accent); }}
.action-btn.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; }}
.action-btn.primary:hover {{ opacity: .92; color: #fff; }}
.stage {{ padding: 20px 22px 46px; display: flex; flex-direction: column; align-items: center; flex: 1; }}
.card-frame-wrap {{ width: 744px; max-width: 100%; background: var(--bg); border-radius: 8px; box-shadow: 0 10px 34px rgba(41, 38, 33, .11); overflow: hidden; border: 1px solid var(--border); }}
.png-view {{ width: 100%; display: block; height: auto; }}
.html-view {{ width: 100%; border: none; display: block; background: var(--bg); min-height: 1100px; }}
.grid-wrap {{ width: 100%; max-width: 1160px; display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 14px; }}
.grid-card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 15px 17px; cursor: pointer; transition: all .15s; display: flex; flex-direction: column; gap: 7px; }}
.grid-card:hover {{ border-color: var(--accent); transform: translateY(-2px); box-shadow: 0 8px 22px rgba(41,38,33,.08); }}
.gc-head {{ display: flex; justify-content: space-between; align-items: center; }}
.gc-num {{ font-family: var(--font-mono); font-size: 11px; font-weight: 700; color: var(--accent); background: var(--accent-soft); padding: 2px 8px; border-radius: 999px; }}
.gc-part {{ font-size: 10.8px; color: var(--ink-muted); }}
.gc-title {{ font-family: var(--font-serif); font-size: 18px; font-weight: 700; color: var(--ink); }}
.gc-en {{ font-size: 11px; color: var(--ink-muted); font-style: italic; font-family: Georgia, serif; margin-top: -4px; }}
.gc-thesis {{ font-size: 12.2px; line-height: 1.52; color: var(--ink-soft); }}
.gc-tags {{ display: flex; flex-wrap: wrap; gap: 4.5px; margin-top: auto; padding-top: 5px; }}
.gc-tag {{ font-size: 10.2px; padding: 2px 6.5px; border-radius: 5px; background: var(--surface-alt); color: var(--ink-soft); }}
.gc-links {{ display: flex; gap: 10px; padding-top: 6px; margin-top: 2px; border-top: 1px dashed var(--border); font-size: 11px; }}
.gc-links a {{ color: var(--accent); text-decoration: none; font-weight: 500; }}
.gc-links a:hover {{ text-decoration: underline; }}
.kbd-hint {{ font-size: 11.5px; color: var(--ink-muted); margin-top: 12px; }}
@media (max-width: 900px) {{ .app {{ grid-template-columns: 1fr; }} .sidebar {{ position: static; height: auto; border-right: none; border-bottom: 1px solid var(--border); }} }}
</style>
</head>
<body>
<div class="app">
  <aside class="sidebar">
    <div class="brand">
      <div class="brand-eyebrow">机制卡学习体系 · {n_total} 张</div>
      <div class="brand-title">{title_cn}</div>
      <div class="brand-sub">{subtitle}</div>
      {source_index_html}
    </div>
    <div class="search-wrap">
      <input id="searchInput" type="search" placeholder="搜索知识点、公式、案例..." oninput="renderSidebar(); if(viewMode==='grid') renderStage();">
    </div>
    <div class="part-tabs" id="partTabs"></div>
    <div class="nav-list" id="navList"></div>
  </aside>
  <main class="main">
    <div class="toolbar">
      <div class="toolbar-left">
        <div class="mode-group">
          <button class="mode-btn active" id="btnPng" onclick="setMode('png')">高清机制卡 (PNG)</button>
          <button class="mode-btn" id="btnHtml" onclick="setMode('html')">交互原卡 (HTML)</button>
          <button class="mode-btn" id="btnGrid" onclick="setMode('grid')">{grid_btn_label}</button>
        </div>
        <button class="action-btn" onclick="stepCard(-1)">← 上一张</button>
        <button class="action-btn" onclick="stepCard(1)">下一张 →</button>
      </div>
      <div class="toolbar-right">
        <a class="action-btn" id="openPngLink" target="_blank">↗ 原图打开</a>
        <a class="action-btn" id="watchVideoLink" target="_blank" rel="noopener" style="display:none">▶ 原视频 ↗</a>
        <a class="action-btn primary" id="readBookLink" style="display:none">📖 阅读原书</a>
      </div>
    </div>
    <div class="stage" id="stage"></div>
  </main>
</div>
<script>
const CARDS = {data_json};
const PARTS = {parts_json};
let activeIdx = 0, activePart = "全部", viewMode = "png";
function getFiltered() {{
  const q = (document.getElementById("searchInput").value || "").trim().toLowerCase();
  return CARDS.filter(c => (activePart === "全部" || c.part === activePart) && (!q || c.search.includes(q)));
}}
function renderPartTabs() {{
  const el = document.getElementById("partTabs");
  if (PARTS.length <= 2) {{ el.style.display = "none"; return; }}
  el.innerHTML = PARTS.map(p => `<button class="part-tab ${{activePart===p?'active':''}}" onclick="setPart('${{p.replace(/'/g,"\\\\'")}}')">${{p}}</button>`).join("");
}}
function setPart(p) {{ activePart = p; renderPartTabs(); renderSidebar(); if (viewMode === "grid") renderStage(); }}
function renderSidebar() {{
  const list = getFiltered();
  const el = document.getElementById("navList");
  if (!list.length) {{ el.innerHTML = `<div style="padding:18px 8px;font-size:12px;color:var(--ink-muted)">没有匹配该关键词的卡片</div>`; return; }}
  el.innerHTML = list.map(c => `<button class="nav-btn ${{c.idx===activeIdx && viewMode!=='grid'?'active':''}}" onclick="selectCard(${{c.idx}})"><div class="nav-top"><span class="nav-num">${{c.num}}</span><span class="nav-title">${{c.titleCn}}</span></div><div class="nav-sub">${{c.titleEn || c.chCn}}</div></button>`).join("");
}}
function selectCard(idx) {{ activeIdx = idx; if (viewMode === "grid") viewMode = "png"; updateModeBtns(); renderSidebar(); renderStage(); window.scrollTo({{ top: 0, behavior: "smooth" }}); }}
function stepCard(d) {{ selectCard(Math.max(0, Math.min(CARDS.length - 1, activeIdx + d))); }}
function setMode(m) {{ viewMode = m; updateModeBtns(); renderSidebar(); renderStage(); }}
function updateModeBtns() {{
  document.getElementById("btnPng").classList.toggle("active", viewMode === "png");
  document.getElementById("btnHtml").classList.toggle("active", viewMode === "html");
  document.getElementById("btnGrid").classList.toggle("active", viewMode === "grid");
}}
function renderStage() {{
  const c = CARDS[activeIdx];
  document.getElementById("openPngLink").href = c.pngPath;
  const bl = document.getElementById("readBookLink");
  if (c.sourceUrl) {{
    bl.style.display = "inline-flex";
    bl.href = c.sourceUrl;
    bl.target = "_blank";
    bl.rel = "noopener";
    bl.textContent = `{source_btn_label} ↗`;
  }} else if (c.bookPath) {{
    bl.style.display = "inline-flex";
    bl.href = c.bookPath;
    bl.removeAttribute("target");
    bl.removeAttribute("rel");
    bl.textContent = `📖 阅读原书 (${{c.srcCh}})`;
  }} else {{
    bl.style.display = "none";
  }}
  const vl = document.getElementById("watchVideoLink");
  if (c.videoUrl) {{
    vl.style.display = "inline-flex";
    vl.href = c.videoUrl;
  }} else {{
    vl.style.display = "none";
  }}
  const stage = document.getElementById("stage");
  if (viewMode === "grid") {{
    stage.innerHTML = `<div class="grid-wrap">` + getFiltered().map(item => `
      <div class="grid-card" onclick="selectCard(${{item.idx}})">
        <div class="gc-head"><span class="gc-num">${{item.num}}</span><span class="gc-part">${{item.part}}</span></div>
        <div class="gc-title">${{item.titleCn}}</div>
        ${{item.titleEn ? `<div class="gc-en">${{item.titleEn}}</div>` : ""}}
        <div class="gc-thesis">${{item.thesis}}</div>
        <div class="gc-tags">${{item.steps.map(s => `<span class="gc-tag">${{s}}</span>`).join("")}}</div>
        ${{(item.sourceUrl || item.videoUrl) ? `<div class="gc-links">${{item.sourceUrl ? `<a href="${{item.sourceUrl}}" target="_blank" rel="noopener" onclick="event.stopPropagation()">📖 原课堂笔记 ↗</a>` : ""}}${{item.videoUrl ? `<a href="${{item.videoUrl}}" target="_blank" rel="noopener" onclick="event.stopPropagation()">▶ 原视频 ↗</a>` : ""}}</div>` : ""}}
      </div>`).join("") + `</div>`;
    return;
  }}
  stage.innerHTML = viewMode === "png"
    ? `<div class="card-frame-wrap"><img class="png-view" src="${{c.pngPath}}" alt="${{c.titleCn}}"></div><div class="kbd-hint">键盘 ← / → 切换卡片 · 左侧支持全文实时搜索</div>`
    : `<div class="card-frame-wrap"><iframe class="html-view" id="cardIframe" src="${{c.htmlPath}}" onload="resizeCardFrame(this)"></iframe></div><div class="kbd-hint">交互原卡模式：可直接选中复制文本、公式与模板</div>`;
}}
function resizeCardFrame(iframe) {{
  try {{
    const doc = iframe.contentDocument || iframe.contentWindow.document;
    doc.body.classList.remove("standalone"); doc.body.classList.add("render-mode");
    const root = doc.getElementById("card-root");
    if (root) iframe.style.height = (root.scrollHeight + 16) + "px";
  }} catch (e) {{ iframe.style.height = "1500px"; }}
}}
document.addEventListener("keydown", e => {{ if (document.activeElement.tagName === "INPUT") return; if (e.key === "ArrowLeft") stepCard(-1); if (e.key === "ArrowRight") stepCard(1); }});
renderPartTabs(); renderSidebar(); renderStage();
</script>
</body>
</html>
"""
    hub_filename = default_hub_filename(book, cards)
    hub_path = out_root / hub_filename
    hub_path.write_text(hub_html, encoding="utf-8")
    return hub_path


def sync_book_links(cards: list[dict], book_dir: Path):
    from bs4 import BeautifulSoup
    by_book = {}
    for c in cards:
        if c.get("book_href"):
            by_book.setdefault(c["book_href"], []).append(c)
    updated = 0
    for bh, clist in by_book.items():
        p = book_dir / bh
        if not p.exists():
            continue
        soup = BeautifulSoup(p.read_text(encoding="utf-8"), "html.parser")
        topbar = soup.find("div", class_="topbar")
        if not topbar:
            continue
        for old in topbar.find_all(["a", "div"], class_=["card-cta", "card-cta-group"]):
            old.decompose()
        grp = soup.new_tag("div", attrs={"class": "card-cta-group", "style": "display:flex;gap:8px;flex-wrap:wrap;"})
        for c in clist:
            a = soup.new_tag("a", href=f"../学习卡片-HTML/{c['id']}.html", attrs={"class": "card-cta"})
            a.string = f"◈ 机制卡 {c['code']} · {c['title']}"
            grp.append(a)
        topbar.insert(0, grp)
        p.write_text(str(soup), encoding="utf-8")
        updated += 1
    if updated:
        print(f"Synced multi-card links into {updated} HTML book chapters.")


def main():
    ap = argparse.ArgumentParser(description="Render cards.json to HTML cards, 1440px PNGs, and interactive Hub.")
    ap.add_argument("cards_json", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--book-dir", type=Path, default=None)
    ap.add_argument("--skip-png", action="store_true")
    ap.add_argument("--keep-stale", action="store_true", help="Keep previous HTML/PNG files not listed in current cards.json")
    args = ap.parse_args()

    payload = json.loads(args.cards_json.read_text(encoding="utf-8"))
    book = payload["book"]
    cards = payload["cards"]

    # 1. Pre-render lint
    all_issues = []
    for idx, c in enumerate(cards):
        if "png_name" not in c:
            c["png_name"] = f"{c['code']}-{c['title']}.png"
        all_issues.extend(lint_card_spec(c, idx))
    if all_issues:
        print("LINT FAILED — fix before rendering:", file=sys.stderr)
        for iss in all_issues:
            print("  -", iss, file=sys.stderr)
        sys.exit(1)

    html_dir = args.out / "学习卡片-HTML"
    png_dir = args.out / "学习卡片-PNG"
    html_dir.mkdir(parents=True, exist_ok=True)
    png_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(DEFAULT_CSS, html_dir / "card-style.css")

    # Prune stale HTML/PNG files from earlier splits/renames unless --keep-stale is set
    if not args.keep_stale:
        expected_htmls = {f"{c['id']}.html" for c in cards}
        expected_pngs = {c["png_name"] for c in cards}
        pruned = 0
        for old_h in html_dir.glob("*.html"):
            if old_h.name not in expected_htmls:
                old_h.unlink()
                pruned += 1
        for old_p in png_dir.glob("*.png"):
            if old_p.name not in expected_pngs:
                old_p.unlink()
                pruned += 1
        if pruned:
            print(f"Pruned {pruned} stale card file(s) from previous render.")

    # 2. Write standalone HTML cards
    for idx, c in enumerate(cards):
        html_str = render_single_html(book, cards, idx)
        (html_dir / f"{c['id']}.html").write_text(html_str, encoding="utf-8")
    print(f"Wrote {len(cards)} HTML cards -> {html_dir}")

    # 3. Render 1440px PNGs + layout telemetry
    telemetry = []
    if not args.skip_png:
        try:
            from PIL import Image as _PILImage
        except ImportError:
            _PILImage = None
        chrome_path = find_chrome()
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=chrome_path) if chrome_path else p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 720, "height": 1200}, device_scale_factor=2)
            page = ctx.new_page()
            for c in cards:
                page.goto((html_dir / f"{c['id']}.html").as_uri(), wait_until="networkidle")
                page.evaluate("() => { document.body.classList.remove('standalone'); document.body.classList.add('render-mode'); }")
                page.evaluate("() => document.fonts.ready")
                root = page.locator("#card-root")
                box = root.bounding_box()
                # Check footer single-line height & overflow
                footer_h = page.evaluate("() => document.querySelector('.card-footer').getBoundingClientRect().height")
                h_overflow = page.evaluate("() => document.documentElement.scrollWidth > 720")
                out_png = png_dir / c["png_name"]
                root.screenshot(path=str(out_png), type="png")
                if _PILImage is not None:
                    w_px, h_px = _PILImage.open(out_png).size
                else:
                    w_px, h_px = int(round(box["width"] * 2)), int(round(box["height"] * 2))
                flags = []
                if h_px > 4300:
                    flags.append("TALL(>4300px: consider splitting)")
                if h_px < 1900:
                    flags.append("SHORT(<1900px: thin content)")
                if footer_h > 42:
                    flags.append(f"FOOTER_WRAP({footer_h:.0f}px)")
                if h_overflow:
                    flags.append("H_OVERFLOW")
                flag_str = "  ⚠ " + ", ".join(flags) if flags else "  ✓"
                print(f"Rendered {c['png_name']}: {w_px}x{h_px} px{flag_str}")
                telemetry.append({"id": c["id"], "png": c["png_name"], "width": w_px, "height": h_px, "footer_h": round(footer_h, 1), "h_overflow": h_overflow, "flags": flags})
            browser.close()

    # 4. Build unified Hub
    hub_path = build_hub(book, cards, args.out)
    print(f"Wrote interactive Hub -> {hub_path}")

    # 5. Optional book reader sync
    if args.book_dir and args.book_dir.exists():
        sync_book_links(cards, args.book_dir)

    # 6. Write render report JSON
    (args.out / ".render_report.json").write_text(json.dumps({"book": book, "cards": telemetry}, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
