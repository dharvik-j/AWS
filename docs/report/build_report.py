"""Build NIVARA_Project_Report.docx and .pdf from NIVARA_Project_Report.md.

    py docs/report/build_report.py

One Markdown source; python-docx writes the DOCX; Microsoft Word (via COM, Windows only)
refreshes the table of contents and page numbers and exports the PDF from that same DOCX,
so both files have identical content and layout. Mermaid blocks are skipped in the
DOCX/PDF because each one has a rendered PNG figure right above it.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
SRC = HERE / "NIVARA_Project_Report.md"
DOCX = HERE / "NIVARA_Project_Report.docx"
PDF = HERE / "NIVARA_Project_Report.pdf"

# Shaka palette on white
INK = RGBColor(0x02, 0x00, 0x01)
NAVY = RGBColor(0x00, 0x1C, 0x4B)
SKY = "8CBEEA"
SKY_TINT = "EEF5FC"
SAGE = "9EB291"
SAND = "AE9068"
SAND_TINT = "F6F1EA"
MUTED = RGBColor(0x3C, 0x4D, 0x63)
BODY_FONT = "Calibri"
HEAD_FONT = "Segoe UI Semibold"
MONO_FONT = "Consolas"


# ------------------------------------------------------------------ helpers
def shade(cell_or_par, fill: str) -> None:
    el = cell_or_par._tc.get_or_add_tcPr() if hasattr(cell_or_par, "_tc") else cell_or_par._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    el.append(shd)


def border(par, side: str, color: str, size: int = 12, space: int = 4) -> None:
    pPr = par._p.get_or_add_pPr()
    bdr = pPr.find(qn("w:pBdr"))
    if bdr is None:
        bdr = OxmlElement("w:pBdr")
        pPr.append(bdr)
    el = OxmlElement(f"w:{side}")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(size))
    el.set(qn("w:space"), str(space))
    el.set(qn("w:color"), color)
    bdr.append(el)


def field(par, instr: str, placeholder: str = "") -> None:
    run = par.add_run()
    for kind, text in (("begin", None), ("instr", instr), ("separate", None), ("text", placeholder), ("end", None)):
        if kind == "instr":
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
            run._r.append(el)
        elif kind == "text":
            t = OxmlElement("w:t")
            t.text = text
            run._r.append(t)
        else:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
            run._r.append(el)


def cell_margins(table, top=60, bottom=60, left=90, right=90) -> None:
    tblPr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for side, v in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(v))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tblPr.append(mar)


def table_borders(table, color="C9D6E3") -> None:
    tblPr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        b.append(el)
    tblPr.append(b)


def repeat_header(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trPr.append(el)


INLINE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\)|\*(?![\s*])[^*]+(?<!\s)\*)")


def add_inline(par, text: str, size: float | None = None, color: RGBColor | None = None, bold=False, italic=False) -> None:
    for part in INLINE.split(text):
        if not part:
            continue
        b, i, mono = bold, italic, False
        if part.startswith("**") and part.endswith("**"):
            part, b = part[2:-2], True
        elif part.startswith("`") and part.endswith("`"):
            part, mono = part[1:-1], True
        elif part.startswith("[") and "](" in part:
            label, url = re.match(r"\[([^\]]+)\]\(([^)]+)\)", part).groups()
            part = f"{label} ({url})" if not label.startswith("http") else url
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            part, i = part[1:-1], True
        run = par.add_run(part)
        run.bold, run.italic = b, i
        if mono:
            run.font.name = MONO_FONT
            run.font.size = Pt((size or 10.5) - 1)
            run.font.color.rgb = NAVY
        elif size:
            run.font.size = Pt(size)
        if color is not None and not mono:
            run.font.color.rgb = color


# ------------------------------------------------------------------ styles
def setup(doc: Document) -> None:
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
    sec.top_margin = sec.bottom_margin = Cm(2.2)
    sec.left_margin = sec.right_margin = Cm(2.3)
    st = doc.styles
    normal = st["Normal"]
    normal.font.name = BODY_FONT
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = INK
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15
    for name, size, before, after in (("Heading 1", 20, 0, 10), ("Heading 2", 13.5, 14, 4), ("Heading 3", 11.5, 10, 3)):
        h = st[name]
        h.font.name = HEAD_FONT
        h.element.rPr.rFonts.set(qn("w:eastAsia"), HEAD_FONT)
        h.font.size = Pt(size)
        h.font.bold = False
        h.font.color.rgb = NAVY
        h.paragraph_format.space_before = Pt(before)
        h.paragraph_format.space_after = Pt(after)
        h.paragraph_format.keep_with_next = True
    cap = st["Caption"]
    cap.font.name = BODY_FONT
    cap.font.size = Pt(9)
    cap.font.italic = True
    cap.font.bold = False
    cap.font.color.rgb = MUTED
    cap.paragraph_format.space_after = Pt(10)
    from docx.enum.style import WD_STYLE_TYPE
    for lvl in (1, 2):
        try:
            t = st[f"toc {lvl}"]
        except KeyError:
            t = st.add_style(f"toc {lvl}", WD_STYLE_TYPE.PARAGRAPH)
            t.base_style = st["Normal"]
        t.font.name = BODY_FONT
        t.font.size = Pt(11 if lvl == 1 else 10)
        t.font.color.rgb = NAVY if lvl == 1 else INK
        t.paragraph_format.space_after = Pt(3 if lvl == 1 else 1)


def header_footer(doc: Document, section) -> None:
    section.different_first_page_header_footer = True
    hp = section.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_inline(hp, "NIVARA  ·  Project Report", size=8.5, color=MUTED)
    border(hp, "bottom", SKY, size=6, space=4)
    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fp.add_run("Page ")
    r.font.size, r.font.color.rgb = Pt(8.5), MUTED
    field(fp, "PAGE", "1")
    r = fp.add_run(" of ")
    r.font.size, r.font.color.rgb = Pt(8.5), MUTED
    field(fp, "NUMPAGES", "1")
    for run in fp.runs:
        run.font.size, run.font.color.rgb = Pt(8.5), MUTED


def hex_motif(path: Path) -> None:
    """Small decorative hexagon cluster for the cover, in the palette (echoes the 300 m zone grid)."""
    from math import cos, pi, sin, sqrt
    from PIL import Image, ImageDraw
    W, H, r = 1600, 520, 64
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    cols = ["#8cbeea", "#001c4b", "#9eb291", "#ae9068", "#8cbeea", "#e8f2fb", "#8cbeea", "#001c4b"]
    w, h = sqrt(3) * r, 1.5 * r
    k = 0
    for row in range(5):
        for col in range(15):
            cx, cy = col * w + (w / 2 if row % 2 else 0) + 40, row * h + 60
            fade = 1 - abs(cx - W * 0.62) / (W * 0.62)
            seed = (row * 31 + col * 17) % 11
            if seed > 9 - fade * 7:
                pts = [(cx + (r - 4) * cos(pi / 180 * (60 * i - 30)), cy + (r - 4) * sin(pi / 180 * (60 * i - 30))) for i in range(6)]
                d.polygon(pts, fill=cols[k % len(cols)])
                k += 1
            elif seed > 4:
                pts = [(cx + (r - 4) * cos(pi / 180 * (60 * i - 30)), cy + (r - 4) * sin(pi / 180 * (60 * i - 30))) for i in range(6)]
                d.polygon(pts, outline="#c9dcef", width=3)
    im.save(path)


def cover(doc: Document) -> None:
    motif = HERE / "figures" / "cover-motif.png"
    hex_motif(motif)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(36)
    p.add_run().add_picture(str(motif), width=Cm(16.4))
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(28)
    r = p.add_run("N I V A R A")
    r.font.name, r.font.size, r.font.color.rgb = HEAD_FONT, Pt(46), NAVY
    p = doc.add_paragraph()
    r = p.add_run("INTELLIGENCE FOR SAFER CITIES.")
    r.font.name, r.font.size, r.font.color.rgb = HEAD_FONT, Pt(13), RGBColor(0x3A, 0x6E, 0xA5)
    border(p, "bottom", SKY, size=18, space=10)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(18)
    add_inline(p, "Project Report", size=22, color=INK)
    p = doc.add_paragraph()
    add_inline(p, "Geospatial intelligence and urban flood-response decision support", size=12.5, color=MUTED)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(30)
    for line in ("Techfest 2026–27, IIT Bombay — Campus to Cloud Hackathon sponsored by AWS",
                 "Built for India. Pilot-ready. Nationally scalable.",
                 "Report date: 30 November 2026  ·  API version 2.0.0"):
        q = doc.add_paragraph()
        q.paragraph_format.space_after = Pt(2)
        add_inline(q, line, size=10.5, color=NAVY if "Built" in line else INK, bold="Built" in line)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(60)
    shade(p, SAND_TINT)
    border(p, "left", SAND, size=24, space=8)
    add_inline(p, "NIVARA is an independent student project. It is not an official warning service and has no link "
                  "to any municipal corporation, disaster-management authority or government body. No route or place "
                  "it shows is guaranteed safe. In an emergency, call 112.", size=9, color=INK)
    p.add_run().add_break(WD_BREAK.PAGE)


def toc(doc: Document) -> None:
    p = doc.add_paragraph()
    r = p.add_run("Contents")
    r.font.name, r.font.size, r.font.color.rgb = HEAD_FONT, Pt(20), NAVY
    border(p, "bottom", SKY, size=8, space=6)
    p.paragraph_format.space_after = Pt(10)
    p = doc.add_paragraph()
    field(p, 'TOC \\o "1-2" \\h \\z \\u', "Right-click and choose Update Field to build the table of contents.")


# ------------------------------------------------------------------ body
def add_table(doc: Document, rows: list[list[str]]) -> None:
    header, body = rows[0], rows[1:]
    t = doc.add_table(rows=len(rows), cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    weights = []
    for j in range(len(header)):
        longest = max(len(re.sub(r"[`*]", "", (r[j] if j < len(r) else ""))) for r in rows)
        word = max((len(w) for w in re.sub(r"[`*]", "", header[j]).split()), default=4)
        weights.append(max(min(longest, 46), int(word * 1.3) + 3) + 6)
    total_w = sum(weights)
    widths = [Cm(16.4 * w / total_w) for w in weights]
    for row in t.rows:
        for j, c in enumerate(row.cells):
            c.width = widths[j]
    table_borders(t)
    cell_margins(t)
    repeat_header(t.rows[0])
    for j, h in enumerate(header):
        c = t.cell(0, j)
        shade(c, "001C4B")
        par = c.paragraphs[0]
        par.paragraph_format.space_after = Pt(0)
        add_inline(par, h.strip(), size=8.5, color=RGBColor(0xFF, 0xFF, 0xFF), bold=True)
    for i, row in enumerate(body, start=1):
        for j in range(len(header)):
            c = t.cell(i, j)
            if i % 2 == 0:
                shade(c, SKY_TINT)
            par = c.paragraphs[0]
            par.paragraph_format.space_after = Pt(0)
            par.paragraph_format.line_spacing = 1.05
            add_inline(par, (row[j] if j < len(row) else "").strip(), size=8.5)
    if len(rows) <= 14:
        for row in t.rows[:-1]:
            for c in row.cells:
                for par in c.paragraphs:
                    par.paragraph_format.keep_with_next = True
    for row in t.rows:
        trPr = row._tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit")
        cs.set(qn("w:val"), "true")
        trPr.append(cs)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def add_code(doc: Document, lines: list[str]) -> None:
    for k, line in enumerate(lines):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_after = Pt(0) if k < len(lines) - 1 else Pt(8)
        pf.space_before = Pt(4) if k == 0 else Pt(0)
        pf.line_spacing = 1.0
        pf.left_indent = Cm(0.3)
        shade(p, "F3F7FB")
        border(p, "left", SKY, size=18, space=6)
        r = p.add_run(line if line else " ")
        r.font.name, r.font.size, r.font.color.rgb = MONO_FONT, Pt(8.3), INK
        r._element.rPr.rFonts.set(qn("w:eastAsia"), MONO_FONT)


def build() -> None:
    lines = SRC.read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(lines) if l.strip() == "<!-- body -->") + 1
    lines = lines[start:]

    doc = Document()
    setup(doc)
    header_footer(doc, doc.sections[0])
    cover(doc)
    toc(doc)

    i, first_h1 = 0, True
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
            continue
        if s.startswith("```"):
            lang = s[3:].strip()
            block = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            i += 1
            if lang != "mermaid":
                add_code(doc, block)
            continue
        if s.startswith("# "):
            p = doc.add_paragraph(style="Heading 1")
            p.paragraph_format.page_break_before = True
            p.add_run(s[2:])
            border(p, "bottom", SKY, size=8, space=6)
            first_h1 = False
            i += 1
            continue
        if s.startswith("## "):
            doc.add_paragraph(style="Heading 2").add_run(s[3:])
            i += 1
            continue
        if s.startswith("### "):
            doc.add_paragraph(style="Heading 3").add_run(s[4:])
            i += 1
            continue
        m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", s)
        if m:
            img = HERE / m.group(2)
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(6)
            from PIL import Image
            w, h = Image.open(img).size
            width = Cm(16.4)
            if h / w > 0.9:  # tall diagrams: limit height
                width = Cm(min(16.4, 14.0 * w / h))
            p.add_run().add_picture(str(img), width=width)
            i += 1
            continue
        if re.match(r"^\*(Figure|Table) \d+\.", s):
            p = doc.add_paragraph(style="Caption")
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_inline(p, s.strip("*"), size=9, color=MUTED, italic=True)
            i += 1
            continue
        if s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r"\s*:?-{2,}:?\s*", c) for c in cells):
                    rows.append(cells)
                i += 1
            # tables keep their caption right below; keep table rows together where possible
            add_table(doc, rows)
            continue
        if s.startswith("> "):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.4)
            shade(p, SAND_TINT)
            border(p, "left", SAND, size=24, space=8)
            add_inline(p, s[2:], size=10)
            i += 1
            continue
        if re.match(r"^- ", s):
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_after = Pt(3)
            add_inline(p, s[2:])
            i += 1
            continue
        m = re.match(r"^(\d+)\. (.*)", s)
        if m:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.8)
            p.paragraph_format.first_line_indent = Cm(-0.6)
            p.paragraph_format.space_after = Pt(3)
            r = p.add_run(f"{m.group(1)}.\t")
            r.font.color.rgb = NAVY
            r.bold = True
            p.paragraph_format.tab_stops.add_tab_stop(Cm(0.8))
            add_inline(p, m.group(2))
            i += 1
            continue
        # paragraph (joins wrapped lines)
        buf = [s]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|```|\||!\[|> |- |\d+\. |\*(Figure|Table) )", lines[i].strip()):
            buf.append(lines[i].strip())
            i += 1
        p = doc.add_paragraph()
        add_inline(p, " ".join(buf))

    doc.save(DOCX)
    print("wrote", DOCX)


def word_finish() -> None:
    """Refresh TOC and page fields in Word, save the DOCX, export the PDF from the same file."""
    import win32com.client
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        d = word.Documents.Open(str(DOCX))
        d.TablesOfContents(1).Update()
        d.Fields.Update()
        d.TablesOfContents(1).Update()
        d.Save()
        d.ExportAsFixedFormat(str(PDF), 17, OpenAfterExport=False, OptimizeFor=0, CreateBookmarks=1)
        pages = d.ComputeStatistics(2)
        d.Close(False)
        print("wrote", PDF, f"({pages} pages)")
    finally:
        word.Quit()


if __name__ == "__main__":
    build()
    if "--no-word" not in sys.argv:
        word_finish()
