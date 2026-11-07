"""Render the hold-out company's documents from data/tests/holdout/content.json into PDFs.

The hold-out company is a second FICTIONAL limited liability company planning a Main Market IPO. Its documents
were written by an agent that never saw the evaluator's prompt, code, test sets or results (CLAUDE.md,
"Evaluation workflow", step 5). This script only lays the written text out as PDFs, in the same visual style as
the Munjid documents; it does not change any wording, except that every {{D:dd/mm/yyyy}} date becomes
"dd/mm/yyyyG (corresponding to dd/mm/yyyyH)" with the Umm al-Qura Hijri date.

Every page carries a "synthetic test document" footer, and the CR carries no logo, seal or QR code.

Output (backend/data/tests/holdout/):
  NN_<name>.pdf            one PDF per document
  Holdout_data_room.pdf    all documents in one PDF, for scripts.evaluate_test_set
  index.json               page range and document type of every document inside the data room

Run from backend/:  python -m scripts.make_holdout_docs
"""
import json
import re
from pathlib import Path

import pymupdf
from hijridate import Gregorian
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).resolve().parents[1] / "data" / "tests" / "holdout"
CONTENT = OUT / "content.json"
DOC_TYPES = {"commercial_registration", "articles_of_association", "financial_statements", "governance_documents",
             "disclosure_and_insider_policies", "board_information", "ownership_records", "corporate_approvals",
             "filing_documents"}

ss = getSampleStyleSheet()
TITLE = ParagraphStyle("t", parent=ss["Title"], fontSize=17, leading=22, textColor=colors.HexColor("#1F3864"))
H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=14, spaceAfter=6, textColor=colors.HexColor("#1F3864"))
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11.5, spaceBefore=8, spaceAfter=3,
                    textColor=colors.HexColor("#1F3864"))
H3 = ParagraphStyle("h3", parent=ss["Heading3"], fontSize=10.5, spaceBefore=6, spaceAfter=2)
P = ParagraphStyle("p", parent=ss["BodyText"], fontSize=9.8, leading=13.6, spaceAfter=5)
SMALL = ParagraphStyle("s", parent=P, fontSize=8.5, leading=11, spaceAfter=0)
CEN = ParagraphStyle("c", parent=P, alignment=TA_CENTER)
NUM = ParagraphStyle("n", parent=SMALL, alignment=TA_RIGHT)
BULLET = ParagraphStyle("b", parent=P, leftIndent=14, firstLineIndent=-9)
LH = ParagraphStyle("lh", parent=P, fontSize=11, spaceAfter=1)
LH2 = ParagraphStyle("lh2", parent=SMALL, textColor=colors.HexColor("#595959"))
STYLE = {"title": TITLE, "center": CEN, "h1": H1, "h2": H2, "h3": H3, "p": P, "small": SMALL}

DATE = re.compile(r"\{\{D:(\d{2})/(\d{2})/(\d{4})\}\}")


def hijri(match: re.Match) -> str:
    d, m, y = (int(x) for x in match.groups())
    h = Gregorian(y, m, d).to_hijri()
    return f"{d:02d}/{m:02d}/{y}G (corresponding to {h.day:02d}/{h.month:02d}/{h.year}H)"


def text(value) -> str:
    """Dates converted; a bare '&' escaped so reportlab's mini-markup parses (the writer was asked for &amp;)."""
    s = DATE.sub(hijri, str(value))
    assert "{{" not in s, f"unconverted placeholder: {s[:80]}"
    return re.sub(r"&(?!amp;|lt;|gt;|nbsp;|bull;|#\d+;)", "&amp;", s)


def table(block):
    rows, widths = block["rows"], block["widths"]
    assert sum(widths) <= 17.01, ("table wider than the page", widths)
    numeric_from, bold = block.get("numeric_from"), set(block.get("bold_rows", []))
    data = []
    for i, row in enumerate(rows):
        assert len(row) == len(widths), ("row length differs from widths", row)
        cells = []
        for j, c in enumerate(row):
            style = NUM if numeric_from is not None and j >= numeric_from and i > 0 else SMALL
            t = text(c)
            cells.append(Paragraph(f"<b>{t}</b>" if i == 0 or i in bold else t, style))
        data.append(cells)
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#A6A6A6")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9E1F2"))]))
    return [t, Spacer(1, 6)]


def flowables(document, company):
    out = []
    if document.get("letterhead"):
        out += [Paragraph(f"<b>{text(company['name'])}</b>", LH),
                *[Paragraph(text(line), LH2) for line in company["letterhead"]], Spacer(1, 12)]
    for b in document["blocks"]:
        kind = b["t"]
        if kind in STYLE:
            out.append(Paragraph(text(b["text"]), STYLE[kind]))
        elif kind == "bullets":
            out += [Paragraph(f"&bull;&nbsp;&nbsp;{text(i)}", BULLET) for i in b["items"]]
        elif kind == "table":
            out += table(b)
        elif kind == "pagebreak":
            out.append(PageBreak())
        elif kind == "signatures":
            out += [Spacer(1, 10), *[Paragraph(text(line), P) for line in b["lines"]]]
        else:
            raise ValueError(f"unknown block type {kind!r} in {document['file']}")
    return out


def main():
    content = json.loads(CONTENT.read_text(encoding="utf-8"))
    company = content["company"]
    footer_text = (f"Synthetic test document - {company['name']} is a fictional company created to test Adrej. "
                   "Not a real record.")

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#8C8C8C"))
        canvas.drawString(2 * cm, 1.1 * cm, footer_text)
        canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, str(doc.page))
        canvas.restoreState()

    for old in OUT.glob("*.pdf"):
        old.unlink()
    room, index = pymupdf.open(), []
    for document in content["documents"]:
        assert document["document_type"] in DOC_TYPES, document["document_type"]
        path = OUT / f"{document['file']}.pdf"
        SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                          bottomMargin=2 * cm, title=document["file"].split("_", 1)[1].replace("_", " "),
                          author="Adrej synthetic test data").build(flowables(document, company),
                                                                    onFirstPage=footer, onLaterPages=footer)
        with pymupdf.open(path) as d:
            index.append({"document": document["file"], "document_type": document["document_type"],
                          "first_page": len(room) + 1, "last_page": len(room) + len(d)})
            room.insert_pdf(d)
    room.save(OUT / "Holdout_data_room.pdf")
    (OUT / "index.json").write_text(json.dumps(index, indent=2) + "\n")
    for d in index:
        print(f"pages {d['first_page']:>2}-{d['last_page']:<2} {d['document_type']:32} {d['document']}")
    print(f"{len(room)} pages")


if __name__ == "__main__":
    main()
