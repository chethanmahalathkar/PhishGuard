"""
Builds the submission-ready Machine Learning [24AD51] Technical Project Report
in .docx format following Ramaiah Institute of Technology guidelines.

Usage:
    python build_ml_report_docx.py [--toc-json path/to/toc_pages.json]
"""

import argparse
import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

BASE_DIR = Path(__file__).resolve().parent
METRICS_PATH = BASE_DIR / "models" / "metrics_summary.json"
FIGURES_DIR = BASE_DIR / "figures"
LOGO_PATH = BASE_DIR.parent / "logo.png"
REPORT_DIR = BASE_DIR / "report"
OUT_FILENAME = "PhishGuard_ML_Project_Report_Chethan_1MS22AD019.docx"

PROJECT_TITLE = (
    "PhishGuard: Imbalance-Aware Phishing URL and Malicious Domain Detection "
    "using Information-Theoretic Features, Cost-Sensitive Stacking, and "
    "Adversarial Stress-Testing"
)
STUDENT_NAME = "Chethan M J"
STUDENT_USN = "1MS22AD019"
GUIDE_NAME = "Dr. Sowmya BJ"
COURSE_LINE = "Machine Learning [24AD51]"
TERM_LINE = "Sept-Dec 2026"

FONT_NAME = "Times New Roman"
NAVY = RGBColor(0x0F, 0x17, 0x2A)
DARK_GRAY = RGBColor(0x1E, 0x29, 0x3B)
MUTED_GRAY = RGBColor(0x47, 0x55, 0x69)


# ---------------------------------------------------------------------------
# XML / Styling Helpers
# ---------------------------------------------------------------------------
def set_run_font(run, size_pt: float, bold: bool = False, italic: bool = False,
                 underline: bool = False, color: RGBColor | None = None):
    run.font.name = FONT_NAME
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.underline = underline
    if color is not None:
        run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), FONT_NAME)
    rFonts.set(qn("w:hAnsi"), FONT_NAME)
    rFonts.set(qn("w:cs"), FONT_NAME)
    rFonts.set(qn("w:eastAsia"), FONT_NAME)


def set_cell_shading(cell, fill_hex: str):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, border_color="000000", sz="6"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{border_color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{border_color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{border_color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{border_color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{border_color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{border_color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def remove_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
        f'<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def prevent_row_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def set_repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def add_page_number_to_paragraph(p):
    run = p.add_run()
    set_run_font(run, 11)
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "separate")
    fld3 = OxmlElement("w:fldChar")
    fld3.set(qn("w:fldCharType"), "end")
    run._r.append(fld1)
    run._r.append(instr)
    run._r.append(fld2)
    run._r.append(fld3)


def set_section_page_start(section, start_num: int = 1):
    sectPr = section._sectPr
    for old in sectPr.findall(qn("w:pgNumType")):
        sectPr.remove(old)
    pgNumType = OxmlElement("w:pgNumType")
    pgNumType.set(qn("w:start"), str(start_num))
    sectPr.append(pgNumType)


def add_body_para(doc, text: str, space_before=0, space_after=7, line_spacing=1.35, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing
    r = p.add_run(text)
    set_run_font(r, 12)
    return p


def add_chapter_title(doc, num: int, title: str, page_break_before: bool = True):
    if page_break_before:
        doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(12)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(f"{num}. {title}")
    set_run_font(r, 16, bold=True)
    return p


def add_subheading(doc, title: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(11)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    set_run_font(r, 14, bold=True)
    return p


def add_bullet(doc, lead_bold: str, rest: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.28)
    p.paragraph_format.first_line_indent = Inches(-0.14)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    rb = p.add_run("\u2022  ")
    set_run_font(rb, 12, bold=True)
    if lead_bold:
        rl = p.add_run(lead_bold)
        set_run_font(rl, 12, bold=True)
    rr = p.add_run(rest)
    set_run_font(rr, 12)
    return p


def add_equation(doc, eq_text: str, eq_num: int):
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    remove_table_borders(tbl)
    c0, c1 = tbl.rows[0].cells[0], tbl.rows[0].cells[1]
    c0.width = Inches(5.6)
    c1.width = Inches(0.9)
    c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    prevent_row_split(tbl.rows[0])

    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_before = Pt(4)
    p0.paragraph_format.space_after = Pt(4)
    r0 = p0.add_run(eq_text)
    set_run_font(r0, 12, italic=True)

    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_before = Pt(4)
    p1.paragraph_format.space_after = Pt(4)
    r1 = p1.add_run(f"({eq_num})")
    set_run_font(r1, 12)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)


def add_algorithm_box(doc, title: str, lines: list[str]):
    tbl = doc.add_table(rows=2, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, border_color="334155", sz="6")

    c_hdr = tbl.rows[0].cells[0]
    c_hdr.width = Inches(6.5)
    set_cell_shading(c_hdr, "E2E8F0")
    set_cell_margins(c_hdr, top=70, bottom=70, left=120, right=120)
    prevent_row_split(tbl.rows[0])
    ph = c_hdr.paragraphs[0]
    ph.paragraph_format.space_before = Pt(0)
    ph.paragraph_format.space_after = Pt(0)
    ph.paragraph_format.keep_with_next = True
    rh = ph.add_run(title)
    set_run_font(rh, 12, bold=True)

    c_body = tbl.rows[1].cells[0]
    c_body.width = Inches(6.5)
    set_cell_shading(c_body, "F8FAFC")
    set_cell_margins(c_body, top=80, bottom=80, left=140, right=120)
    prevent_row_split(tbl.rows[1])
    for idx, line in enumerate(lines):
        p = c_body.paragraphs[0] if idx == 0 else c_body.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(line)
        set_run_font(r, 11.5)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(6)


def add_styled_table(doc, headers: list[str], rows: list[list[str]], col_widths: list[float],
                     font_size: float = 10.5, highlight_col: int | None = None,
                     center_cols: set[int] | None = None):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, border_color="334155", sz="4")
    center_cols = center_cols or set()

    # Header
    hdr_row = tbl.rows[0]
    set_repeat_header(hdr_row)
    prevent_row_split(hdr_row)
    for j, htxt in enumerate(headers):
        cell = hdr_row.cells[j]
        cell.width = Inches(col_widths[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "E2E8F0")
        set_cell_margins(cell, top=70, bottom=70, left=80, right=80)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (j in center_cols or j == highlight_col) else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(htxt)
        set_run_font(r, font_size, bold=True)

    # Body rows
    for i, row_vals in enumerate(rows):
        row = tbl.rows[i + 1]
        prevent_row_split(row)
        bg = "FFFFFF" if i % 2 == 0 else "F8FAFC"
        for j, val in enumerate(row_vals):
            cell = row.cells[j]
            cell.width = Inches(col_widths[j])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if highlight_col is not None and j == highlight_col:
                set_cell_shading(cell, "ECFDF5")
            else:
                set_cell_shading(cell, bg)
            set_cell_margins(cell, top=55, bottom=55, left=80, right=80)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(val))
            is_bold = (j == 0 and len(row_vals) <= 6) or (highlight_col == j)
            set_run_font(r, font_size, bold=False)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(5)
    return tbl


def add_figure(doc, img_path: Path, caption: str, width_in: float = 6.25):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    r_img = p_img.add_run()
    r_img.add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(8)
    r_cap = p_cap.add_run(caption)
    set_run_font(r_cap, 11, bold=True, italic=True, color=DARK_GRAY)


# ---------------------------------------------------------------------------
# Front Matter (Pages 1–4 matching sample RIT ML template)
# ---------------------------------------------------------------------------
def build_cover_page(doc):
    # Top-left RIT logo
    p_logo = doc.add_paragraph()
    p_logo.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_logo.paragraph_format.space_before = Pt(0)
    p_logo.paragraph_format.space_after = Pt(12)
    r_logo = p_logo.add_run()
    r_logo.add_picture(str(LOGO_PATH), width=Inches(2.1))

    # Department / Institute / VTU block
    p_dept = doc.add_paragraph()
    p_dept.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_dept.paragraph_format.space_before = Pt(4)
    p_dept.paragraph_format.space_after = Pt(28)
    p_dept.paragraph_format.line_spacing = 1.25
    r = p_dept.add_run(
        "Department of Artificial Intelligence and Data Science\n"
        "Ramaiah Institute of Technology\n"
        "(Autonomous Institute, Affiliated to VTU)"
    )
    set_run_font(r, 14)

    # Project Title
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(10)
    p_title.paragraph_format.space_after = Pt(18)
    p_title.paragraph_format.line_spacing = 1.2
    r_t = p_title.add_run(PROJECT_TITLE)
    set_run_font(r_t, 20, bold=False)

    # TECHNICAL PROJECT REPORT
    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(4)
    p_sub.paragraph_format.space_after = Pt(28)
    r_sub = p_sub.add_run("TECHNICAL PROJECT REPORT")
    set_run_font(r_sub, 14)

    # SUBMITTED BY
    p_sb = doc.add_paragraph()
    p_sb.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sb.paragraph_format.space_before = Pt(10)
    p_sb.paragraph_format.space_after = Pt(4)
    r_sb = p_sb.add_run("SUBMITTED BY")
    set_run_font(r_sb, 11)

    # Student table
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, border_color="000000", sz="6")
    prevent_row_split(tbl.rows[0])
    c0, c1 = tbl.rows[0].cells[0], tbl.rows[0].cells[1]
    c0.width = Inches(3.1)
    c1.width = Inches(3.1)
    set_cell_margins(c0, top=100, bottom=100, left=120, right=120)
    set_cell_margins(c1, top=100, bottom=100, left=120, right=120)

    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_after = Pt(0)
    r0a = p0.add_run("Name: ")
    set_run_font(r0a, 14, bold=True)
    r0b = p0.add_run(STUDENT_NAME)
    set_run_font(r0b, 14)

    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.space_after = Pt(0)
    r1a = p1.add_run("USN: ")
    set_run_font(r1a, 14, bold=True)
    r1b = p1.add_run(STUDENT_USN)
    set_run_font(r1b, 14)

    # Course line
    p_crs = doc.add_paragraph()
    p_crs.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_crs.paragraph_format.space_before = Pt(44)
    p_crs.paragraph_format.space_after = Pt(18)
    rc1 = p_crs.add_run("As part of the Course ")
    set_run_font(rc1, 13)
    rc2 = p_crs.add_run(COURSE_LINE)
    set_run_font(rc2, 13, bold=True)

    # SUPERVISED BY
    p_sup = doc.add_paragraph()
    p_sup.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sup.paragraph_format.space_before = Pt(6)
    p_sup.paragraph_format.space_after = Pt(42)
    p_sup.paragraph_format.line_spacing = 1.25
    rs1 = p_sup.add_run("SUPERVISED BY\n")
    set_run_font(rs1, 14)
    rs2 = p_sup.add_run("Faculty\n")
    set_run_font(rs2, 13, bold=True)
    rs3 = p_sup.add_run(GUIDE_NAME)
    set_run_font(rs3, 13, bold=True)

    # Bottom footer block
    p_bot = doc.add_paragraph()
    p_bot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_bot.paragraph_format.space_before = Pt(28)
    p_bot.paragraph_format.space_after = Pt(0)
    p_bot.paragraph_format.line_spacing = 1.2
    rb = p_bot.add_run(
        "DEPARTMENT OF ARTIFICIAL INTELLIGENCE AND DATA SCIENCE\n"
        "RAMAIAH INSTITUTE OF TECHNOLOGY\n"
        f"{TERM_LINE}"
    )
    set_run_font(rb, 11)


def build_certificate_page(doc):
    doc.add_page_break()
    p_logo = doc.add_paragraph()
    p_logo.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_logo.paragraph_format.space_before = Pt(0)
    p_logo.paragraph_format.space_after = Pt(14)
    p_logo.add_run().add_picture(str(LOGO_PATH), width=Inches(2.1))

    p_hdr = doc.add_paragraph()
    p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_hdr.paragraph_format.space_before = Pt(6)
    p_hdr.paragraph_format.space_after = Pt(28)
    r_hdr = p_hdr.add_run("CERTIFICATE")
    set_run_font(r_hdr, 16, bold=True)

    p_cert = doc.add_paragraph()
    p_cert.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_cert.paragraph_format.space_before = Pt(12)
    p_cert.paragraph_format.space_after = Pt(80)
    p_cert.paragraph_format.line_spacing = 1.45
    parts = [
        ("This is to certify that ", False),
        ("Name: ", True),
        (f"{STUDENT_NAME} (", False),
        ("USN: ", True),
        (f"{STUDENT_USN}) has completed the \u201c", False),
        (PROJECT_TITLE.upper(), True),
        ("\u201d as part of Technical Project Report.", False),
    ]
    for txt, is_b in parts:
        r = p_cert.add_run(txt)
        set_run_font(r, 12, bold=is_b)

    # Signature columns
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    remove_table_borders(tbl)
    c0, c1 = tbl.rows[0].cells[0], tbl.rows[0].cells[1]
    c0.width = Inches(3.25)
    c1.width = Inches(3.25)

    pl = c0.paragraphs[0]
    pl.alignment = WD_ALIGN_PARAGRAPH.LEFT
    rl = pl.add_run("Submitted by")
    set_run_font(rl, 12, bold=True)

    pr = c1.paragraphs[0]
    pr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    pr.paragraph_format.line_spacing = 1.25
    rr1 = pr.add_run("Guided by\n")
    set_run_font(rr1, 12, bold=True)
    rr2 = pr.add_run(GUIDE_NAME.upper())
    set_run_font(rr2, 12)

    p_stud = doc.add_paragraph()
    p_stud.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_stud.paragraph_format.space_before = Pt(34)
    p_stud.paragraph_format.space_after = Pt(0)
    r_st = p_stud.add_run(f"Name:  {STUDENT_NAME}                USN: {STUDENT_USN}")
    set_run_font(r_st, 12)


def build_evaluation_page(doc):
    doc.add_page_break()
    p_logo = doc.add_paragraph()
    p_logo.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_logo.paragraph_format.space_before = Pt(0)
    p_logo.paragraph_format.space_after = Pt(14)
    p_logo.add_run().add_picture(str(LOGO_PATH), width=Inches(2.1))

    p_hdr = doc.add_paragraph()
    p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_hdr.paragraph_format.space_before = Pt(10)
    p_hdr.paragraph_format.space_after = Pt(18)
    r_hdr = p_hdr.add_run("Evaluation Sheet")
    set_run_font(r_hdr, 14, bold=True, underline=True)

    cols = [
        "Sl.\nNo",
        "USN",
        "Name",
        "Problem\nStatement\n(02)",
        "Innovation /\nNovelty\n(03)",
        "Design,\nImplementation\nand Results\n(10)",
        "Presentation &\nReport\nSubmission (05)",
        "Total\nMarks\n(20)",
    ]
    widths = [0.40, 1.14, 1.02, 0.72, 0.72, 1.16, 0.94, 0.56]
    tbl = doc.add_table(rows=2, cols=8)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, border_color="000000", sz="6")

    for j, ctitle in enumerate(cols):
        tbl.columns[j].width = Inches(widths[j])
        cell = tbl.rows[0].cells[j]
        cell.width = Inches(widths[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(cell, top=65, bottom=65, left=45, right=45)
        if j == 7:
            set_cell_shading(cell, "CCFFCC")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(ctitle)
        set_run_font(r, 9.5, bold=True)

    row_vals = ["1", STUDENT_USN, STUDENT_NAME, "", "", "", "", ""]
    for j, val in enumerate(row_vals):
        cell = tbl.rows[1].cells[j]
        cell.width = Inches(widths[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(cell, top=110, bottom=110, left=45, right=45)
        if j == 7:
            set_cell_shading(cell, "CCFFCC")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j != 2 else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(val)
        set_run_font(r, 10.5, bold=(j in (0, 2)))

    p_eval = doc.add_paragraph()
    p_eval.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_eval.paragraph_format.left_indent = Inches(0.45)
    p_eval.paragraph_format.space_before = Pt(64)
    p_eval.paragraph_format.space_after = Pt(14)
    r_ev = p_eval.add_run("Evaluated By")
    set_run_font(r_ev, 12)

    p_sig = doc.add_paragraph()
    p_sig.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_sig.paragraph_format.left_indent = Inches(0.65)
    p_sig.paragraph_format.line_spacing = 1.35
    r_sg = p_sig.add_run(
        f"Name: {GUIDE_NAME}\n"
        "Designation: Associate Professor\n"
        "Signature:"
    )
    set_run_font(r_sg, 12)


def build_toc_page(doc, toc_pages: dict[str, int]):
    doc.add_page_break()
    p_hdr = doc.add_paragraph()
    p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_hdr.paragraph_format.space_before = Pt(6)
    p_hdr.paragraph_format.space_after = Pt(18)
    r_hdr = p_hdr.add_run("Table of Contents")
    set_run_font(r_hdr, 14, bold=True)

    chapters = [
        ("1.", "Abstract"),
        ("2.", "Introduction"),
        ("3.", "Literature Survey"),
        ("4.", "Design"),
        ("5.", "Implementation"),
        ("6.", "Results and Discussions"),
        ("7.", "Conclusion"),
        ("8.", "References"),
    ]
    tbl = doc.add_table(rows=1 + len(chapters), cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    remove_table_borders(tbl)
    widths = [0.65, 4.45, 0.90]

    # Header row
    h2 = tbl.rows[0].cells[2].paragraphs[0]
    h2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_run_font(h2.add_run("Page No"), 12)
    for j in range(3):
        tbl.rows[0].cells[j].width = Inches(widths[j])
        set_cell_margins(tbl.rows[0].cells[j], top=60, bottom=80, left=40, right=40)

    for idx, (num_str, name) in enumerate(chapters):
        row = tbl.rows[idx + 1]
        for j in range(3):
            row.cells[j].width = Inches(widths[j])
            set_cell_margins(row.cells[j], top=75, bottom=75, left=40, right=40)

        p0 = row.cells[0].paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.LEFT
        set_run_font(p0.add_run(num_str), 12, bold=(idx != 0))

        p1 = row.cells[1].paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
        set_run_font(p1.add_run(name), 12)

        p2 = row.cells[2].paragraphs[0]
        p2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        pg = toc_pages.get(f"{idx+1}. {name}", idx + 1)
        set_run_font(p2.add_run(str(pg)), 12)


# ---------------------------------------------------------------------------
# Report Body (Chapters 1–8)
# ---------------------------------------------------------------------------
def build_report_body(doc, m: dict):
    ds = m["dataset"]
    abl = m["ablation"]
    cv = m["cv_summary"]
    mc = m["mcnemar"]
    adv = m["adversarial"]
    perm = m["perm_importance"]
    ks_top = m["ks_top10"]
    cm = m["confusion_matrix"]

    # Helper to format table rows from JSON
    def fmt_abl_row(row):
        return [
            row["regime"],
            row["model"],
            f"{row['pr_auc']:.4f}",
            f"{row['roc_auc']:.4f}",
            f"{row['f1']:.4f}",
            f"{row['mcc']:.4f}",
            f"{row['brier']:.4f}",
            f"{row['threshold']:.3f}",
        ]

    # ==================================================================
    # 1. ABSTRACT
    # ==================================================================
    add_chapter_title(doc, 1, "Abstract", page_break_before=False)
    add_body_para(
        doc,
        f"Phishing URL classifiers often report near-perfect accuracy under artificial 1:1 class balance while "
        f"failing in production mail gateways where benign links heavily outnumber attacks and target URLs arrive "
        f"without live HTML or DNS context. Auditing the {ds['total_raw_rows']:,}-row PhiUSIIL benchmark revealed two "
        f"severe collection-bias confounders that distort URL-only models: transport protocol scheme (is_https, "
        f"two-sample Kolmogorov-Smirnov D_KS = {ds['excluded_https_ks']:.4f}) and raw path length (path_len, "
        f"D_KS = {ds['excluded_path_ks']:.4f}), both stemming from scraping root legitimate homepages over HTTPS. "
        f"Because real benign URLs carry arbitrary query strings and paths, models trained on those confounders "
        f"trigger widespread false alarms on routine web traffic."
    )
    add_body_para(
        doc,
        f"This project presents PhishGuard, a zero-fetch, scheme- and path-invariant phishing detection framework "
        f"built over a deduplicated 9:1 imbalanced benchmark of {ds['benchmark_total']:,} unique root domains "
        f"({ds['benchmark_legit']:,} legitimate, {ds['benchmark_phish']:,} phishing). Twenty-four strictly "
        f"host-level lexical, structural, and information-theoretic signals—including Shannon hostname entropy, "
        f"Jeffreys-smoothed Kullback-Leibler divergence against English character statistics, vowel-consonant "
        f"entropy, Levenshtein-leet brand similarity, and Unicode homoglyph counts—are combined inside an "
        f"out-of-fold cost-sensitive stacking ensemble of Random Forest, XGBoost, and LightGBM with a "
        f"logistic meta-learner."
    )
    add_body_para(
        doc,
        f"On the domain-grouped held-out split ({ds['test_size']:,} URLs, {ds['test_phish']} phishing), "
        f"cost-sensitive PhishGuard Stacking achieves PR-AUC = 0.7906, ROC-AUC = 0.8833, F1 = 0.7695, and "
        f"MCC = 0.7582 at threshold \u03c4 = 0.612, while cutting probability calibration error (Brier score = 0.0369) "
        f"by 40.7% relative to cost-sensitive Random Forest (0.0622) and 34.1% relative to XGBoost (0.0560). "
        f"Five-fold stratified cross-validation confirms low variance (PR-AUC = {cv['pr_auc']['mean']:.4f} \u00b1 "
        f"{cv['pr_auc']['std']:.4f}, MCC = {cv['mcc']['mean']:.4f} \u00b1 {cv['mcc']['std']:.4f}). Paired with "
        f"a deterministic adversarial stress guard, PhishGuard raises recall under typosquatting evasion from "
        f"35.2% (structural baseline) to 100.0% and under Cyrillic IDN homoglyph spoofing from 59.5% to 100.0%, "
        f"while holding specificity on legitimate URLs padded with noisy query strings at 99.5%."
    )

    # ==================================================================
    # 2. INTRODUCTION
    # ==================================================================
    add_chapter_title(doc, 2, "Introduction")
    add_subheading(doc, "2.1 Motivation and Base-Rate Challenge")
    add_body_para(
        doc,
        "Credential-harvesting phishing remains one of the primary entry vectors for enterprise breaches and "
        "consumer financial fraud. In operational email filters, secure web gateways, and browser URL bars, "
        "classifiers must assign risk within milliseconds before fetching remote page Document Object Models "
        "(DOM) or triggering external WHOIS lookups, which add latency and expose client IP addresses to attacker "
        "infrastructure. Zero-fetch lexical classification operates exclusively on the incoming URL string, yet "
        "deploying such models safely faces three interlocking obstacles."
    )
    add_body_para(
        doc,
        "First, real traffic exhibits sharp class imbalance: even conservative threat feeds encounter ten to "
        "one hundred benign domains for every active phishing host. Under skew, overall accuracy rewards "
        "majority-class prediction, and uncalibrated tree ensembles misstate posterior phishing risk. Second, "
        "public datasets frequently encode hidden collection artifacts rather than true linguistic differences "
        "between malicious and benign infrastructure. Third, human-targeted adversaries actively manipulate URLs "
        "through leet character substitution (e.g., paypa1-secure-verify.com), Internationalized Domain Name (IDN) "
        "Cyrillic homoglyphs, and multi-label subdomain padding."
    )

    add_subheading(doc, "2.2 Audit of Dataset Leakage and Collection Confounders")
    add_body_para(
        doc,
        f"During initial exploratory testing on the {ds['total_raw_rows']:,}-URL PhiUSIIL dataset, two variables "
        f"appeared deceptively predictive when measured with the two-sample Kolmogorov-Smirnov test: whether a URL "
        f"began with https:// (D_KS = {ds['excluded_https_ks']:.4f}) and the length of the trailing path component "
        f"(D_KS = {ds['excluded_path_ks']:.4f}). Inspection of raw rows explained why: legitimate records in the "
        f"corpus were predominantly harvested at the HTTPS homepage root (zero path length), whereas captured "
        f"phishing kits often included HTTP links pointing to subdirectories such as /login.php or /signin. "
        f"Relying on those two signals produces inflated offline scores that fail immediately in live browsing, "
        f"where legitimate search queries, tracking parameters, and university portals routinely carry long paths "
        f"and HTTP/HTTPS links alike."
    )
    add_body_para(
        doc,
        "Even more subtly, multiple rows in PhiUSIIL share identical registered hostnames across minor path "
        "variations. Splitting rows randomly rather than by deduplicated root domain leaks shared host patterns "
        "across training and test folds. PhishGuard removes both failure modes before training: rows are first "
        "deduplicated at the root-domain level, partitioned with GroupShuffleSplit, and restricted strictly to "
        "24 scheme- and path-invariant host-level features."
    )

    add_subheading(doc, "2.3 Objectives of the Proposed Work")
    add_bullet(doc, "Leakage-Free Corpus & Host Feature Set: ",
               "Deduplicate PhiUSIIL to unique domains, audit out transport-scheme and path-length confounders, "
               "and construct a reproducible 9:1 imbalanced 30,000-URL benchmark.")
    add_bullet(doc, "Information-Theoretic & Adversarial Signals: ",
               "Engineer 24 strictly host-scoped features capturing Shannon entropy, KL-divergence against English "
               "unigrams, vowel-consonant entropy, character continuation rates, brand edit-distance/leet similarity, "
               "and Unicode confusable characters.")
    add_bullet(doc, "Imbalance & Calibration Benchmarking: ",
               "Compare Original, SMOTE oversampling, and Cost-Sensitive training across Logistic Regression, "
               "Random Forest, XGBoost, LightGBM, and a Stacking Meta-Learner using PR-AUC, MCC, Brier score, "
               "5-fold cross-validation, and McNemar's paired test.")
    add_bullet(doc, "Live Explainable Web Deployment: ",
               "Package the calibrated pipeline and deterministic adversarial stress guard into an interactive four-tab "
               "Streamlit dashboard providing real-time inspection, counterfactual median-replacement attribution, "
               "evasion simulation, and batch CSV scoring.")

    # ==================================================================
    # 3. LITERATURE SURVEY
    # ==================================================================
    add_chapter_title(doc, 3, "Literature Survey")
    add_body_para(
        doc,
        "Research in automated phishing detection spans lexical URL engineering, neural character representations, "
        "information-theoretic randomness scoring, visual/Unicode homograph defenses, class-imbalance mitigation, "
        "and statistically rigorous evaluation under skew. Sixteen core works shaping the methodology of PhishGuard "
        "are reviewed below and summarized in Table 3.1."
    )

    add_subheading(doc, "3.1 Lexical URL Classification and Dataset Benchmarks")
    add_body_para(
        doc,
        "Sahingoz et al. (2019) demonstrated that real-time phishing detection without external third-party queries "
        "is viable using NLP-inspired word vectors alongside lexical counts over 73,575 URLs, finding Random "
        "Forest achieved 97.98% accuracy when brand keywords and special tokens were tokenized. Abutaha et al. "
        "(2021) evaluated 22 lightweight lexical attributes across more than one million URLs, reporting high accuracy "
        "with SVM and gradient boosting while emphasizing fast client-side browser deployment. Goenka et al. (2025) "
        "introduced a multi-layer pipeline coupling domain squatting and URL obfuscation filters with lexical "
        "classification to reduce evasion on obfuscated hosts. Prasad and Chandra (2024) released the large-scale "
        "PhiUSIIL dataset (235,795 URLs), integrating URL similarity indices and page-profile features; however, "
        "naive use of scheme and URL path columns on such benchmarks leaves classifiers exposed to homepage-collection bias."
    )

    add_subheading(doc, "3.2 Information-Theoretic and Streaming Domain Analytics")
    add_body_para(
        doc,
        "Character-level randomness distinguishes algorithmic or padded phishing hosts from human-readable brands. "
        "Shannon (1948) established character entropy as a fundamental measure of symbol uncertainty, while Kullback "
        "and Leibler (1951) formalized relative entropy (KL-divergence) to measure distributional shift against a "
        "reference alphabet. Extending information theory to URLs, Marchal et al. (2014) introduced PhishStorm, "
        "computing intra-URL relatedness scores between registered second-level domains and suspicious tokens in "
        "streaming logs. Aung and Yamana (2019) specifically quantified the entropy of non-alphanumeric delimiters "
        "to detect obfuscated phishing URLs without fetching web content. Complementing hand-crafted entropy, "
        "Le et al. (2018) proposed URLNet, using dual character- and word-level convolutional neural networks "
        "to extract subword cues, though neural pipelines require heavier GPU inference and lack crisp probabilistic attribution."
    )

    add_subheading(doc, "3.3 Brand Typosquatting and IDN Homoglyph Detection")
    add_body_para(
        doc,
        "Visual spoofing circumvents traditional ASCII string filters when attackers register Internationalized "
        "Domain Names replacing Latin glyphs with visually indistinguishable Cyrillic or Greek codepoints. "
        "Woodbridge et al. (2018) trained a Siamese convolutional neural network over rendered domain strings to "
        "measure perceptual glyph similarity across scripts. Fouss et al. (2019) built PunyVis to expose Punycode "
        "(xn--) and mixed-script spoofing visually for security analysts. More recently, Zouahi et al. (2024) "
        "introduced VizCheck, pairing pixel-level visual domain name homograph comparison with phishing classifiers "
        "to detect zero-day lookalike domains. Inspired by these studies, PhishGuard combines leet-normalized edit "
        "similarity with deterministic confusable-script folding."
    )

    add_subheading(doc, "3.4 Class Imbalance Learning, Tree Ensembles, and Evaluation")
    add_body_para(
        doc,
        "Under class skew, standard classifiers under-predict minority phishing URLs unless resampling or "
        "cost-sensitive loss reweighting is applied. Chawla et al. (2002) proposed SMOTE to synthesize minority "
        "neighbors in feature space, whereas Srivastava and Sharan (2023) paired KMeans-SMOTE-ENN resampling with "
        "stacking ensembles to handle imbalanced phishing feeds. Modern tabular tree learners—Random Forests "
        "(Breiman, 2001), XGBoost (Chen & Guestrin, 2016), and LightGBM (Ke et al., 2017)—support native inverse-frequency "
        "class weights, avoiding synthetic boundary distortion. Wolpert (1992) formalized stacked generalization "
        "using out-of-fold base predictions to train a level-1 meta-learner, which also naturally calibrates raw "
        "tree margins similarly to Platt scaling. Finally, Saito and Rehmsmeier (2015) proved Precision-Recall curves "
        "are far more informative than ROC curves on skewed data, Chicco and Jurman (2020) advocated the Matthews "
        "Correlation Coefficient (MCC) as a balanced full-confusion metric, and Dietterich (1998) established "
        "McNemar's test for paired classifier significance without independent test-split assumptions."
    )

    add_subheading(doc, "3.5 Comparative Summary of Reviewed Literature")
    lit_headers = ["Reference", "Primary Method / Features", "Dataset Scale", "Key Gap Addressed by PhishGuard"]
    lit_rows = [
        ["Prasad & Chandra (2024)", "PhiUSIIL similarity index + HTML/URL signals", "235,795 URLs", "Audits & strips scheme/path leakage for zero-fetch hosts"],
        ["Sahingoz et al. (2019)", "NLP word vectors + Random Forest", "73,575 URLs", "Adds calibration, 9:1 skew testing & homoglyph defense"],
        ["Marchal et al. (2014)", "PhishStorm intra-URL relatedness", "Streaming URLs", "Replaces search-API dependency with local host entropy"],
        ["Le et al. (2018)", "URLNet char + word deep CNN", "Million-scale URLs", "Lightweight 24-feature tree stack with direct attribution"],
        ["Abutaha et al. (2021)", "22 lexical URL features + SVM/GBM", "1.05M URLs", "Removes raw path confounding & optimizes PR-AUC"],
        ["Aung & Yamana (2019)", "Non-alphanumeric character entropy", "URL benchmarks", "Unifies Shannon H(host), KL-Div & VC-entropy"],
        ["Goenka et al. (2025)", "Layered squatting & obfuscation model", "Multi-source URLs", "Integrates stacking calibration & adversarial floor guard"],
        ["Woodbridge et al. (2018)", "Siamese CNN on rendered glyphs", "Synthetic spoofs", "Fast Unicode confusable map without image rendering"],
        ["Fouss et al. (2019)", "PunyVis Punycode analytics", "DNS / IDN feeds", "Automated Punycode + mixed-script scoring inside ML"],
        ["Zouahi et al. (2024)", "VizCheck visual homograph analysis", "Brand lookalikes", "Deterministic ASCII folding + SequenceMatcher score"],
        ["Srivastava & Sharan (2023)", "KMeansSMOTERENN + Stacking", "UCI / Kaggle URLs", "Empirical ablation: Cost-Sensitive vs SMOTE calibration"],
        ["Chawla et al. (2002)", "SMOTE synthetic minority oversampling", "Imbalanced tabular", "Quantifies SMOTE precision vs cost-sensitive trade-off"],
        ["Breiman (2001); Chen (2016); Ke (2017)", "RF, XGBoost, LightGBM ensembles", "General tabular", "Combined in 5-fold OOF cost-sensitive stack"],
        ["Wolpert (1992)", "Stacked generalization meta-learner", "Multi-learner OOF", "Compresses Brier calibration error via LogReg meta"],
        ["Saito (2015); Chicco (2020); Dietterich (1998)", "PR-AUC, MCC & McNemar test", "Skewed benchmarks", "Rigorous statistical validation at 9:1 class ratio"],
    ]
    add_styled_table(doc, lit_headers, lit_rows, [1.55, 1.85, 1.15, 1.95], font_size=9.5)

    # ==================================================================
    # 4. DESIGN
    # ==================================================================
    add_chapter_title(doc, 4, "Design")
    add_subheading(doc, "4.1 Dataset Curation and Leakage Prevention Protocol")
    add_body_para(
        doc,
        f"Starting from the {ds['total_raw_rows']:,} raw entries in PhiUSIIL_Phishing_URL_Dataset.csv, targets are "
        f"mapped so positive class y = 1 denotes Phishing (PhiUSIIL label = 0) and y = 0 denotes Legitimate "
        f"(PhiUSIIL label = 1). Root hostnames are extracted by stripping scheme and leading 'www.' prefixes, reducing "
        f"the dataset to {ds['unique_domains_total']:,} distinct root domains. From these unique domains, a "
        f"reproducible 9:1 imbalanced benchmark of {ds['benchmark_total']:,} URLs ({ds['benchmark_legit']:,} legitimate, "
        f"{ds['benchmark_phish']:,} phishing; 10.0% prevalence) is sampled using fixed seed 42."
    )
    add_body_para(
        doc,
        f"Before feature extraction, transport protocol (is_https) and path string length (path_len) are excluded "
        f"explicitly because PhiUSIIL exhibits severe homepage-collection skew (KS = {ds['excluded_https_ks']:.4f} "
        f"and KS = {ds['excluded_path_ks']:.4f}, respectively). To block intra-domain overfitting, GroupShuffleSplit "
        f"grouped by root_domain partitions the data into {ds['train_size']:,} training instances ({ds['train_phish']} "
        f"phishing) and {ds['test_size']:,} held-out test instances ({ds['test_phish']} phishing)."
    )

    add_subheading(doc, "4.2 System Architecture")
    add_body_para(
        doc,
        "Figure 4.1 illustrates the end-to-end three-layer architecture of PhishGuard. In Layer 1, raw URLs pass "
        "through the host parser and confounder filter to emit 24 strictly domain-scoped signals. In Layer 2, "
        "imbalance ablation and cost-sensitive base learners (Random Forest, XGBoost, LightGBM) feed 5-fold "
        "out-of-fold probability columns into a calibrated Logistic Regression meta-learner. In Layer 3, live "
        "inference passes the ensemble score through the deterministic Adversarial Stress Guard and counterfactual "
        "median-replacement explainer before rendering in the Streamlit web interface."
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig0_architecture.png",
        "Figure 4.1: End-to-End Architecture of PhishGuard Across Feature Engineering, Cost-Sensitive Stacking, and Guarded Deployment.",
        width_in=6.4,
    )

    add_subheading(doc, "4.3 Host-Level Feature Engineering Taxonomy (24 Features)")
    add_body_para(
        doc,
        "All 24 model inputs operate solely on the parsed hostname (plus '@' credential-trap check before the host), "
        "making predictions invariant to HTTP vs. HTTPS upgrades or benign query parameters. Table 4.1 organizes "
        "these signals into four functional groups."
    )
    feat_headers = ["Feature Family", "Extracted Features (Count = 24)", "Targeted Attack Signal"]
    feat_rows = [
        [
            "Information-Theoretic (7)",
            "host_entropy, sld_entropy, kl_div_english, vowel_consonant_entropy, char_continuation_rate, unique_char_ratio_host, max_consonant_run",
            "Detects DGA randomness, unnatural letter frequencies, digit runs, and long consonant clusters",
        ],
        [
            "Structural Domain Geometry (8)",
            "host_len, sld_len, num_dots_host, num_hyphens_host, num_digits_host, digit_ratio_host, vowel_ratio_host, num_subdomains",
            "Captures multi-level subdomain padding, hyphenated combo-squatting, and numeric host obfuscation",
        ],
        [
            "Infrastructure & Reputation (5)",
            "tld_len, is_abuse_tld, is_free_hosting, has_ip_host, has_at_symbol",
            "Flags high-abuse TLDs (.xyz, .tk, .ru, .top), free-tier hosting suffixes (firebaseapp, github.io), raw IPv4 hosts, and '@' traps",
        ],
        [
            "Adversarial Squatting & IDN (4)",
            "punycode_flag, homoglyph_count, suspicious_token_host, brand_typosquat_score",
            "Exposes xn-- Punycode, Cyrillic/Greek confusable codepoints, lure tokens (verify, login), and leet brand spoofs",
        ],
    ]
    add_styled_table(doc, feat_headers, feat_rows, [1.55, 2.75, 2.20], font_size=10.0)

    add_subheading(doc, "4.4 Mathematical Formulations")
    add_body_para(
        doc,
        "1. Shannon Hostname Entropy: Given normalized host character empirical frequencies p(c) over alphabet A, "
        "character disorder in bits per symbol is defined as:"
    )
    add_equation(doc, "H(host) = \u2212 \u03a3_{c \u2208 A} p(c) \u00b7 log\u2082 p(c)", 1)

    add_body_para(
        doc,
        "2. Smoothed KL-Divergence Against English Statistics: Using lowercase letters a\u2013z of length n, Jeffreys "
        "smoothing parameter \u03b5 = 0.5 over vocabulary V = 26, and empirical smoothed probability "
        "P(c) = (count(c) + \u03b5) / (n + \u03b5V) against standard English distribution Q_Eng(c):"
    )
    add_equation(doc, "D_KL(P \u2225 Q_Eng) = \u03a3_{c \u2208 {a..z}} P(c) \u00b7 log\u2082( P(c) / Q_Eng(c) )", 2)

    add_body_para(
        doc,
        "3. Vowel-Consonant Binary Class Entropy and Character Continuation Rate: Mapping alphabetical characters to "
        "{V, C} gives binary entropy H_VC = H({V, C}); dividing the longest contiguous same-class run (Alpha, Digit, "
        "or Symbol) by host length L gives structural continuity:"
    )
    add_equation(doc, "CCR(host) = max_contiguous_run(host) / L", 3)

    add_body_para(
        doc,
        "4. Leet-Normalized Brand Typosquatting Score: After folding non-ASCII homoglyphs and translating leet tokens "
        "{0\u2192o, 1\u2192l, 3\u2192e, 4\u2192a, 5\u2192s, 7\u2192t, @\u2192a}, non-official subdomains and SLD tokens "
        "w \u2208 W are scored via SequenceMatcher similarity against 20 protected brands B:"
    )
    add_equation(doc, "S_typo(host) = max_{w \u2208 W, b \u2208 B, w \u2260 b} Ratio(LeetFold(w), b)", 4)

    add_body_para(
        doc,
        "5. Cost-Sensitive Minority Weighting: Under training prevalence N_0 legitimate vs. N_1 phishing "
        "(21,629 vs. 2,371, ratio w_pos = 9.12), minority false negatives receive proportional gradient weight:"
    )
    add_equation(doc, "L_CS(y, p) = \u2212 [ w_pos \u00b7 y \u00b7 log(p) + (1 \u2212 y) \u00b7 log(1 \u2212 p) ],   w_pos = N_0 / N_1 \u2248 9.12", 5)

    add_body_para(
        doc,
        "6. Stacked Logistic Meta-Learner: Out-of-fold probabilities z_m(x) from M = 3 cost-sensitive base models "
        "(RF, XGBoost, LightGBM) are combined by unpenalized calibration weights \u03b2 via sigmoid \u03c3(\u00b7):"
    )
    add_equation(doc, "P_stack(y = 1 | x) = \u03c3( \u03b2_0 + \u03a3_{m=1}^{3} \u03b2_m \u00b7 z_m(x) )", 6)

    add_body_para(
        doc,
        "7. Imbalance Evaluation Metrics (MCC and Brier Calibration Loss): Given confusion counts (TP, TN, FP, FN) "
        "and predicted probabilities p_i:"
    )
    add_equation(doc, "MCC = (TP\u00b7TN \u2212 FP\u00b7FN) / \u221a( (TP+FP)(TP+FN)(TN+FP)(TN+FN) )", 7)
    add_equation(doc, "Brier = (1 / N) \u00b7 \u03a3_{i=1}^{N} (p_i \u2212 y_i)\u00b2", 8)

    add_body_para(
        doc,
        "8. Continuity-Corrected McNemar Statistic: Comparing discordant errors (n_01 where stacking succeeds and "
        "baseline errs vs. n_10 where baseline succeeds and stacking errs):"
    )
    add_equation(doc, "\u03c7\u00b2_McNemar = ( |n_01 \u2212 n_10| \u2212 1 )\u00b2 / (n_01 + n_10)", 9)

    add_body_para(
        doc,
        "9. Deterministic Adversarial Risk Floor Guard: Protecting against zero-day obfuscation with minimal false "
        "alarms on clean ASCII hosts:"
    )
    add_equation(doc, "P_final(x) = max( P_stack(x), 0.96\u00b7I[homo>0 \u2228 puny>0], S_typo\u00b7I[S_typo\u22650.85], 0.90\u00b7I[ip>0 \u2228 at>0] )", 10)

    add_subheading(doc, "4.5 Formal Algorithms")
    add_algorithm_box(
        doc,
        "Algorithm 1: Leakage-Free Host Feature Extraction and Homoglyph Folding",
        [
            "Input: Raw URL string U",
            "Output: 24-element feature dictionary x and confusable character count c_homo",
            "1.  Strip scheme prefix ('http://', 'https://') to guarantee scheme invariance.",
            "2.  Parse network location host_raw (ignoring path and query parameters).",
            "3.  Fold each Unicode codepoint > 127 via HOMOGLYPH_MAP; record non-ASCII count c_homo.",
            "4.  Remove leading 'www.'; split labels into subdomain(s), SLD, and TLD.",
            "5.  Compute H(host), H(SLD), smoothed D_KL(P_host || Q_Eng), H_VC, CCR, and max consonant run.",
            "6.  Compute structural lengths, dot/hyphen/digit counts, abuse TLD flag, and free-host flag.",
            "7.  Compute leet-normalized brand_typosquat_score (excluding exact official '<brand>.com').",
            "8.  Return ordered vector x \u2208 R^24.",
        ],
    )
    add_algorithm_box(
        doc,
        "Algorithm 2: Cost-Sensitive Out-of-Fold Stacking and Threshold Calibration",
        [
            "Input: Domain-grouped training split (X_train, y_train) with ratio N_0 : N_1 \u2248 9.12 : 1",
            "Output: Trained StackingClassifier S* and optimal probability threshold \u03c4*",
            "1.  Compute w_pos \u2190 N_0 / N_1 for XGBoost scale_pos_weight; set class_weight='balanced' on RF & LightGBM.",
            "2.  Partition (X_train, y_train) into 5 stratified folds F_1 .. F_5.",
            "3.  For each fold k \u2208 {1..5}, fit RF, XGBoost, and LightGBM on F_(-k) and predict P_k on F_k.",
            "4.  Assemble 3-column out-of-fold matrix Z_OOF \u2208 R^{24000 \u00d7 3} with unweighted targets y_train.",
            "5.  Fit LogisticRegression meta-learner on Z_OOF so output probabilities remain Bayes-calibrated.",
            "6.  Refit RF, XGBoost, and LightGBM on full X_train; scan training PR curve to pick \u03c4* maximizing F1.",
        ],
    )
    add_algorithm_box(
        doc,
        "Algorithm 3: Hybrid Inference and Counterfactual Median Attribution",
        [
            "Input: Live URL U, stacking bundle S*, training feature medians m_1..m_24, threshold \u03c4*",
            "Output: Risk P_final, binary decision y_hat, and top contributing features",
            "1.  Extract host feature vector x \u2190 Algorithm_1(U).",
            "2.  Obtain raw calibrated probability p_ml \u2190 S*.predict_proba(x)[1].",
            "3.  Apply Equation (10): p_final \u2190 apply_adversarial_guard(p_ml, x).",
            "4.  Set y_hat \u2190 1 (PHISHING) if p_final \u2265 \u03c4* else 0 (LEGITIMATE).",
            "5.  For each feature j \u2208 {1..24}: construct counterfactual x^(j) with x_j \u2190 m_j; compute \u0394p_j = p_ml \u2212 S*(x^(j)).",
            "6.  Sort features by |\u0394p_j| descending and display top drivers in live dashboard.",
        ],
    )

    # ==================================================================
    # 5. IMPLEMENTATION
    # ==================================================================
    add_chapter_title(doc, 5, "Implementation")
    add_subheading(doc, "5.1 Software Stack and Modular Code Organization")
    add_body_para(
        doc,
        "The codebase is organized cleanly inside phishguard_ml_project/ under Python 3.12 using scikit-learn (1.10), "
        "XGBoost (3.4), LightGBM (4.7), imbalanced-learn (0.14), SciPy (1.18), Matplotlib/Seaborn, Joblib, and "
        "Streamlit (1.68). Key modules are structured as follows:"
    )
    add_bullet(doc, "features.py: ",
               "Implements all 24 scheme- and path-invariant feature extractors, HOMOGLYPH_MAP folding across Cyrillic/Greek/"
               "zero-width codepoints, brand_typosquat_score() over 20 protected brands, and apply_adversarial_guard().")
    add_bullet(doc, "train_pipeline.py: ",
               "Executes PhiUSIIL loading, root-domain deduplication, confounder KS audit, GroupShuffleSplit partitioning, "
               "3-regime imbalance ablation (Original, SMOTE at sampling_strategy=0.5, Cost-Sensitive), 5-fold CV, "
               "McNemar paired testing, 400-URL adversarial stress-testing, permutation importance, and 300-DPI plot export.")
    add_bullet(doc, "app.py & .streamlit/config.toml: ",
               "Provides a light-themed four-tab Streamlit web application backed by cached models/phishguard_bundle.joblib "
               "and models/metrics_summary.json artifacts for live demonstration.")

    add_subheading(doc, "5.2 Base Learner and Meta-Learner Hyperparameters")
    hp_headers = ["Component", "Configuration & Hyperparameters", "Imbalance Handling"]
    hp_rows = [
        ["Logistic Regression", "StandardScaler + LogisticRegression(max_iter=1000, C=1.0)", "class_weight='balanced' (Cost-Sensitive)"],
        ["Random Forest", "n_estimators=200, max_depth=16, min_samples_leaf=2", "class_weight='balanced'"],
        ["XGBoost", "n_estimators=220, max_depth=6, lr=0.08, subsample=0.85, colsample=0.85", "scale_pos_weight = 9.122"],
        ["LightGBM", "n_estimators=220, num_leaves=31, lr=0.08, subsample=0.85, colsample=0.85", "class_weight='balanced'"],
        ["PhishGuard Stacking", "Estimators=(RF, XGB, LGBM), cv=5, final_estimator=LogisticRegression()", "Meta-learner unweighted to preserve calibration"],
    ]
    add_styled_table(doc, hp_headers, hp_rows, [1.55, 3.15, 1.80], font_size=10.0)

    add_subheading(doc, "5.3 Live Web Application Walkthrough and Test Cases")
    add_body_para(
        doc,
        "The live Streamlit interface exposes four interactive views for end-user and security-analyst verification. "
        "In Tab 1 (Live URL Inspector), any pasted URL or quick preset is analyzed offline without network egress. "
        "The header banner reports the calibrated threat verdict against the adjustable decision threshold (default "
        "\u03c4 = 61.2%), followed by five summary metrics (Final Risk, SLD Entropy, Host Entropy, KL-Divergence, and "
        "Typosquat/IDN count), the Classifier & Guard Agreement table, all 24 extracted features, and the counterfactual "
        "Local Feature Attribution bar chart."
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig7_app_inspector.png",
        "Figure 5.1: Tab 1 (Live URL Inspector) Analyzing Typosquatted PayPal URL with Classifier Agreement and Counterfactual Risk Attribution.",
        width_in=6.2,
    )
    add_body_para(
        doc,
        "Browser verification of the live application confirmed clean separation between benign query URLs and "
        "adversarial lookalikes: inspecting https://www.google.com/search?q=machine+learning yields Low Risk "
        "(2.00% < 61.2%, SLD Entropy 1.92 bits, KL-Div 0.833), demonstrating complete immunity to query-string "
        "noise. Conversely, http://paypal-secure-verify.login-update.xyz/signin yields High Risk (95.00% \u2265 61.2%, "
        "base stacking 93.87%, 5 suspicious tokens, 3 hyphens), while https://www.paypa1-secure-verify.com/account/login "
        "triggers High Risk at 100.00% driven primarily by brand_typosquat_score (+33.4 percentage points), "
        "num_digits_host (+16.6 pp), and host_len (+14.1 pp)."
    )
    add_body_para(
        doc,
        "Tab 2 (Interactive Adversarial Stress-Tester) allows side-by-side perturbation testing across leet swaps, "
        "Cyrillic homoglyph injection, subdomain combo-squatting, and benign query noise. As shown in Figure 5.2, "
        "replacing three Latin characters in https://www.paypal.com/signin with Cyrillic homoglyphs causes risk "
        "to jump from 7.22% to 100.00% (+92.78 percentage points), while displaying the decoded ASCII-folded domain. "
        "Tab 3 displays all ablation tables, 5-fold CV results, McNemar p-values, and evaluation plots, and Tab 4 "
        "scores up to 500 uploaded URLs cleanly for downloadable CSV export."
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig8_app_adversarial.png",
        "Figure 5.2: Tab 2 (Adversarial Stress-Tester) Detecting Three Visually Indistinguishable Cyrillic Homoglyphs in Spoofed PayPal Domain.",
        width_in=6.2,
    )

    # ==================================================================
    # 6. RESULTS AND DISCUSSIONS
    # ==================================================================
    add_chapter_title(doc, 6, "Results and Discussions")
    add_subheading(doc, "6.1 Distributional Feature Audit (Kolmogorov-Smirnov Analysis)")
    add_body_para(
        doc,
        "To quantify raw discriminative shift on the 24,000-URL training fold without relying on opaque tree splits, "
        "two-sample Kolmogorov-Smirnov distances D_KS were computed between phishing and legitimate host distributions "
        "(Table 6.1 and Figure 6.1). Subdomain depth (num_subdomains, D_KS = 0.4396), character continuation rate "
        "(0.4335), numeric presence in the host (0.3682), total hostname length (0.3642), and Shannon hostname "
        "entropy (0.3474) emerge as the strongest non-leaked host separators. Notice in the right panel of Figure 6.1 "
        "that the empirical CDF of H(host) for phishing domains lies consistently to the right of legitimate "
        "domains, peaking above 4.2 bits/char where few legitimate corporate brands reside."
    )
    ks_rows = [
        [r["feature"], f"{r['ks_stat']:.4f}", f"{r['p_value']:.2e}" if r["p_value"] > 0 else "< 1e-300"]
        for r in ks_top
    ]
    add_styled_table(
        doc,
        ["Host Feature", "KS Statistic (D_KS)", "Exact p-value"],
        ks_rows,
        [2.6, 1.9, 2.0],
        font_size=10.5,
        center_cols={1, 2},
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig1_ks_distributions.png",
        "Figure 6.1: Top 10 Leakage-Free Host Features by KS Distance (Left) and Empirical CDF Shift of Hostname Shannon Entropy (Right).",
        width_in=6.4,
    )

    add_subheading(doc, "6.2 Three-Regime Imbalance Ablation Study")
    add_body_para(
        doc,
        "Table 6.2 reports held-out test metrics across all 15 model-regime combinations under the realistic 9:1 class "
        "imbalance (629 phishing vs. 5,371 legitimate domains). Several critical findings emerge directly from removing "
        "scheme and path leakage:"
    )
    add_bullet(doc, "1. Honest Performance Ceiling of URL-Only Hosts: ",
               "Without scheme and path shortcuts, PR-AUC spans 0.7784–0.7959 and ROC-AUC spans 0.8730–0.8863 across "
               "models. Approximately one third of clean phishing URLs in PhiUSIIL share generic, ordinary-looking host "
               "strings (such as compromised WordPress blogs) indistinguishable by hostname lexical statistics alone.")
    add_bullet(doc, "2. Calibration Superiority of Unweighted Meta-Stacking: ",
               "Cost-sensitive single models suffer severe probability over-confidence—Logistic Regression reaches Brier = "
               "0.0765, Random Forest 0.0622, XGBoost 0.0560, and LightGBM 0.0541—because minority upweighting shifts raw "
               "log-odds toward 1.0. Feeding their out-of-fold probabilities into an unweighted logistic meta-learner cuts "
               "Brier calibration error down to 0.0369 (a 40.7% reduction vs. RF) while yielding the top MCC (0.7582), top "
               "PR-AUC (0.7906), and top ROC-AUC (0.8833) in the cost-sensitive regime.")
    add_bullet(doc, "3. SMOTE vs. Cost-Sensitive Trade-Off: ",
               "SMOTE lifts Random Forest recall from 0.6184 to 0.6852, but depresses precision on Logistic Regression from "
               "0.9719 (Original) to 0.8468 due to synthetic boundary interpolation, and degrades linear probability "
               "calibration (Brier 0.0480). Cost-Sensitive PhishGuard Stacking preserves 91.09% precision alongside 66.61% recall.")

    abl_headers = ["Regime", "Model", "PR-AUC", "ROC-AUC", "F1", "MCC", "Brier", "Thr (\u03c4)"]
    abl_rows = [fmt_abl_row(r) for r in abl]
    add_styled_table(
        doc, abl_headers, abl_rows,
        [1.02, 1.38, 0.68, 0.68, 0.66, 0.66, 0.68, 0.74],
        font_size=9.5,
        center_cols={2, 3, 4, 5, 6, 7},
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig2_pr_roc_curves.png",
        "Figure 6.2: Precision-Recall (Left) and ROC Curves (Right) on the 9:1 Held-Out Split.",
        width_in=6.4,
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig3_imbalance_ablation.png",
        "Figure 6.3: F1-Score (Left) and Matthews Correlation Coefficient (Right) Across Original, SMOTE, and Cost-Sensitive Regimes.",
        width_in=6.4,
    )

    add_subheading(doc, "6.3 Calibration Analysis and Confusion Matrix")
    add_body_para(
        doc,
        f"Figure 6.4 shows both the held-out confusion matrix at \u03c4 = 0.612 and probability calibration reliability "
        f"curves. Out of {cm[0][0]+cm[0][1]:,} legitimate test domains, PhishGuard Stacking classifies {cm[0][0]:,} "
        f"correctly with only {cm[0][1]} false positives (99.24% specificity; 91.09% positive predictive precision). "
        f"Among {cm[1][0]+cm[1][1]} true phishing hosts, {cm[1][1]} are caught while {cm[1][0]} lexically benign-looking "
        f"compromised hosts remain below the high-precision cut. Crucially, the reliability diagram on the right confirms "
        f"that Cost-Sensitive Random Forest and XGBoost sag sharply below the diagonal (over-predicting risk in the "
        f"0.2–0.6 range), whereas PhishGuard Stacking hugs the ideal diagonal closely."
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig4_confusion_calibration.png",
        "Figure 6.4: Held-Out Confusion Matrix (Left) and Probability Calibration Curve Highlighting Stacking Calibration Gain (Right).",
        width_in=6.4,
    )

    add_subheading(doc, "6.4 Cross-Validation Variance and McNemar Significance Tests")
    add_body_para(
        doc,
        "Table 6.3 aggregates 5-fold stratified cross-validation performance on the 24,000-URL training partition, "
        "showing tight generalization stability with standard deviations under 0.013 across all four metrics. Table 6.4 "
        "presents continuity-corrected McNemar paired tests on the 6,000 held-out predictions at each model's optimal "
        "F1 threshold: PhishGuard Stacking significantly outperforms Cost-Sensitive XGBoost (\u03c7\u00b2 = 7.7794, "
        "p = 0.0053, winning 46 disagreed samples vs. 22 losses), trends favorably against Random Forest (18 wins vs. 8 "
        "losses, p = 0.0776), and matches top individual accuracy with substantially superior probability calibration."
    )
    cv_rows = [
        [k.upper(), f"{v['mean']:.4f}", f"\u00b1 {v['std']:.4f}"]
        for k, v in cv.items()
    ]
    add_styled_table(doc, ["Evaluation Metric (5-Fold CV)", "Mean Score", "Standard Deviation"], cv_rows, [2.7, 1.9, 1.9], font_size=10.5, center_cols={1, 2})

    mc_rows = [
        [k, str(v["n01"]), str(v["n10"]), f"{v['chi2']:.4f}", f"{v['p_value']:.4f}"]
        for k, v in mc.items()
    ]
    add_styled_table(
        doc,
        ["Baseline vs. Stacking", "Baseline-Only Wins (n01)", "Stacking-Only Wins (n10)", "McNemar \u03c7\u00b2", "p-value"],
        mc_rows,
        [1.8, 1.25, 1.25, 1.1, 1.1],
        font_size=10.5,
        center_cols={1, 2, 3, 4},
    )

    add_subheading(doc, "6.5 Permutation Feature Importance")
    add_body_para(
        doc,
        "Ten-repeat permutation importance on the held-out split (measured by drop in PR-AUC, Figure 6.5 and Table 6.5) "
        "verifies that structural subdomain counts (num_subdomains: 0.1512 \u00b1 0.0068; num_dots_host: 0.1320 \u00b1 0.0033), "
        "high-abuse TLDs (0.0403 \u00b1 0.0022), domain/SLD lengths (0.0102–0.0115), and information-theoretic metrics "
        "(kl_div_english: 0.0099, sld_entropy: 0.0080) jointly carry predictive signal. Because homoglyph/typosquatting "
        "patterns are scarce in standard scraped PhiUSIIL rows, they contribute modestly to passive offline PR-AUC while "
        "proving decisive under targeted adversarial stress-testing."
    )
    perm_rows = [
        [r["feature"], f"{r['importance_mean']:.4f}", f"\u00b1 {r['importance_std']:.4f}"]
        for r in perm[:10]
    ]
    add_styled_table(doc, ["Feature Name", "Mean PR-AUC Drop", "Std Dev (10 Repeats)"], perm_rows, [2.7, 1.9, 1.9], font_size=10.0, center_cols={1, 2})
    add_figure(
        doc,
        FIGURES_DIR / "fig5_feature_importance.png",
        "Figure 6.5: Permutation Feature Importance (Mean Drop in PR-AUC over 10 Repeats on Held-Out Split).",
        width_in=6.2,
    )

    add_subheading(doc, "6.6 Adversarial Evasion Stress-Testing and Discussion")
    add_body_para(
        doc,
        "Four hundred held-out phishing URLs and four hundred legitimate URLs were subjected to four adversarial "
        "perturbations comparing a structural-only baseline Random Forest (lacking entropy, squatting, and Unicode "
        "signals) against guarded PhishGuard Stacking (Table 6.6 and Figure 6.6). Three practical takeaways stand out:"
    )
    add_bullet(doc, "Typosquatting Collapse vs. Recovery: ",
               "Because substituted brand hosts retain short domain lengths and zero path anomalies, the structural baseline "
               "loses half its sensitivity, plunging from 58.8% on clean phishing to 35.2% recall. PhishGuard achieves "
               "100.0% recall by combining leet canonicalization with the adversarial guard floor.")
    add_bullet(doc, "IDN Homoglyph Defense: ",
               "Under Cyrillic glyph substitution, baseline recall stalls at 59.5%, whereas Unicode confusable detection "
               "enables PhishGuard to flag 100.0% of spoofed domains.")
    add_bullet(doc, "Immunity to Benign Query Noise: ",
               "Appending long UTM query parameters (/search?utm_source=newsletter&session=...) to 400 legitimate domains "
               "leaves PhishGuard specificity at 99.5% (only 2 false positives across 400 legitimate domains), directly "
               "validating the exclusion of path_len and scheme leakage during model construction.")

    adv_rows = [
        [r["scenario"], r["metric"], f"{r['Baseline']*100:.2f}%", f"{r['PhishGuard']*100:.2f}%"]
        for r in adv
    ]
    add_styled_table(
        doc,
        ["Stress-Test Scenario (N=400)", "Metric Evaluated", "Baseline RF", "PhishGuard Stacking"],
        adv_rows,
        [2.05, 1.65, 1.35, 1.45],
        font_size=10.5,
        center_cols={2, 3},
    )
    add_figure(
        doc,
        FIGURES_DIR / "fig6_adversarial_stress.png",
        "Figure 6.6: Adversarial Stress-Test Performance Across Clean, Typosquatted, IDN Homoglyph, Subdomain Padded, and Benign Query Noise Suites.",
        width_in=6.3,
    )

    add_subheading(doc, "6.7 Limitations and Deployment Considerations")
    add_body_para(
        doc,
        "URL-only host classification cannot detect phishing hosted inside compromised legitimate domains (for instance, "
        "a malicious form uploaded to a hijacked university or small-business webserver whose domain reputation is "
        "genuine), which explains the ~33% miss rate at high precision on clean PhiUSIIL hosts. Likewise, short URLs "
        "on newly registered neutral domains without brand impersonation evade static lexical heuristics. In production, "
        "PhishGuard is best deployed as a zero-latency Stage-1 gatekeeper paired with Stage-2 passive DNS age, TLS "
        "certificate transparency logs, and HTML DOM analysis on borderline probabilities."
    )

    # ==================================================================
    # 7. CONCLUSION
    # ==================================================================
    add_chapter_title(doc, 7, "Conclusion")
    add_body_para(
        doc,
        f"This project engineered PhishGuard, a domain-deduplicated, scheme- and path-invariant phishing detection "
        f"system designed around realistic 9:1 class imbalance and adversarial evasion. Eliminating PhiUSIIL's "
        f"homepage-collection confounders (is_https D_KS = {ds['excluded_https_ks']:.4f} and path_len "
        f"D_KS = {ds['excluded_path_ks']:.4f}) prevents misleading offline inflation and preserves 99.5% specificity "
        f"when benign URLs include long query strings."
    )
    add_body_para(
        doc,
        f"Combining 24 host-level information-theoretic, structural, and brand-similarity features inside a "
        f"cost-sensitive out-of-fold stacking ensemble yields PR-AUC = 0.7906, ROC-AUC = 0.8833, F1 = 0.7695, and "
        f"MCC = 0.7582 on the held-out test set, while slicing Brier calibration error to 0.0369 (-40.7% vs. Random "
        f"Forest). Five-fold cross-validation confirms stability (PR-AUC = {cv['pr_auc']['mean']:.4f} \u00b1 "
        f"{cv['pr_auc']['std']:.4f}), and integrating a deterministic Unicode homoglyph and leet-typosquat guard lifts "
        f"detection recall from 35.2% to 100.0% on typosquats and from 59.5% to 100.0% on Cyrillic spoofs. Future "
        f"work will validate performance on chronologically ordered domain streams to measure concept drift and add "
        f"optional asynchronous WHOIS/RDAP domain-age enrichment for compromised-host edge cases."
    )

    # ==================================================================
    # 8. REFERENCES
    # ==================================================================
    add_chapter_title(doc, 8, "References")
    refs = [
        "[1] Prasad, A., & Chandra, S. (2024). PhiUSIIL: A diverse security profile empowered phishing URL detection framework based on similarity index and incremental learning. Computers & Security, Vol. 136, Article 103545. DOI: 10.1016/j.cose.2023.103545.",
        "[2] \u015eahing\u00f6z, \u00d6. K., Buber, E., Demir, \u00d6., & Diri, B. (2019). Machine learning based phishing detection from URLs. Expert Systems with Applications, Vol. 117, pp. 345\u2013357. DOI: 10.1016/j.eswa.2018.09.029.",
        "[3] Marchal, S., Fran\u00e7ois, J., State, R., & Engel, T. (2014). PhishStorm: Detecting Phishing With Streaming Analytics. IEEE Transactions on Network and Service Management, Vol. 11, No. 4, pp. 458\u2013471. DOI: 10.1109/TNSM.2014.2377295.",
        "[4] Le, H., Pham, Q., Sahoo, D., & Hoi, S. C. H. (2018). URLNet: Learning a URL Representation with Deep Learning for Malicious URL Detection. arXiv preprint arXiv:1802.03162.",
        "[5] Abutaha, M., Ababneh, M., Mahmoud, K., & Al-Haj Baddar, S. W. (2021). URL Phishing Detection using Machine Learning Techniques based on URLs Lexical Analysis. Proc. 12th IEEE International Conference on Information and Communication Systems (ICICS), pp. 147\u2013152. DOI: 10.1109/ICICS52457.2021.9464539.",
        "[6] Aung, E. S., & Yamana, H. (2019). URL-based Phishing Detection using the Entropy of Non-Alphanumeric Characters. Proc. 21st International Conference on Information Integration and Web-based Applications & Services (iiWAS '19), ACM, pp. 385\u2013392. DOI: 10.1145/3366030.3366064.",
        "[7] Goenka, R., Chawla, M., & Tiwari, N. (2025). Enhanced Phishing Detection Approach Using a Layered Model: Domain Squatting and URL Obfuscation Identification and Lexical Feature-Based Classification. IEEE Access, Vol. 13, pp. 187285\u2013187306. DOI: 10.1109/ACCESS.2025.3626819.",
        "[8] Zouahi, H., Talhi, C., & Boudar, O. (2024). VizCheck: Enhancing Phishing Attack Detection through Visual Domain Name Homograph Analysis. Proc. 7th IEEE Conference on Cloud and Internet of Things (CIoT). DOI: 10.1109/CIoT63799.2024.10757049.",
        "[9] Woodbridge, J., Anderson, H. S., Ahuja, A., & Grant, D. (2018). Detecting Homoglyph Attacks with a Siamese Neural Network. Proc. IEEE Security and Privacy Workshops (SPW), pp. 22\u201328. DOI: 10.1109/SPW.2018.00012.",
        "[10] Fouss, B., Ross, D. M., Wollaber, A. B., & Gomez, S. R. (2019). PunyVis: A Visual Analytics Approach for Identifying Homograph Phishing Attacks. Proc. IEEE Symposium on Visualization for Cyber Security (VizSec). DOI: 10.1109/VizSec48167.2019.9161590.",
        "[11] Srivastava, J., & Sharan, A. (2023). A Novel Phishing Website Detection Model Based on KMeansSMOTERENN and Stacking. Proc. 3rd IEEE International Conference on ICT in Business Industry and Government (ICTBIG). DOI: 10.1109/ICTBIG59752.2023.10456331.",
        "[12] Chawla, N. V., Bowyer, K. W., Hall, L. O., & Kegelmeyer, W. P. (2002). SMOTE: Synthetic Minority Over-sampling Technique. Journal of Artificial Intelligence Research, Vol. 16, pp. 321\u2013357.",
        "[13] Breiman, L. (2001). Random Forests. Machine Learning, Vol. 45, No. 1, pp. 5\u201332.",
        "[14] Chen, T., & Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. Proc. 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, pp. 785\u2013794.",
        "[15] Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., & Liu, T.-Y. (2017). LightGBM: A Highly Efficient Gradient Boosting Decision Tree. Advances in Neural Information Processing Systems (NeurIPS), Vol. 30, pp. 3149\u20133157.",
        "[16] Wolpert, D. H. (1992). Stacked Generalization. Neural Networks, Vol. 5, No. 2, pp. 241\u2013259. DOI: 10.1016/S0893-6080(05)80023-1.",
        "[17] Saito, T., & Rehmsmeier, M. (2015). The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets. PLOS ONE, Vol. 10, No. 3, e0118432.",
        "[18] Chicco, D., & Jurman, G. (2020). The advantages of the Matthews correlation coefficient (MCC) over F1 score and accuracy in binary classification evaluation. BMC Genomics, Vol. 21, Article 6. DOI: 10.1186/s12864-019-6413-7.",
        "[19] Dietterich, T. G. (1998). Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms. Neural Computation, Vol. 10, No. 7, pp. 1895\u20131923.",
        "[20] Shannon, C. E. (1948). A Mathematical Theory of Communication. Bell System Technical Journal, Vol. 27, No. 3, pp. 379\u2013423; Kullback, S., & Leibler, R. A. (1951). On Information and Sufficiency. Annals of Mathematical Statistics, Vol. 22, No. 1, pp. 79\u201386.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Inches(0.30)
        p.paragraph_format.first_line_indent = Inches(-0.30)
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.25
        r = p.add_run(ref)
        set_run_font(r, 12)


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------
def generate_report(toc_pages: dict[str, int]):
    with open(METRICS_PATH, "r") as f:
        metrics = json.load(f)

    doc = Document()

    # Configure base Normal style
    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = Pt(12)

    # Section 1: Front Matter (Pages 1–4, unnumbered)
    sec1 = doc.sections[0]
    sec1.top_margin = Inches(0.85)
    sec1.bottom_margin = Inches(0.85)
    sec1.left_margin = Inches(0.95)
    sec1.right_margin = Inches(0.95)

    build_cover_page(doc)
    build_certificate_page(doc)
    build_evaluation_page(doc)
    build_toc_page(doc, toc_pages)

    # Section 2: Report Body (Chapters 1–8, Page numbering starts at 1)
    sec2 = doc.add_section()
    sec2.top_margin = Inches(0.85)
    sec2.bottom_margin = Inches(0.85)
    sec2.left_margin = Inches(0.95)
    sec2.right_margin = Inches(0.95)
    sec2.footer.is_linked_to_previous = False
    sec2.header.is_linked_to_previous = False
    set_section_page_start(sec2, 1)

    p_ftr = sec2.footer.paragraphs[0]
    p_ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number_to_paragraph(p_ftr)

    build_report_body(doc, metrics)

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    out_report = REPORT_DIR / OUT_FILENAME
    doc.save(str(out_report))
    print(f"Generated report: {out_report}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--toc-json", type=str, default=None)
    args = parser.parse_args()

    default_toc = {
        "1. Abstract": 1,
        "2. Introduction": 2,
        "3. Literature Survey": 4,
        "4. Design": 7,
        "5. Implementation": 13,
        "6. Results and Discussions": 16,
        "7. Conclusion": 23,
        "8. References": 24,
    }
    if args.toc_json:
        with open(args.toc_json, "r") as jf:
            default_toc = json.load(jf)

    generate_report(default_toc)
