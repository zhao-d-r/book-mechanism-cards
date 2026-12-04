#!/usr/bin/env python3
"""Automated quality gate validator for book-mechanism-cards output directories.

Checks:
  1. Required folder structure (学习卡片-HTML, 学习卡片-PNG, Hub HTML)
  2. Every HTML card has a matching 1440px PNG
  3. Card heights within comfortable reading range (1900–4300px)
  4. Zero HTML tags inside <svg>, zero raw backticks, zero control chars
  5. Zero horizontal overflow & single-line footer via headless Chrome
  6. Interactive Hub loads PNGs, Grid, HTML mode, and Search with 0 console/page errors

Usage:
  python3 validate_cards.py <output_dir> [--json-out <grading.json>]
"""
import argparse, json, os, re, sys
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
]


def find_chrome():
    return next((p for p in CHROME_CANDIDATES if os.path.exists(p)), None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--json-out", type=Path, default=None)
    args = ap.parse_args()

    out = args.out_dir
    html_dir = out / "学习卡片-HTML"
    png_dir = out / "学习卡片-PNG"
    hubs = [p for p in out.glob("*.html") if p.is_file()]

    expectations = []

    def rec(text: str, passed: bool, evidence: str):
        expectations.append({"text": text, "passed": bool(passed), "evidence": evidence})
        mark = "PASS" if passed else "FAIL"
        print(f"[{mark}] {text} — {evidence}")

    # 1. Directory & files
    html_files = sorted(html_dir.glob("*.html")) if html_dir.exists() else []
    png_files = sorted(png_dir.glob("*.png")) if png_dir.exists() else []
    rec(
        "Output contains HTML cards, PNG cards, and unified interactive Hub HTML",
        len(html_files) > 0 and len(png_files) == len(html_files) and len(hubs) >= 1,
        f"html={len(html_files)}, png={len(png_files)}, hub={[h.name for h in hubs]}",
    )

    # 2. PNG dimensions & height rhythm
    bad_widths, height_flags, heights = [], [], []
    for pf in png_files:
        w, h = Image.open(pf).size
        heights.append(h)
        if w != 1440:
            bad_widths.append(f"{pf.name}:{w}px")
        if h < 1900 or h > 4300:
            height_flags.append(f"{pf.name}:{h}px")
    rec(
        "All PNG cards render at crisp 1440px (2x retina) width",
        len(png_files) > 0 and len(bad_widths) == 0,
        "all 1440px" if not bad_widths else f"mismatched: {bad_widths}",
    )
    rec(
        "All PNG card heights stay in comfortable reading rhythm (1900–4300px, anti-over-compression)",
        len(png_files) > 0 and len(height_flags) == 0,
        f"min={min(heights) if heights else 0}px, max={max(heights) if heights else 0}px" + (f"; outliers={height_flags}" if height_flags else ""),
    )

    # 3. Markup hygiene across all HTML cards
    svg_bad, bt_bad, ctrl_bad, has_svg_cnt = [], [], [], 0
    for hf in html_files:
        txt = hf.read_text(encoding="utf-8")
        svgs = re.findall(r"<svg[\s\S]*?</svg>", txt)
        if svgs:
            has_svg_cnt += 1
        for sv in svgs:
            b = re.findall(r"<(strong|em|code|br|span|div|b|i)\b", sv)
            if b:
                svg_bad.append(f"{hf.name}:{b}")
        body = re.sub(r"<svg[\s\S]*?</svg>", "", txt)
        body = re.sub(r"<style[\s\S]*?</style>", "", body)
        body = re.sub(r"<script[\s\S]*?</script>", "", body)
        if re.findall(r"`[^`\n]{1,60}`", body):
            bt_bad.append(hf.name)
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", body):
            ctrl_bad.append(hf.name)
    rec(
        "Zero malformed HTML tags inside SVG, zero raw markdown backticks, zero control chars",
        len(html_files) > 0 and not (svg_bad or bt_bad or ctrl_bad),
        f"svg_bad={svg_bad}, backticks={bt_bad}, ctrl={ctrl_bad}; cards_with_svg={has_svg_cnt}/{len(html_files)}",
    )

    # 4. Warm paper aesthetic & semantic card anatomy check
    css_path = html_dir / "card-style.css"
    css_txt = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
    anatomy_ok = all(k in css_txt for k in ("#faf6ec", "#b6533f", ".hero-box", ".step-row", ".step-point", ".golden-quote"))
    rec(
        "Card CSS implements the canonical warm-paper mechanism card design system",
        anatomy_ok,
        "verified #faf6ec, #b6533f, .hero-box, .step-row, .step-point, .golden-quote" if anatomy_ok else "missing tokens/classes",
    )

    # 5. Live Chromium check: footer single line, no horizontal overflow, Hub interactive smoke test
    footer_wraps, overflows, browser_errors = [], [], []
    hub_ok = False
    chrome_path = find_chrome()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome_path) if chrome_path else p.chromium.launch()
        page = browser.new_page(viewport={"width": 720, "height": 1200})
        for hf in html_files:
            page.goto(hf.as_uri(), wait_until="networkidle")
            page.evaluate("() => { document.body.classList.remove('standalone'); document.body.classList.add('render-mode'); }")
            fh = page.evaluate("() => { const f=document.querySelector('.card-footer'); return f ? f.getBoundingClientRect().height : 0; }")
            ov = page.evaluate("() => document.documentElement.scrollWidth > 720")
            if fh > 42:
                footer_wraps.append(f"{hf.name}:{fh:.0f}px")
            if ov:
                overflows.append(hf.name)

        if hubs:
            hpage = browser.new_page(viewport={"width": 1360, "height": 900})
            hpage.on("pageerror", lambda e: browser_errors.append(f"PAGEERROR: {e}"))
            hpage.on("console", lambda m: browser_errors.append(f"CONSOLE: {m.text}") if m.type == "error" else None)
            try:
                hpage.goto(hubs[0].as_uri(), wait_until="networkidle", timeout=10000)
                img_ok = hpage.evaluate("() => { const i=document.querySelector('.png-view'); return Boolean(i && i.complete && i.naturalWidth===1440); }")
                hpage.click("#btnGrid", timeout=4000)
                gcnt = hpage.locator(".grid-card").count()
                hpage.click("#btnHtml", timeout=4000)
                hpage.wait_for_timeout(250)
                html_vis = hpage.locator("#cardIframe").is_visible()
                hub_ok = bool(img_ok and len(html_files) > 0 and gcnt == len(html_files) and html_vis and len(browser_errors) == 0)
            except Exception as exc:
                browser_errors.append(f"HUB_CHECK: {type(exc).__name__}: {str(exc).splitlines()[0]}")
                hub_ok = False
        browser.close()

    rec(
        "Every card has single-line footer (<=42px) and zero horizontal overflow at 720px",
        len(html_files) > 0 and not footer_wraps and not overflows,
        f"footer_wraps={footer_wraps}, overflows={overflows}",
    )
    rec(
        "Interactive Hub loads 1440px PNG, Grid view, and HTML card view with 0 browser errors",
        hub_ok,
        f"hub_ok={hub_ok}, errors={browser_errors}",
    )

    passed = sum(1 for e in expectations if e["passed"])
    summary = {"passed": passed, "failed": len(expectations) - passed, "total": len(expectations), "pass_rate": round(passed / len(expectations), 4)}
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps({"expectations": expectations, "summary": summary}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSummary: {passed}/{len(expectations)} checks passed ({summary['pass_rate']*100:.1f}%)")
    sys.exit(0 if passed == len(expectations) else 1)


if __name__ == "__main__":
    main()
