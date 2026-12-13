#!/usr/bin/env python3
"""Build the trade-paperback PDF of *What the Sea Returned*.

Reads the markdown chapters in manuscript/, renders a formatted 6x9in PDF
(title page, dedication, contents with page numbers, chapter openings,
running heads, page numbers, scene breaks, italics), using two passes so
the table of contents can show final page numbers.

Requires: fpdf2, and the DejaVu Serif family in .pdf-fonts/
(auto-extracted from a matplotlib wheel if absent).
"""
import glob
import os
import re
import zipfile

from fpdf import FPDF
from fpdf.enums import XPos, YPos

ROOT = os.path.dirname(os.path.abspath(__file__))
MS = os.path.join(ROOT, "manuscript")
FONTS = os.path.join(ROOT, ".pdf-fonts")
OUT = os.path.join(MS, "What-the-Sea-Returned.pdf")
BOOK_TITLE = "WHAT THE SEA RETURNED"

PAGE_W, PAGE_H = 152.4, 228.6          # 6 x 9 in, in mm
ML = MR = 18.0                          # side margins
MT = 18.0                               # top margin
MB = 20.0                               # bottom margin (auto page break)
CONTENT_W = PAGE_W - ML - MR            # 116.4 mm
BODY_PT = 11
LEADING = 5.6                           # mm between body baselines

NUMBER_WORDS = [
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight",
    "Nine", "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen",
    "Sixteen", "Seventeen", "Eighteen", "Nineteen", "Twenty",
]


def ensure_fonts():
    """Extract DejaVu Serif from a matplotlib wheel if fonts are missing."""
    need = ["STIXGeneral.ttf", "STIXGeneralBol.ttf",
            "STIXGeneralItalic.ttf", "STIXGeneralBolIta.ttf"]
    if all(os.path.exists(os.path.join(FONTS, f)) for f in need):
        return
    os.makedirs(FONTS, exist_ok=True)
    import subprocess
    import sys
    import tempfile
    tmp = tempfile.mkdtemp()
    subprocess.run([sys.executable, "-m", "pip", "download", "matplotlib",
                    "--no-deps", "-d", tmp], check=True, capture_output=True)
    whl = glob.glob(os.path.join(tmp, "*.whl"))[0]
    with zipfile.ZipFile(whl) as z:
        for n in z.namelist():
            base = os.path.basename(n)
            if base in need:
                with open(os.path.join(FONTS, base), "wb") as fh:
                    fh.write(z.read(n))


def load_book():
    """Parse front matter, 20 chapters and the Author's Note."""
    book = {"front": {}, "chapters": []}
    front = open(os.path.join(MS, "00-front-matter.md"),
                 encoding="utf-8").read()
    lines = [l.rstrip() for l in front.splitlines()]
    book["front"]["title"] = lines[0].lstrip("# ").strip()
    for l in lines[1:]:
        if l.startswith("*") and l.endswith("*") and "Novel" in l:
            book["front"]["subtitle"] = l.strip("*")
            break
    for l in lines:
        if l.startswith("*For "):
            book["front"]["dedication"] = l.strip("*")
            break

    paths = sorted(glob.glob(os.path.join(MS, "[0-2][0-9]-*.md")))
    for path in paths:
        stem = os.path.basename(path)
        if stem.startswith(("00-", "What-")):
            continue
        text = open(path, encoding="utf-8").read()
        head, _, body = text.partition("\n")
        m = re.match(r"# Chapter (\w+) — (.+)", head)
        if m:
            num_word = m.group(1)
            num = NUMBER_WORDS.index(num_word)
            ch = {"num": num, "num_word": num_word, "title": m.group(2).strip(),
                  "header": f"Chapter {num_word}"}
        elif head.startswith("# Author"):
            ch = {"num": 21, "num_word": None, "title": "Author's Note",
                  "header": "Author's Note"}
        else:
            continue
        blocks = []
        for para in body.split("\n\n"):
            para = " ".join(l.strip() for l in para.splitlines()).strip()
            if not para:
                continue
            if para == "---":
                blocks.append(("break", None))
            else:
                blocks.append(("para", para))
        ch["blocks"] = blocks
        book["chapters"].append(ch)
    return book


class NovelPDF(FPDF):
    headers_on = False
    suppress_header = False
    chapter_header = ""
    content_start = None

    def header(self):
        if not self.headers_on:
            return
        if self.suppress_header:
            self.suppress_header = False
            return
        self.set_y(9)
        self.set_font("Serif", size=8.5)
        self.set_text_color(95, 95, 95)
        text = (self.chapter_header if self.page_no() % 2 == 1
                else BOOK_TITLE.title())
        self.cell(0, 5, text, align="C")
        self.set_text_color(0, 0, 0)
        self.set_y(MT)

    def footer(self):
        if not self.headers_on or self.content_start is None:
            return
        self.set_y(-14)
        self.set_font("Serif", size=9)
        self.set_text_color(80, 80, 80)
        self.cell(0, 10, str(self.page_no() - self.content_start + 1),
                  align="C")
        self.set_text_color(0, 0, 0)


def register_fonts(pdf):
    pdf.add_font("Serif", "", os.path.join(FONTS, "STIXGeneral.ttf"))
    pdf.add_font("Serif", "B", os.path.join(FONTS, "STIXGeneralBol.ttf"))
    pdf.add_font("Serif", "I", os.path.join(FONTS, "STIXGeneralItalic.ttf"))
    pdf.add_font("Serif", "BI",
                 os.path.join(FONTS, "STIXGeneralBolIta.ttf"))


def render_title_page(pdf, book):
    pdf.add_page()
    pdf.set_font("Serif", "B", 23)
    pdf.set_y(58)
    pdf.cell(CONTENT_W, 13, "WHAT THE SEA", align="C",
             new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(CONTENT_W, 13, "RETURNED", align="C",
             new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(6)
    y = pdf.get_y()
    pdf.line(ML + (CONTENT_W - 46) / 2, y, ML + (CONTENT_W + 46) / 2, y)
    pdf.ln(8)
    pdf.set_font("Serif", "I", 13)
    pdf.cell(CONTENT_W, 8, book["front"].get("subtitle", "A Novel"),
             align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def render_dedication(pdf, book):
    pdf.add_page()
    pdf.set_y(95)
    pdf.set_font("Serif", "I", 12)
    pdf.multi_cell(CONTENT_W, 7, book["front"]["dedication"], align="C",
                   new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def render_contents(pdf, book, toc_pages):
    pdf.add_page()
    pdf.set_y(MT + 12)
    pdf.set_font("Serif", "B", 15)
    pdf.cell(CONTENT_W, 10, "Contents", align="C",
             new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(8)
    pdf.set_font("Serif", size=10.5)
    for ch in book["chapters"]:
        if ch["num_word"]:
            label = f"Chapter {ch['num_word']} — {ch['title']}"
        else:
            label = ch["title"]
        page = str(toc_pages.get(ch["num"], "000")) if toc_pages else "000"
        gap = " "
        dots_w = (CONTENT_W - pdf.get_string_width(label)
                  - pdf.get_string_width(page)
                  - 2 * pdf.get_string_width(gap))
        n = max(4, int(dots_w / pdf.get_string_width(".")))
        line = label + gap + "." * n + gap + page
        pdf.cell(CONTENT_W, 7.4, line, align="L",
                 new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def render_chapter(pdf, ch):
    pdf.suppress_header = True
    pdf.add_page()
    if pdf.content_start is None:
        pdf.content_start = pdf.page_no()
        pdf.headers_on = True
    pdf.chapter_header = ch["header"]
    pdf.set_y(MT + 16)
    if ch["num_word"]:
        spaced = " ".join("CHAPTER") + "   " + " ".join(ch["num_word"].upper())
        pdf.set_font("Serif", "B", 9.5)
        pdf.set_text_color(70, 70, 70)
        pdf.cell(CONTENT_W, 6, spaced, align="C",
                 new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_text_color(0, 0, 0)
        pdf.ln(7)
    pdf.set_font("Serif", "B", 15)
    pdf.multi_cell(CONTENT_W, 8, ch["title"], align="C",
                   new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(4)
    y = pdf.get_y()
    pdf.line(ML + (CONTENT_W - 34) / 2, y, ML + (CONTENT_W + 34) / 2, y)
    pdf.ln(11)

    pdf.set_font("Serif", "", BODY_PT)
    first = True
    for kind, text in ch["blocks"]:
        if kind == "break":
            pdf.ln(5)
            pdf.set_font("Serif", "", 10)
            pdf.cell(CONTENT_W, 5, "*     *     *", align="C",
                     new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(5)
            pdf.set_font("Serif", "", BODY_PT)
            first = True
            continue
        if text.strip() == "**THE END**":
            pdf.ln(8)
            pdf.set_font("Serif", "B", 12)
            pdf.cell(CONTENT_W, 8, "THE END", align="C",
                     new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_font("Serif", "", BODY_PT)
            first = True
            continue
        # Convert manuscript *italics* to fpdf2's __italics__ marker
        text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"__\1__", text)
        body = text if first else "\u00a0" * 5 + text
        pdf.multi_cell(CONTENT_W, LEADING, body, align="J", markdown=True,
                       new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        first = False


def render(toc_pages, starts=None):
    ensure_fonts()
    book = load_book()
    pdf = NovelPDF(format=(PAGE_W, PAGE_H), unit="mm")
    pdf.set_margins(ML, MT, MR)
    pdf.set_auto_page_break(True, MB)
    pdf.set_title("What the Sea Returned")
    pdf.set_subject("A Novel")
    register_fonts(pdf)

    render_title_page(pdf, book)
    render_dedication(pdf, book)
    render_contents(pdf, book, toc_pages)
    for ch in book["chapters"]:
        if starts is not None:
            starts[ch["num"]] = pdf.page_no() + 1  # chapter opens next page
        render_chapter(pdf, ch)
    return pdf


def main():
    book = load_book()
    print(f"Rendering {len(book['chapters'])} sections…")

    starts1 = {}
    pdf1 = render(None, starts1)
    content_start = starts1[book["chapters"][0]["num"]]
    print(f"  pass 1: {len(pdf1.pages)} pages, content starts at physical "
          f"page {content_start}")
    toc = {num: phys - content_start + 1 for num, phys in starts1.items()}
    print("  contents page numbers:", dict(sorted(toc.items())))

    starts2 = {}
    pdf2 = render(toc, starts2)
    assert starts2 == starts1, "pagination drifted between passes"
    assert pdf2.content_start == content_start
    pdf2.output(OUT)
    print(f"Wrote {OUT} — {len(pdf2.pages)} pages, "
          f"{os.path.getsize(OUT) // 1024} KB")


if __name__ == "__main__":
    main()
