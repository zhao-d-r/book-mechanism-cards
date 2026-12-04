#!/usr/bin/env python3
"""Convert an EPUB into a warm-editorial local HTML book reader companion (book/).

Usage:
  python3 build_book_html.py <epub_path> --out <book_dir> --hub-name <hub_filename>
"""
import argparse, html as html_mod, os, re, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from bs4 import BeautifulSoup

READER_CSS = """/* Warm editorial book reader companion for book-mechanism-cards */
:root {
  --bg: #faf6ec; --surface: #fffdf7; --surface-alt: #f3ede0;
  --ink: #292621; --ink-soft: #5c564c; --ink-muted: #8a8175;
  --accent: #b6533f; --accent-soft: #f6eae4; --border: #e3dcd0; --code-bg: #f4efe4;
  --font-serif: "Songti SC", "STSong", "Noto Serif CJK SC", Georgia, serif;
  --font-sans: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif;
  --font-mono: "SF Mono", Menlo, Monaco, Consolas, monospace;
  --content-size: 16.5px;
}
[data-theme="dark"] {
  --bg: #1c1a17; --surface: #25221d; --surface-alt: #2e2a24;
  --ink: #ebe5d9; --ink-soft: #bfb7a8; --ink-muted: #8f8778;
  --accent: #df7b65; --accent-soft: #3a2621; --border: #3a352d; --code-bg: #2c2822;
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: var(--bg); color: var(--ink); font-family: var(--font-sans); line-height: 1.75; }
.layout { display: grid; grid-template-columns: 272px 1fr; min-height: 100vh; }
.sidebar { position: sticky; top: 0; height: 100vh; overflow-y: auto; background: var(--surface); border-right: 1px solid var(--border); padding: 20px 16px 32px; }
.brand { padding: 4px 8px 16px; border-bottom: 1px solid var(--border); margin-bottom: 14px; }
.brand-eyebrow { font-size: 11px; letter-spacing: .16em; color: var(--ink-muted); }
.brand-title { font-family: var(--font-serif); font-size: 19px; font-weight: 700; margin: 4px 0 2px; line-height: 1.3; }
.brand-sub { font-size: 12px; color: var(--ink-muted); }
.hub-link { display: flex; align-items: center; justify-content: center; gap: 6px; margin: 12px 0 14px; padding: 9px 12px; border-radius: 8px; background: var(--accent); color: #fff; text-decoration: none; font-size: 13px; font-weight: 600; }
.nav-item { display: block; padding: 7px 10px; border-radius: 7px; text-decoration: none; color: var(--ink-soft); font-size: 13px; line-height: 1.4; margin-bottom: 2px; }
.nav-item:hover { background: var(--surface-alt); color: var(--ink); }
.nav-item.active { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
.main { padding: 28px 40px 80px; max-width: 900px; width: 100%; margin: 0 auto; }
.topbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; padding-bottom: 16px; border-bottom: 1px solid var(--border); margin-bottom: 24px; }
.card-cta { display: inline-flex; align-items: center; gap: 6px; padding: 7px 13px; border-radius: 8px; background: var(--accent-soft); border: 1px solid rgba(182,83,63,.35); color: var(--accent); text-decoration: none; font-size: 13px; font-weight: 600; }
.card-cta:hover { background: var(--accent); color: #fff; }
.controls { display: flex; gap: 6px; }
.btn { padding: 6px 11px; border-radius: 7px; border: 1px solid var(--border); background: var(--surface); color: var(--ink-soft); cursor: pointer; font-size: 12.5px; }
.article { font-size: var(--content-size); font-family: Georgia, "Songti SC", serif; color: var(--ink); }
.article h1 { font-family: var(--font-serif); font-size: 2em; line-height: 1.25; margin: 0.2em 0 0.7em; }
.article h2 { font-family: var(--font-sans); font-size: 1.35em; margin: 1.8em 0 0.6em; padding-bottom: 6px; border-bottom: 1px solid var(--border); }
.article h3 { font-family: var(--font-sans); font-size: 1.12em; margin: 1.4em 0 0.45em; color: var(--accent); }
.article p { margin: 0.85em 0; }
.article pre { background: var(--code-bg); border: 1px solid var(--border); border-radius: 8px; padding: 14px 16px; overflow-x: auto; font-family: var(--font-mono); font-size: 0.82em; line-height: 1.55; }
.article code { font-family: var(--font-mono); font-size: 0.86em; background: var(--code-bg); padding: 1px 5px; border-radius: 4px; }
.article pre code { background: none; padding: 0; }
.article aside, .article div.sidebar { background: var(--surface); border-left: 3.5px solid var(--accent); border: 1px solid var(--border); border-left-width: 3.5px; border-radius: 0 8px 8px 0; padding: 14px 18px; margin: 1.3em 0; font-size: 0.94em; }
.article table { width: 100%; border-collapse: collapse; margin: 1.3em 0; font-family: var(--font-sans); font-size: 0.88em; background: var(--surface); }
.article th, .article td { border: 1px solid var(--border); padding: 8px 11px; text-align: left; vertical-align: top; }
.article th { background: var(--surface-alt); font-weight: 600; }
.article figure { margin: 1.6em 0; text-align: center; background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
.article figure img { max-width: 100%; height: auto; border-radius: 4px; background: #fff; padding: 6px; }
.article figcaption { font-family: var(--font-sans); font-size: 0.84em; color: var(--ink-muted); margin-top: 10px; }
.pager { display: flex; justify-content: space-between; gap: 16px; margin-top: 48px; padding-top: 20px; border-top: 1px solid var(--border); }
.pager a { display: block; padding: 12px 16px; border: 1px solid var(--border); border-radius: 9px; background: var(--surface); text-decoration: none; color: var(--ink); font-size: 14px; }
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("epub_path", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--hub-name", default="学习卡片与阅读版.html")
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    assets_dir = args.out / "assets"
    assets_dir.mkdir(exist_ok=True)
    (args.out / "reader.css").write_text(READER_CSS, encoding="utf-8")

    with zipfile.ZipFile(args.epub_path, "r") as z:
        names = z.namelist()
        title, author = args.epub_path.stem, ""
        opf_name = next((n for n in names if n.endswith(".opf")), None)
        spine = []
        if opf_name:
            opf_dir = os.path.dirname(opf_name)
            root = ET.fromstring(z.read(opf_name))
            ns = {"dc": "http://purl.org/dc/elements/1.1/"}
            t_el, a_el = root.find(".//dc:title", ns), root.find(".//dc:creator", ns)
            if t_el is not None and t_el.text: title = t_el.text.strip()
            if a_el is not None and a_el.text: author = a_el.text.strip()
            manifest = {i.attrib.get("id", ""): i.attrib.get("href", "") for i in root.findall(".//{*}item")}
            for ref in root.findall(".//{*}itemref"):
                href = manifest.get(ref.attrib.get("idref", ""), "")
                full = os.path.normpath(os.path.join(opf_dir, href)).replace("\\", "/")
                if full in names: spine.append(full)
        for n in names:
            if n.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif")):
                (assets_dir / os.path.basename(n)).write_bytes(z.read(n))

        skip_re = re.compile(r"(cover|titlepage|copyright|colophon|dedication|toc|nav|index|ix\d|biblio|part\d)", re.I)
        pages = []
        for sf in spine:
            raw = z.read(sf).decode("utf-8", errors="replace")
            soup = BeautifulSoup(raw, "html.parser")
            content = soup.find(id="sbo-rt-content") or soup.body
            if not content: continue
            txt_len = len(content.get_text(" ", strip=True))
            slug = Path(os.path.basename(sf)).stem
            if txt_len < 400 and skip_re.search(slug): continue
            h1 = content.find(["h1", "h2"])
            heading = " ".join(h1.get_text(" ", strip=True).split())[:60] if h1 else slug
            for a in content.find_all("a", attrs={"data-type": "indexterm"}): a.decompose()
            for img in content.find_all("img", src=True): img["src"] = "assets/" + os.path.basename(img["src"])
            pages.append((slug, heading, content.decode_contents()))

        for idx, (slug, heading, body_html) in enumerate(pages):
            nav = "\n".join(
                f'<a class="nav-item {"active" if s==slug else ""}" href="{s}.html">{html_mod.escape(h)}</a>'
                for s, h, _ in pages
            )
            prev_a = f'<a href="{pages[idx-1][0]}.html">← {html_mod.escape(pages[idx-1][1])}</a>' if idx > 0 else "<span></span>"
            next_a = f'<a href="{pages[idx+1][0]}.html">{html_mod.escape(pages[idx+1][1])} →</a>' if idx + 1 < len(pages) else ""
            html_out = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html_mod.escape(heading)} · {html_mod.escape(title)}</title><link rel="stylesheet" href="reader.css"></head>
<body><div class="layout">
  <aside class="sidebar">
    <div class="brand"><div class="brand-eyebrow">原书网页阅读版</div><div class="brand-title">{html_mod.escape(title)}</div><div class="brand-sub">{html_mod.escape(author)}</div></div>
    <a class="hub-link" href="../{args.hub_name}">✦ 返回学习卡片总览馆</a>
    <nav>{nav}</nav>
  </aside>
  <main class="main">
    <div class="topbar"><div class="controls"><button class="btn" onclick="adj(-1)">A-</button><button class="btn" onclick="adj(1)">A+</button><button class="btn" onclick="tog()">明/暗</button></div></div>
    <article class="article">{body_html}</article>
    <div class="pager">{prev_a}{next_a}</div>
  </main>
</div>
<script>
const t=localStorage.getItem('bmc.t')||'light';document.documentElement.setAttribute('data-theme',t);
function tog(){{const n=document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark';document.documentElement.setAttribute('data-theme',n);localStorage.setItem('bmc.t',n);}}
function adj(d){{const c=parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--content-size'))||16.5;document.documentElement.style.setProperty('--content-size',Math.min(22,Math.max(13.5,c+d))+'px');}}
</script></body></html>"""
            (args.out / f"{slug}.html").write_text(html_out, encoding="utf-8")
        if pages:
            (args.out / "index.html").write_text(f'<meta http-equiv="refresh" content="0;url={pages[0][0]}.html">', encoding="utf-8")
        print(f"Built {len(pages)} HTML reader chapters -> {args.out}")


if __name__ == "__main__":
    main()
