#!/usr/bin/env python3
"""Universal book unpacker & chapter density auditor for book-mechanism-cards.

Supports:
  - .epub files (extracts clean chapter markdown, images, OPF metadata, and density table)
  - .html / .xhtml files or directories of HTML chapters
  - .md / .txt files or directories of Markdown chapters
  - .pdf files (uses pypdf or pymupdf if installed)

Usage:
  python3 unpack_book.py <input_path> --out <scratch_dir> [--assets-out <dir>]
"""
import argparse, json, os, re, shutil, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from bs4 import BeautifulSoup


def extract_js_book_meta(raw_html: str) -> dict:
    """Extract optional book-level metadata from window.__BOOK__ in JS-rendered reader HTML."""
    m = re.search(r"window\.__BOOK__\s*=\s*", raw_html)
    if not m:
        return {}
    try:
        data, _ = json.JSONDecoder().raw_decode(raw_html, m.end())
        if isinstance(data, dict):
            return {
                "title": str(data.get("title") or "").strip(),
                "author": str(data.get("author") or "").strip(),
            }
    except Exception:
        pass
    return {}


def html_to_clean_md(raw_html: str) -> str:
    soup = BeautifulSoup(raw_html, "html.parser")
    # Handle JSON-injected reader HTML (e.g. window.__CHAPTER__ = {...})
    for sc in soup.find_all("script"):
        txt = sc.string or ""
        m = re.search(r"window\.__CHAPTER__\s*=\s*", txt)
        if m:
            try:
                data, _ = json.JSONDecoder().raw_decode(txt, m.end())
                out = []
                num = data.get("number", "")
                title = data.get("title") or data.get("chapterTitle") or ""
                p_start, p_end = data.get("pageStart"), data.get("pageEnd")
                page_hint = f" (P{p_start}–{p_end})" if p_start and p_end else ""
                if title:
                    out.append(f"# {f'第{num}章 ' if num else ''}{title}{page_hint}")
                for blk in data.get("blocks", data.get("paragraphs", [])):
                    if not isinstance(blk, dict):
                        out.append(str(blk))
                        continue
                    heading = blk.get("heading") or blk.get("title") or ""
                    btype = blk.get("type", "")
                    if heading:
                        out.append(f"## {heading}" + (f" [{btype}]" if btype else ""))
                    if blk.get("text"):
                        out.append(re.sub(r"\{\{|\}\}", "", str(blk["text"])))
                    for it in blk.get("items", []):
                        if isinstance(it, dict):
                            kind = it.get("kind", "")
                            t = re.sub(r"\{\{|\}\}", "", str(it.get("text") or it.get("caption") or "")).strip()
                            alt = re.sub(r"\{\{|\}\}", "", str(it.get("alt") or "")).strip()
                            if kind == "figure" or it.get("src"):
                                desc = f"{t} | alt: {alt}" if (t and alt and alt != t) else (t or alt)
                                out.append(f"[FIGURE {it.get('src','')}: {desc}]")
                            elif t:
                                out.append(t)
                        elif isinstance(it, str):
                            out.append(re.sub(r"\{\{|\}\}", "", it))
                if len("\n\n".join(out)) > 150:
                    return "\n\n".join(out)
            except Exception:
                pass

    body = soup.find(id="sbo-rt-content") or soup.find("article") or soup.body or soup
    for tag in body.find_all(["script", "style", "nav"]):
        tag.decompose()

    lines = []
    for el in body.descendants:
        name = getattr(el, "name", None)
        if name in ("h1", "h2", "h3", "h4"):
            lvl = int(name[1])
            txt = " ".join(el.get_text(" ", strip=True).split())
            if txt:
                lines.append("\n" + "#" * lvl + " " + txt)
        elif name == "p" and el.find_parent(["td", "th", "li", "blockquote", "figcaption"]) is None:
            txt = " ".join(el.get_text(" ", strip=True).split())
            if txt:
                lines.append(txt)
        elif name == "li" and el.find_parent("li") is None:
            txt = " ".join(el.get_text(" ", strip=True).split())
            if txt:
                lines.append("- " + txt)
        elif name == "pre":
            lines.append("```\n" + el.get_text() + "\n```")
        elif name == "figure":
            img = el.find("img")
            cap = el.find("figcaption")
            src = img["src"] if img and img.has_attr("src") else ""
            alt_txt = " ".join(img["alt"].split()) if img and img.has_attr("alt") else ""
            cap_txt = " ".join(cap.get_text(" ", strip=True).split()) if cap else ""
            desc = f"{cap_txt} | alt: {alt_txt}" if (cap_txt and alt_txt and alt_txt != cap_txt) else (cap_txt or alt_txt)
            lines.append(f"[FIGURE {src}: {desc}]")
        elif name == "table":
            rows = []
            for tr in el.find_all("tr"):
                cells = [" ".join(c.get_text(" ", strip=True).split()) for c in tr.find_all(["th", "td"])]
                if cells:
                    rows.append("| " + " | ".join(cells) + " |")
            if rows:
                lines.append("\n" + "\n".join(rows) + "\n")
        elif name == "blockquote":
            txt = " ".join(el.get_text(" ", strip=True).split())
            if txt:
                lines.append("> " + txt)
    return "\n\n".join(lines)


def density_metrics(md_text: str) -> dict:
    zh_chars = len(re.findall(r"[\u4e00-\u9fff]", md_text))
    en_words = len(re.findall(r"[A-Za-z0-9_'-]+", md_text))
    # Equivalent English-word volume (1 English word ~ 1.8 Chinese chars)
    eq_words = en_words + int(zh_chars / 1.8)
    h2s = len(re.findall(r"^##\s+", md_text, re.M))
    codes = len(re.findall(r"^```", md_text, re.M)) // 2
    figs = len(re.findall(r"\[FIGURE ", md_text))
    tables = len(re.findall(r"\n\|.+\|\n\|", md_text))

    if eq_words >= 7500 or (eq_words >= 4500 and (figs >= 4 or (figs >= 3 and codes >= 2))):
        rec = "SPLIT_2_OR_3 (A/B or A/B/C)"
    elif eq_words >= 4200 or (eq_words >= 3600 and (codes >= 2 or figs >= 3)):
        rec = "SPLIT_2 (A/B)"
    elif eq_words >= 3400:
        rec = "OPTIONAL_SPLIT (1 or A/B)"
    else:
        rec = "SINGLE_CARD (1)"

    return {
        "zh_chars": zh_chars,
        "en_words": en_words,
        "eq_words": eq_words,
        "h2_count": h2s,
        "code_blocks": codes,
        "figures": figs,
        "tables": tables,
        "recommendation": rec,
    }


def unpack_epub(epub_path: Path, out_dir: Path, assets_out: Path | None):
    chapters_out = out_dir / "chapters"
    chapters_out.mkdir(parents=True, exist_ok=True)
    if assets_out:
        assets_out.mkdir(parents=True, exist_ok=True)

    meta = {"title": epub_path.stem, "author": "", "chapters": []}
    with zipfile.ZipFile(epub_path, "r") as z:
        names = z.namelist()
        opf_name = next((n for n in names if n.endswith(".opf")), None)
        spine_files = []
        if opf_name:
            opf_dir = os.path.dirname(opf_name)
            root = ET.fromstring(z.read(opf_name))
            ns = {"opf": "http://www.idpf.org/2007/opf", "dc": "http://purl.org/dc/elements/1.1/"}
            t_el = root.find(".//dc:title", ns)
            a_el = root.find(".//dc:creator", ns)
            if t_el is not None and t_el.text:
                meta["title"] = t_el.text.strip()
            if a_el is not None and a_el.text:
                meta["author"] = a_el.text.strip()
            manifest = {}
            for item in root.findall(".//{*}item"):
                manifest[item.attrib.get("id", "")] = item.attrib.get("href", "")
            for itemref in root.findall(".//{*}itemref"):
                href = manifest.get(itemref.attrib.get("idref", ""), "")
                if href:
                    full = os.path.normpath(os.path.join(opf_dir, href)).replace("\\", "/")
                    if full in names:
                        spine_files.append(full)

        if not spine_files:
            spine_files = sorted(n for n in names if n.endswith((".html", ".xhtml", ".htm")))

        # Extract images
        if assets_out:
            for n in names:
                if n.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif")):
                    (assets_out / os.path.basename(n)).write_bytes(z.read(n))

        skip_re = re.compile(r"(cover|titlepage|copyright|colophon|dedication|toc|nav|index|ix\d|biblio|part\d)", re.I)
        for idx, sf in enumerate(spine_files):
            base = os.path.basename(sf)
            raw = z.read(sf).decode("utf-8", errors="replace")
            md = html_to_clean_md(raw)
            m = density_metrics(md)
            if m["eq_words"] < 150 and skip_re.search(base):
                continue
            slug = Path(base).stem
            md_path = chapters_out / f"{slug}.md"
            md_path.write_text(md, encoding="utf-8")
            first_h = re.search(r"^#\s+(.+)$", md, re.M)
            meta["chapters"].append({
                "slug": slug,
                "source": sf,
                "md_file": str(md_path),
                "heading": first_h.group(1)[:80] if first_h else slug,
                **m,
            })
    return meta


def unpack_pdf(pdf_path: Path, out_dir: Path):
    chapters_out = out_dir / "chapters"
    chapters_out.mkdir(parents=True, exist_ok=True)
    text_pages = []
    try:
        import fitz  # pymupdf
        doc = fitz.open(str(pdf_path))
        for i, page in enumerate(doc):
            text_pages.append(f"## Page {i+1}\n\n" + page.get_text("text"))
    except ImportError:
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(pdf_path))
            for i, page in enumerate(reader.pages):
                text_pages.append(f"## Page {i+1}\n\n" + (page.extract_text() or ""))
        except ImportError:
            sys.exit("Error: PDF input requires PyMuPDF (`fitz`) or `pypdf`.")
    full_md = "\n\n".join(text_pages)
    md_path = chapters_out / f"{pdf_path.stem}.md"
    md_path.write_text(full_md, encoding="utf-8")
    return {
        "title": pdf_path.stem,
        "author": "",
        "chapters": [{"slug": pdf_path.stem, "source": str(pdf_path), "md_file": str(md_path), "heading": pdf_path.stem, **density_metrics(full_md)}],
    }


def unpack_file_or_dir(input_path: Path, out_dir: Path):
    chapters_out = out_dir / "chapters"
    chapters_out.mkdir(parents=True, exist_ok=True)
    files = [input_path] if input_path.is_file() else sorted(
        p for p in input_path.iterdir() if p.is_file() and p.suffix.lower() in (".md", ".txt", ".html", ".xhtml", ".htm")
    )
    meta = {"title": input_path.stem, "author": "", "chapters": []}
    for fp in files:
        raw = fp.read_text(encoding="utf-8", errors="replace")
        if fp.suffix.lower() in (".html", ".xhtml", ".htm"):
            js_meta = extract_js_book_meta(raw)
            if js_meta.get("title") and meta["title"] == input_path.stem:
                meta["title"] = js_meta["title"]
            if js_meta.get("author") and not meta["author"]:
                meta["author"] = js_meta["author"]
            md = html_to_clean_md(raw)
        else:
            md = raw
        m = density_metrics(md)
        slug = fp.stem
        md_path = chapters_out / f"{slug}.md"
        md_path.write_text(md, encoding="utf-8")
        first_h = re.search(r"^#\s+(.+)$", md, re.M)
        meta["chapters"].append({
            "slug": slug,
            "source": str(fp),
            "md_file": str(md_path),
            "heading": first_h.group(1)[:80] if first_h else slug,
            **m,
        })
    return meta


def main():
    ap = argparse.ArgumentParser(description="Unpack book/chapters and print density split audit.")
    ap.add_argument("input_path", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--assets-out", type=Path, default=None)
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    inp = args.input_path
    if inp.is_file() and inp.suffix.lower() == ".epub":
        meta = unpack_epub(inp, args.out, args.assets_out)
    elif inp.is_file() and inp.suffix.lower() == ".pdf":
        meta = unpack_pdf(inp, args.out)
    else:
        meta = unpack_file_or_dir(inp, args.out)

    (args.out / "manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Book: {meta['title']}  |  Author: {meta['author'] or '(unspecified)'}")
    print(f"{'Slug':<16} {'EqWords':>7} {'ZhChr':>6} {'EnWds':>6} {'H2':>3} {'Code':>4} {'Fig':>3}  {'Split Recommendation':<25} Heading")
    print("-" * 112)
    for c in meta["chapters"]:
        print(
            f"{c['slug']:<16} {c['eq_words']:>7} {c['zh_chars']:>6} {c['en_words']:>6} "
            f"{c['h2_count']:>3} {c['code_blocks']:>4} {c['figures']:>3}  {c['recommendation']:<25} {c['heading'][:34]}"
        )


if __name__ == "__main__":
    main()
